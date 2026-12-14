from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, re_path
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from accounts import api as auth
from events import api as events


# API paths have no trailing slash: Next.js strips it before proxying.
@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    return Response({"status": "ok"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health", health),
    path("api/auth/me", auth.Me.as_view()),
    path("api/auth/register", auth.Register.as_view()),
    path("api/auth/verify", auth.Verify.as_view()),
    path("api/auth/login", auth.Login.as_view()),
    path("api/auth/logout", auth.Logout.as_view()),
    path("api/auth/password-reset", auth.PasswordReset.as_view()),
    path("api/auth/password-reset/confirm", auth.PasswordResetConfirm.as_view()),
    path("api/categories", events.CategoryList.as_view()),
    path("api/events", events.PublicEventList.as_view()),
    path("api/events/<int:pk>", events.PublicEventDetail.as_view()),
    path("api/organizer/events", events.OrganizerEventList.as_view()),
    path("api/organizer/events/<int:pk>", events.OrganizerEventDetail.as_view()),
    re_path(r"^api/organizer/events/(?P<pk>\d+)/(?P<action>publish|cancel)$", events.EventAction.as_view()),
    path("api/organizer/events/<int:pk>/tiers", events.TierCreate.as_view()),
    path("api/organizer/tiers/<int:pk>", events.TierDetail.as_view()),
    *static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT),  # DEBUG only
]
