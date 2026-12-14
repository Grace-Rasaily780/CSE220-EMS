from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models


class UserManager(BaseUserManager):
    use_in_migrations = True

    def get_by_natural_key(self, email):
        return self.get(email=email.lower())

    def create_user(self, email, password=None, **extra):
        if not email:
            raise ValueError("Email is required")
        user = self.model(email=email, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra):
        extra.update(is_staff=True, is_superuser=True, role=User.Role.ADMIN, email_verified=True)
        return self.create_user(email, password, **extra)


class User(AbstractUser):
    class Role(models.TextChoices):
        ATTENDEE = "attendee"
        ORGANIZER = "organizer"
        GATE_STAFF = "gate_staff"
        ADMIN = "admin"

    class OrganizerStatus(models.TextChoices):
        PENDING = "pending"
        APPROVED = "approved"
        REJECTED = "rejected"
        SUSPENDED = "suspended"

    username = None
    email = models.EmailField(unique=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.ATTENDEE)
    organizer_status = models.CharField(max_length=10, choices=OrganizerStatus.choices, blank=True)
    email_verified = models.BooleanField(default=False)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    @property
    def is_approved_organizer(self):
        return self.role == self.Role.ORGANIZER and self.organizer_status == self.OrganizerStatus.APPROVED

    def save(self, *args, **kwargs):
        self.email = self.email.lower()  # one account per address, whatever the case
        super().save(*args, **kwargs)
