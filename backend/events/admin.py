from django.contrib import admin

from bookings.reports import csv_response, summary

from .models import Category, Event, TicketTier

admin.site.register(Category)


class TierInline(admin.TabularInline):
    model = TicketTier
    extra = 0


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ["title", "organizer", "start_at", "status", "sold", "remaining", "revenue", "checked_in"]
    list_per_page = 25  # the figures below are queried per row
    list_filter = ["status", "category"]
    search_fields = ["title", "venue"]
    inlines = [TierInline]
    filter_horizontal = ["gate_staff"]
    actions = ["unpublish", "export_sales"]

    def _total(self, event, key):
        if not hasattr(event, "_summary"):
            event._summary = summary(event)["totals"]
        return event._summary[key]

    @admin.display(description="Sold")
    def sold(self, event):
        return self._total(event, "sold")

    @admin.display(description="Remaining")
    def remaining(self, event):
        return self._total(event, "remaining")

    @admin.display(description="Gross revenue")
    def revenue(self, event):
        return self._total(event, "revenue")

    @admin.display(description="Checked in")
    def checked_in(self, event):
        return self._total(event, "checked_in")

    @admin.action(description="Unpublish (back to draft)")
    def unpublish(self, request, queryset):
        count = queryset.filter(status=Event.Status.PUBLISHED).update(status=Event.Status.DRAFT)
        self.message_user(request, f"{count} event(s) unpublished.")

    @admin.action(description="Export sales report (CSV)")
    def export_sales(self, request, queryset):
        return csv_response(queryset)
