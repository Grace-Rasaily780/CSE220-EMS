from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Category(models.Model):
    name = models.CharField(max_length=60, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class Event(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft"
        PUBLISHED = "published"
        CANCELLED = "cancelled"
        COMPLETED = "completed"

    organizer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="events")
    category = models.ForeignKey(Category, on_delete=models.PROTECT)
    title = models.CharField(max_length=150)
    description = models.TextField()
    venue = models.CharField(max_length=150)
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    banner = models.ImageField(upload_to="banners/", blank=True)
    capacity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    gate_staff = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name="gate_events",
                                        limit_choices_to={"role": "gate_staff"})

    class Meta:
        ordering = ["start_at"]
        constraints = [models.CheckConstraint(condition=models.Q(end_at__gt=models.F("start_at")), name="event_ends_after_start")]

    def __str__(self):
        return self.title

    @property
    def effective_status(self):
        """A published event counts as completed once it has ended; no scheduled job needed."""
        if self.status == self.Status.PUBLISHED and self.end_at <= timezone.now():
            return self.Status.COMPLETED
        return self.status

    @classmethod
    def public(cls):
        return cls.objects.filter(status=cls.Status.PUBLISHED, end_at__gt=timezone.now(),
                                  organizer__organizer_status="approved")


class TicketTier(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="tiers")
    name = models.CharField(max_length=60)
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    sales_start = models.DateTimeField()
    sales_end = models.DateTimeField()

    class Meta:
        ordering = ["price", "id"]
        constraints = [
            models.CheckConstraint(condition=models.Q(price__gte=0), name="tier_price_not_negative"),
            models.CheckConstraint(condition=models.Q(sales_end__gt=models.F("sales_start")), name="tier_sales_window"),
        ]

    @property
    def remaining(self):
        # ponytail: two queries per tier, annotate the list query if the catalog gets slow (NFR-01)
        held = self.holds.filter(expires_at__gt=timezone.now()).aggregate(n=models.Sum("quantity"))["n"] or 0
        return max(self.quantity - self.taken - held, 0)

    @property
    def taken(self):
        """Tickets sold and not cancelled."""
        return self.bookings.filter(status="confirmed").aggregate(n=models.Count("tickets"))["n"]
