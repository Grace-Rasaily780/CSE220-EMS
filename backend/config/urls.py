from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, re_path
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from accounts import api as auth
from bookings import api as bookings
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
    path("api/holds", bookings.HoldCreate.as_view()),
    path("api/holds/<int:pk>", bookings.HoldDetail.as_view()),
    path("api/holds/<int:pk>/promo", bookings.HoldPromo.as_view()),
    path("api/holds/<int:pk>/pay", bookings.HoldPay.as_view()),
    path("api/bookings", bookings.BookingList.as_view()),
    path("api/bookings/<int:pk>", bookings.BookingDetail.as_view()),
    path("api/bookings/<int:pk>/cancel", bookings.BookingCancel.as_view()),
    path("api/events/<int:pk>/waitlist", bookings.Waitlist.as_view()),
    path("api/gate/events", bookings.GateEvents.as_view()),
    path("api/gate/events/<int:pk>/check-in", bookings.GateCheckIn.as_view()),
    path("api/organizer/events/<int:pk>/report", bookings.Report.as_view()),
    path("api/organizer/events/<int:pk>/report.csv", bookings.Report.as_view(), {"export": True}),
    path("api/organizer/events/<int:pk>/promos", bookings.PromoList.as_view()),
    *static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT),  # DEBUG only
]
