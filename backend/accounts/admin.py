from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class EmailUserAdmin(UserAdmin):
    ordering = ["email"]
    list_display = ["email", "role", "organizer_status", "is_active"]
    list_filter = ["role", "organizer_status", "is_active"]
    actions = ["approve", "reject", "suspend"]
    search_fields = ["email"]
    fieldsets = [
        (None, {"fields": ["email", "password"]}),
        ("Profile", {"fields": ["first_name", "last_name", "role", "organizer_status", "email_verified"]}),
        ("Permissions", {"fields": ["is_active", "is_staff", "is_superuser", "groups", "user_permissions"]}),
    ]
    add_fieldsets = [(None, {"fields": ["email", "role", "password1", "password2"]})]

    def _set_status(self, request, queryset, status):
        count = queryset.filter(role=User.Role.ORGANIZER).update(organizer_status=status)
        self.message_user(request, f"{count} organizer(s) set to {status}.")

    @admin.action(description="Approve organizers")
    def approve(self, request, queryset):
        self._set_status(request, queryset, User.OrganizerStatus.APPROVED)

    @admin.action(description="Reject organizers")
    def reject(self, request, queryset):
        self._set_status(request, queryset, User.OrganizerStatus.REJECTED)

    @admin.action(description="Suspend organizers")
    def suspend(self, request, queryset):
        self._set_status(request, queryset, User.OrganizerStatus.SUSPENDED)
