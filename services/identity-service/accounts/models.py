from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, Group, PermissionsMixin
from django.db import models
from django.utils import timezone


class Role(models.TextChoices):
    STUDENT = "STUDENT", "Student"
    ADMIN = "ADMIN", "Administrator"
    # Extension (overview image): local shops & institutions publishing job offers.
    EMPLOYER = "EMPLOYER", "Local business"


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("The email address is required.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)  # Django password hashers: never stored in clear (FC2)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("role", Role.ADMIN)
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """Single table for Student / Administrator / Employer (discriminator: role)."""

    email = models.EmailField(unique=True)
    first_name = models.CharField(max_length=80)
    last_name = models.CharField(max_length=80)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STUDENT, db_index=True)
    phone = models.CharField(max_length=30, blank=True)
    # Student-only fields
    student_number = models.CharField(max_length=30, unique=True, null=True, blank=True)
    residence = models.CharField(max_length=120, blank=True)
    room = models.CharField(max_length=30, blank=True)
    # Employer-only field
    company_name = models.CharField(max_length=150, blank=True)

    is_active = models.BooleanField(default=True, help_text="False = suspended account.")
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    class Meta:
        ordering = ["-date_joined"]

    def __str__(self):
        return self.email

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def save(self, *args, **kwargs):
        if self.student_number == "":
            self.student_number = None
        super().save(*args, **kwargs)
        # Course pattern: each role is materialised as a Django Group.
        group, _ = Group.objects.get_or_create(name=self.role)
        if not self.groups.filter(pk=group.pk).exists():
            self.groups.set([group])
