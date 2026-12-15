from django.contrib import admin

from .models import Booking, Payment, PromoCode, Ticket, WaitlistEntry


class TicketInline(admin.TabularInline):
    model = Ticket
    extra = 0
    can_delete = False


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ["reference", "user", "tier", "total", "status", "refund_status", "created_at"]
    list_filter = ["status", "refund_status"]
    search_fields = ["reference", "user__email"]
    inlines = [TicketInline]
    actions = ["mark_refunded"]

    @admin.action(description="Mark requested refunds as refunded")
    def mark_refunded(self, request, queryset):
        count = queryset.filter(refund_status=Booking.Refund.REQUESTED).update(refund_status=Booking.Refund.REFUNDED)
        self.message_user(request, f"{count} refund(s) marked.")


admin.site.register([PromoCode, Payment, WaitlistEntry])
