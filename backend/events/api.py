from django.db import transaction
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from bookings import emails

from .models import Category, Event, TicketTier

MAX_BANNER_BYTES = 2 * 1024 * 1024


class IsApprovedOrganizer(BasePermission):
    message = "Only approved organizers can do this."

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.is_approved_organizer

    def has_object_permission(self, request, view, obj):
        event = obj if isinstance(obj, Event) else obj.event
        return event.organizer_id == request.user.pk


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name"]


class TierSerializer(serializers.ModelSerializer):
    remaining = serializers.IntegerField(read_only=True)

    class Meta:
        model = TicketTier
        fields = ["id", "name", "price", "quantity", "remaining", "sales_start", "sales_end"]

    def validate(self, data):
        event = self.context["event"]
        start = data.get("sales_start", getattr(self.instance, "sales_start", None))
        end = data.get("sales_end", getattr(self.instance, "sales_end", None))
        if start >= end:
            raise serializers.ValidationError({"sales_end": "Sales must end after they start."})
        others = event.tiers.exclude(pk=getattr(self.instance, "pk", None)).aggregate(n=Sum("quantity"))["n"] or 0
        quantity = data.get("quantity", getattr(self.instance, "quantity", 0))
        if self.instance and quantity < self.instance.taken:
            raise serializers.ValidationError({"quantity": f"{self.instance.taken} tickets are already sold."})
        if others + quantity > event.capacity:
            raise serializers.ValidationError({"quantity": f"Tier quantities exceed the event capacity of {event.capacity}."})
        return data


class EventSerializer(serializers.ModelSerializer):
    status = serializers.CharField(source="effective_status", read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True)
    tiers = TierSerializer(many=True, read_only=True)

    class Meta:
        model = Event
        fields = ["id", "title", "description", "category", "category_name", "venue", "start_at", "end_at",
                  "banner", "capacity", "status", "tiers"]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["banner"] = instance.banner.url if instance.banner else None  # relative, served through Next.js
        return data

    def validate_banner(self, image):
        if image and image.size > MAX_BANNER_BYTES:
            raise serializers.ValidationError("Banner must be 2 MB or smaller.")
        return image

    def validate(self, data):
        start = data.get("start_at", getattr(self.instance, "start_at", None))
        end = data.get("end_at", getattr(self.instance, "end_at", None))
        if start >= end:
            raise serializers.ValidationError({"end_at": "The event must end after it starts."})
        if self.instance:
            if self.instance.effective_status in (Event.Status.CANCELLED, Event.Status.COMPLETED):
                raise serializers.ValidationError({"detail": "This event can no longer be edited."})
            sold = self.instance.tiers.aggregate(n=Sum("quantity"))["n"] or 0
            if data.get("capacity", self.instance.capacity) < sold:
                raise serializers.ValidationError({"capacity": f"Ticket tiers already total {sold}."})
        return data


class SearchSerializer(serializers.Serializer):
    q = serializers.CharField(required=False, allow_blank=True, max_length=100)
    category = serializers.IntegerField(required=False)
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
    price_min = serializers.DecimalField(required=False, max_digits=10, decimal_places=2, min_value=0)
    price_max = serializers.DecimalField(required=False, max_digits=10, decimal_places=2, min_value=0)

    def validate(self, data):
        for low, high in (("date_from", "date_to"), ("price_min", "price_max")):
            if low in data and high in data and data[low] > data[high]:
                raise serializers.ValidationError({high: f"Must not be before {low}."})
        return data


class CategoryList(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = CategorySerializer
    queryset = Category.objects.all()


class PublicEventList(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = EventSerializer

    def get_queryset(self):
        params = SearchSerializer(data={k: v for k, v in self.request.query_params.items() if v})
        params.is_valid(raise_exception=True)
        f = params.validated_data
        events = Event.public()
        if "q" in f:
            events = events.filter(Q(title__icontains=f["q"]) | Q(venue__icontains=f["q"]))
        if "category" in f:
            events = events.filter(category_id=f["category"])
        if "date_from" in f:
            events = events.filter(start_at__date__gte=f["date_from"])
        if "date_to" in f:
            events = events.filter(start_at__date__lte=f["date_to"])
        price = {}  # one filter() call, so both bounds apply to the same tier
        if "price_min" in f:
            price["tiers__price__gte"] = f["price_min"]
        if "price_max" in f:
            price["tiers__price__lte"] = f["price_max"]
        if price:
            events = events.filter(**price).distinct()
        # ponytail: first 100 matches, add pagination when the catalog outgrows one page
        return events.select_related("category").prefetch_related("tiers")[:100]


class PublicEventDetail(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = EventSerializer

    def get_queryset(self):
        return Event.public()


class OrganizerEventList(generics.ListCreateAPIView):
    permission_classes = [IsApprovedOrganizer]
    serializer_class = EventSerializer

    def get_queryset(self):
        return Event.objects.filter(organizer=self.request.user).select_related("category").prefetch_related("tiers")

    def perform_create(self, serializer):
        serializer.save(organizer=self.request.user)


class OrganizerEventDetail(generics.RetrieveUpdateAPIView):
    permission_classes = [IsApprovedOrganizer]
    serializer_class = EventSerializer
    queryset = Event.objects.all()  # ownership is checked per object, giving 403 rather than 404


class EventAction(APIView):
    permission_classes = [IsApprovedOrganizer]

    def post(self, request, pk, action):
        with transaction.atomic():
            event = get_object_or_404(Event.objects.select_for_update(), pk=pk)
            self.check_object_permissions(request, event)
            status = event.effective_status
            if action == "publish":
                if status != Event.Status.DRAFT:
                    raise serializers.ValidationError({"detail": "Only draft events can be published."})
                if not event.tiers.exists():
                    raise serializers.ValidationError({"detail": "Add at least one ticket tier first."})
                if event.end_at <= timezone.now():
                    raise serializers.ValidationError({"detail": "This event's end time has passed."})
                event.status = Event.Status.PUBLISHED
            else:
                if status not in (Event.Status.DRAFT, Event.Status.PUBLISHED):
                    raise serializers.ValidationError({"detail": "This event cannot be cancelled."})
                event.status = Event.Status.CANCELLED
                attendees = User.objects.filter(bookings__tier__event=event, bookings__status="confirmed").distinct()
                emails.event_cancelled(event, list(attendees))
            event.save(update_fields=["status"])
        return Response(EventSerializer(event).data)


class TierCreate(APIView):
    permission_classes = [IsApprovedOrganizer]

    def post(self, request, pk):
        with transaction.atomic():  # the lock stops two requests both passing the capacity check
            event = get_object_or_404(Event.objects.select_for_update(), pk=pk)
            self.check_object_permissions(request, event)
            tier = TierSerializer(data=request.data, context={"event": event})
            tier.is_valid(raise_exception=True)
            tier.save(event=event)
        return Response(tier.data, status=201)


class TierDetail(APIView):
    permission_classes = [IsApprovedOrganizer]

    def get_tier(self, request, pk):
        event = get_object_or_404(Event.objects.select_for_update(), tiers__pk=pk)
        tier = event.tiers.get(pk=pk)
        self.check_object_permissions(request, tier)
        return tier

    @transaction.atomic
    def patch(self, request, pk):
        tier = self.get_tier(request, pk)
        s = TierSerializer(tier, data=request.data, partial=True, context={"event": tier.event})
        s.is_valid(raise_exception=True)
        s.save()
        return Response(s.data)

    @transaction.atomic
    def delete(self, request, pk):
        tier = self.get_tier(request, pk)
        if tier.bookings.exists():
            raise serializers.ValidationError({"detail": "This tier has bookings and cannot be removed."})
        if tier.event.status == Event.Status.PUBLISHED and tier.event.tiers.count() == 1:
            raise serializers.ValidationError({"detail": "A published event needs at least one tier."})
        tier.delete()
        return Response(status=204)
