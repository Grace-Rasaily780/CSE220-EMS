from django.contrib import admin

from bookings.reports import csv_response

from .models import Category, Event, TicketTier

admin.site.register(Category)


class TierInline(admin.TabularInline):
    model = TicketTier
    extra = 0


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ["title", "organizer", "start_at", "status"]
    list_filter = ["status", "category"]
    search_fields = ["title", "venue"]
    inlines = [TierInline]
    filter_horizontal = ["gate_staff"]
    actions = ["unpublish", "export_sales"]

    @admin.action(description="Unpublish (back to draft)")
    def unpublish(self, request, queryset):
        count = queryset.filter(status=Event.Status.PUBLISHED).update(status=Event.Status.DRAFT)
        self.message_user(request, f"{count} event(s) unpublished.")

    @admin.action(description="Export sales report (CSV)")
    def export_sales(self, request, queryset):
        return csv_response(queryset)
