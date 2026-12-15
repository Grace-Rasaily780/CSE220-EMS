from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from events.api import IsApprovedOrganizer
from events.models import Event

from . import reports, services
from .models import MAX_TICKETS, Booking, Hold, PromoCode, WaitlistEntry


def hold_data(hold):
    event = hold.tier.event
    return {"id": hold.pk, "event": {"id": event.pk, "title": event.title, "venue": event.venue, "start_at": event.start_at},
            "tier": hold.tier.name, "quantity": hold.quantity, "expires_at": hold.expires_at,
            "promo": hold.promo.code if hold.promo else None, "subtotal": str(hold.tier.price * hold.quantity),
            "total": str(hold.total)}


class BookingSerializer(serializers.ModelSerializer):
    event = serializers.SerializerMethodField()
    tier = serializers.CharField(source="tier.name")
    tickets = serializers.SerializerMethodField()
    can_cancel = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = ["id", "reference", "event", "tier", "total", "status", "refund_status", "created_at", "tickets", "can_cancel"]

    def get_event(self, booking):
        e = booking.tier.event
        return {"id": e.pk, "title": e.title, "venue": e.venue, "start_at": e.start_at, "status": e.effective_status}

    def get_tickets(self, booking):
        return [{"code": t.code, "cancelled": t.cancelled, "checked_in_at": t.checked_in_at} for t in booking.tickets.all()]

    def get_can_cancel(self, booking):
        return services.can_cancel(booking)


class HoldInput(serializers.Serializer):
    tier = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1, max_value=MAX_TICKETS)


class HoldCreate(APIView):
    throttle_classes = [ScopedRateThrottle]  # stops scripted hoarding of inventory
    throttle_scope = "hold"

    def post(self, request):
        s = HoldInput(data=request.data)
        s.is_valid(raise_exception=True)
        hold = services.create_hold(request.user, s.validated_data["tier"], s.validated_data["quantity"])
        return Response(hold_data(hold), status=201)


class HoldDetail(APIView):
    def get_hold(self, request, pk):
        return get_object_or_404(Hold.objects.select_related("tier__event", "promo"), pk=pk, user=request.user)

    def get(self, request, pk):
        return Response(hold_data(self.get_hold(request, pk)))

    def delete(self, request, pk):
        self.get_hold(request, pk).delete()
        return Response(status=204)


class HoldPromo(HoldDetail):
    throttle_classes = [ScopedRateThrottle]  # stops guessing promo codes
    throttle_scope = "hold"

    def post(self, request, pk):
        hold = self.get_hold(request, pk)
        code = str(request.data.get("code", ""))
        if code:
            services.apply_promo(hold, code)
        else:
            hold.promo = None
            hold.save(update_fields=["promo"])
        return Response(hold_data(hold))


class HoldPay(APIView):
    def post(self, request, pk):
        booking = services.pay(request.user, pk, str(request.data.get("method", "")), str(request.data.get("account", "")))
        if booking is None:
            return Response({"detail": "Payment declined. Your tickets are still held; try again."}, status=402)
        return Response({"id": booking.pk, "reference": booking.reference}, status=201)


class BookingQuery:
    serializer_class = BookingSerializer

    def get_queryset(self):
        return Booking.objects.filter(user=self.request.user).select_related("tier__event").prefetch_related("tickets")


class BookingList(BookingQuery, generics.ListAPIView):
    pass


class BookingDetail(BookingQuery, generics.RetrieveAPIView):
    pass


class BookingCancel(APIView):
    def post(self, request, pk):
        booking = services.cancel_booking(pk, request.user)
        if booking is None:
            return Response({"detail": "Not found."}, status=404)
        return Response(BookingSerializer(booking).data)


class Waitlist(APIView):
    def get(self, request, pk):
        return Response({"joined": WaitlistEntry.objects.filter(event_id=pk, user=request.user).exists()})

    def post(self, request, pk):
        event = get_object_or_404(Event.public(), pk=pk)
        if any(tier.remaining > 0 for tier in event.tiers.all()):
            raise serializers.ValidationError({"detail": "Tickets are still available."})
        WaitlistEntry.objects.get_or_create(event=event, user=request.user)
        return Response({"joined": True}, status=201)


# ---------------------------------------------------------------- gate
class CanScan(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return user.is_authenticated and (user.role == "gate_staff" or user.is_approved_organizer)


def scannable(user):
    mine = Q(organizer=user) if user.is_approved_organizer else Q(pk__in=[])
    staff = Q(gate_staff=user) if user.role == "gate_staff" else Q(pk__in=[])
    return Event.objects.filter(mine | staff, status__in=[Event.Status.PUBLISHED, Event.Status.CANCELLED]).distinct()


class GateEvents(APIView):
    permission_classes = [CanScan]

    def get(self, request):
        return Response([{"id": e.pk, "title": e.title, "start_at": e.start_at} for e in scannable(request.user)])


class GateCheckIn(APIView):
    permission_classes = [CanScan]

    def post(self, request, pk):
        event = scannable(request.user).filter(pk=pk).first()
        if event is None:
            return Response({"detail": "You are not assigned to this event."}, status=403)
        result, ticket = services.check_in(event, str(request.data.get("code", "")).strip())
        data = {"result": result}
        if ticket:
            data.update(tier=ticket.booking.tier.name, attendee=ticket.booking.user.first_name,
                        checked_in_at=ticket.checked_in_at)
        return Response(data)


# ---------------------------------------------------------------- organizer reports and promo codes
class IsOrganizerOrAdmin(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return user.is_authenticated and (user.role == "admin" or user.is_approved_organizer)

    def has_object_permission(self, request, view, event):
        return request.user.role == "admin" or event.organizer_id == request.user.pk


class Report(APIView):
    permission_classes = [IsOrganizerOrAdmin]

    def get(self, request, pk, export=None):
        event = get_object_or_404(Event, pk=pk)
        self.check_object_permissions(request, event)
        return reports.csv_response([event]) if export else Response(reports.summary(event))


class PromoSerializer(serializers.ModelSerializer):
    class Meta:
        model = PromoCode
        fields = ["id", "code", "percent", "expires_at", "max_uses", "used_count"]
        read_only_fields = ["used_count"]

    def validate_code(self, value):
        value = value.strip().upper()
        if not value.isalnum():
            raise serializers.ValidationError("Use letters and digits only.")
        return value


class PromoList(APIView):
    permission_classes = [IsApprovedOrganizer]

    def get_event(self, request, pk):
        event = get_object_or_404(Event, pk=pk)
        self.check_object_permissions(request, event)
        return event

    def get(self, request, pk):
        return Response(PromoSerializer(self.get_event(request, pk).promos.order_by("code"), many=True).data)

    def post(self, request, pk):
        event = self.get_event(request, pk)
        s = PromoSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        if event.promos.filter(code=s.validated_data["code"]).exists():
            raise serializers.ValidationError({"code": "This event already has that code."})
        s.save(event=event)
        return Response(s.data, status=201)
