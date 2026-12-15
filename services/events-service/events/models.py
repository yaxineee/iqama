from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.utils import timezone


class Event(models.Model):
    class Category(models.TextChoices):
        CULTURAL = "CULTURAL", "Cultural"
        SPORT = "SPORT", "Sport"
        ACADEMIC = "ACADEMIC", "Academic"
        SOCIAL = "SOCIAL", "Social"
        WORKSHOP = "WORKSHOP", "Workshop"  # extension (overview image)
        COMPETITION = "COMPETITION", "Competition"  # extension (overview image)
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PUBLISHED = "PUBLISHED", "Published"
        CANCELLED = "CANCELLED", "Cancelled"

    title = models.CharField(max_length=150)
    description = models.TextField(max_length=5000)
    place = models.CharField(max_length=150)
    category = models.CharField(max_length=11, choices=Category.choices)
    organizer = models.CharField(max_length=150, blank=True, help_text="Club or department organising the event.")
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    capacity = models.PositiveIntegerField(null=True, blank=True, validators=[MinValueValidator(1)],
                                           help_text="Empty = unlimited.")
    status = models.CharField(max_length=9, choices=Status.choices, default=Status.DRAFT, db_index=True)
    cancel_reason = models.CharField(max_length=255, blank=True)
    created_by_id = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["start_at"]
        indexes = [models.Index(fields=["status", "start_at"])]

    def __str__(self):
        return self.title

    def clean(self):
        if self.start_at and self.end_at and self.end_at <= self.start_at:
            raise ValidationError({"end_at": "The end must be after the start."})

    def registered_count(self):
        return self.registrations.filter(status=EventRegistration.Status.REGISTERED).count()

    def remaining_places(self):
        if self.capacity is None:
            return None
        return max(self.capacity - self.registered_count(), 0)

    def is_full(self):
        return self.capacity is not None and self.registered_count() >= self.capacity

    @property
    def is_past(self):
        return self.start_at <= timezone.now()

    @transaction.atomic
    def register(self, *, student_id, student_name, student_email):
        """UC-STU-10. Raises ValueError with a user-facing reason when refused."""
        event = Event.objects.select_for_update().get(pk=self.pk)
        if event.status != Event.Status.PUBLISHED:
            raise ValueError("This event is not open for registration.")
        if event.is_past:
            raise ValueError("This event has already started.")
        existing = event.registrations.filter(student_id=student_id).first()
        if existing and existing.status == EventRegistration.Status.REGISTERED:
            raise ValueError("You are already registered.")
        if event.is_full():
            raise ValueError("This event is full.")
        if existing:  # re-registration reactivates the same row (uniqueness preserved)
            existing.status = EventRegistration.Status.REGISTERED
            existing.registered_at, existing.cancelled_at = timezone.now(), None
            existing.student_name, existing.student_email = student_name, student_email
            existing.save()
            return existing
        return event.registrations.create(student_id=student_id, student_name=student_name,
                                          student_email=student_email)


class EventRegistration(models.Model):
    class Status(models.TextChoices):
        REGISTERED = "REGISTERED", "Registered"
        CANCELLED = "CANCELLED", "Cancelled"

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="registrations")
    student_id = models.PositiveBigIntegerField(db_index=True)
    student_name = models.CharField(max_length=160)
    student_email = models.EmailField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.REGISTERED)
    registered_at = models.DateTimeField(default=timezone.now)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["registered_at"]
        # FP7: a duplicate registration is refused by a database constraint.
        constraints = [models.UniqueConstraint(fields=["event", "student_id"], name="unique_student_per_event")]
