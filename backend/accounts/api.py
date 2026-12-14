from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import PasswordResetTokenGenerator, default_token_generator
from django.core.mail import send_mail
from django.utils.decorators import method_decorator
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .models import User


class VerifyTokenGenerator(PasswordResetTokenGenerator):
    key_salt = "accounts.verify-email"  # a verification link must not work as a reset link

    def _make_hash_value(self, user, timestamp):
        return super()._make_hash_value(user, timestamp) + str(user.email_verified)


verify_tokens = VerifyTokenGenerator()


def send_link(user, path, generator, subject):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    link = f"{settings.FRONTEND_URL}{path}?uid={uid}&token={generator.make_token(user)}"
    send_mail(subject, f"{subject}:\n\n{link}\n\nThe link expires in one hour.", None, [user.email])


def user_data(user):
    if not user.is_authenticated:
        return None
    return {"id": user.pk, "email": user.email, "name": user.first_name, "role": user.role,
            "organizer_status": user.organizer_status}


class RegisterSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(trim_whitespace=False)
    # Only these two roles can be self-assigned.
    role = serializers.ChoiceField(choices=[User.Role.ATTENDEE, User.Role.ORGANIZER], default=User.Role.ATTENDEE)

    def validate_email(self, value):
        if User.objects.filter(email=value.lower()).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value.lower()

    def validate(self, data):
        validate_password(data["password"], User(email=data["email"], first_name=data["name"]))
        return data


class LinkSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()

    def validate(self, data):
        try:
            data["user"] = User.objects.get(pk=urlsafe_base64_decode(data["uid"]).decode())
        except (ValueError, OverflowError, User.DoesNotExist):
            raise serializers.ValidationError("This link is invalid or has expired.")
        return data


def check_link(data, generator):
    s = LinkSerializer(data=data)
    s.is_valid(raise_exception=True)
    user = s.validated_data["user"]
    if not generator.check_token(user, s.validated_data["token"]):
        raise serializers.ValidationError({"detail": "This link is invalid or has expired."})
    return user


@method_decorator(csrf_protect, name="dispatch")
class PublicView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class Me(APIView):
    permission_classes = [AllowAny]

    @method_decorator(ensure_csrf_cookie)
    def get(self, request):
        return Response({"user": user_data(request.user)})


class Register(PublicView):
    def post(self, request):
        s = RegisterSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        status = User.OrganizerStatus.PENDING if d["role"] == User.Role.ORGANIZER else ""
        user = User.objects.create_user(d["email"], d["password"], first_name=d["name"], role=d["role"],
                                        organizer_status=status, is_active=False)
        send_link(user, "/verify", verify_tokens, "Verify your email")
        return Response({"detail": "Check your email to activate the account."}, status=201)


class Verify(PublicView):
    def post(self, request):
        user = check_link(request.data, verify_tokens)
        user.email_verified = user.is_active = True
        user.save(update_fields=["email", "email_verified", "is_active"])
        return Response({"detail": "Email verified. You can now log in."})


class Login(PublicView):
    def post(self, request):
        email = str(request.data.get("email", "")).lower()
        password = str(request.data.get("password", ""))
        user = authenticate(request, email=email, password=password)
        if user is None:
            pending = User.objects.filter(email=email, email_verified=False).first()
            if pending and pending.check_password(password):  # only tell the person who knows the password
                return Response({"detail": "Verify your email before logging in."}, status=400)
            return Response({"detail": "Wrong email or password."}, status=400)
        login(request, user)
        return Response({"user": user_data(user)})


class Logout(PublicView):
    def post(self, request):
        logout(request)
        return Response(status=204)


class PasswordReset(PublicView):
    def post(self, request):
        user = User.objects.filter(email=str(request.data.get("email", "")).lower(), is_active=True).first()
        if user:
            send_link(user, "/reset-password", default_token_generator, "Reset your password")
        return Response({"detail": "If that account exists, a reset link has been sent."})


class PasswordResetConfirm(PublicView):
    def post(self, request):
        user = check_link(request.data, default_token_generator)
        password = str(request.data.get("password", ""))
        validate_password(password, user)
        user.set_password(password)
        user.save()
        return Response({"detail": "Password updated. You can now log in."})
