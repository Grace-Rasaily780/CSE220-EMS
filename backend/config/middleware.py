from django.http import HttpResponseForbidden


class AdminForbiddenMiddleware:
    """Signed-in users without staff access get 403 on the admin site, not a redirect to its login (PRD edge case 6)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        if (request.path.startswith("/admin/") and request.path != "/admin/login/"
                and user.is_authenticated and not user.is_staff):
            return HttpResponseForbidden("403 Forbidden")
        return self.get_response(request)
