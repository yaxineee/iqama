from django.core.exceptions import ValidationError
from django.db import models


class ResourceCategory(models.Model):
    name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=80, unique=True)
    description = models.CharField(max_length=255, blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "name"]
        verbose_name_plural = "resource categories"

    def __str__(self):
        return self.name


class WellbeingResource(models.Model):
    """Informative resource (UC-STU-08 / UC-ADM-04). Does not replace professional advice."""

    class Type(models.TextChoices):
        ARTICLE = "ARTICLE", "Article"
        VIDEO = "VIDEO", "Video"
        EXERCISE = "EXERCISE", "Exercise"
        LINK = "LINK", "Link"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PUBLISHED = "PUBLISHED", "Published"
        ARCHIVED = "ARCHIVED", "Archived"

    title = models.CharField(max_length=150)
    summary = models.CharField(max_length=300, blank=True)
    content = models.TextField(blank=True, max_length=20000)
    url = models.URLField(blank=True)
    resource_type = models.CharField(max_length=8, choices=Type.choices)
    category = models.ForeignKey(ResourceCategory, on_delete=models.PROTECT, related_name="resources")
    status = models.CharField(max_length=9, choices=Status.choices, default=Status.DRAFT, db_index=True)
    created_by_id = models.PositiveBigIntegerField()
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["category__order", "-published_at", "title"]

    def __str__(self):
        return self.title

    def check_publishable(self):
        if not (self.content or self.url):
            raise ValidationError({"content": "Content or a link is required before publication."})


# ------------------------------------------------------------------ extension
class PeerSupporter(models.Model):
    """A trained student volunteer, appointed by the administration (overview image: peer support)."""

    user_id = models.PositiveBigIntegerField(unique=True)
    display_name = models.CharField(max_length=160)
    bio = models.CharField(max_length=400, blank=True)
    topics = models.CharField(max_length=200, blank=True, help_text="Comma-separated SupportRequest topics.")
    is_available = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["display_name"]

    def __str__(self):
        return self.display_name


class SupportRequest(models.Model):
    """Confidential request for peer support. Never exposed to administrators' content views."""

    class Topic(models.TextChoices):
        STRESS = "STRESS", "Stress & exams"
        LONELINESS = "LONELINESS", "Loneliness"
        ADAPTATION = "ADAPTATION", "Adapting to residence life"
        SLEEP = "SLEEP", "Sleep"
        STUDIES = "STUDIES", "Study balance"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Waiting for a supporter"
        ASSIGNED = "ASSIGNED", "In progress"
        CLOSED = "CLOSED", "Closed"

    student_id = models.PositiveBigIntegerField(db_index=True)
    student_name = models.CharField(max_length=160)
    is_anonymous = models.BooleanField(default=True, help_text="Hide the student's name from supporters.")
    topic = models.CharField(max_length=10, choices=Topic.choices)
    message = models.TextField(max_length=3000)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.OPEN, db_index=True)
    supporter = models.ForeignKey(PeerSupporter, null=True, blank=True, on_delete=models.SET_NULL,
                                  related_name="requests")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-updated_at"]


class SupportMessage(models.Model):
    """Asynchronous confidential messages (real-time chat is out of scope, spec §1.3)."""

    class Author(models.TextChoices):
        STUDENT = "STUDENT", "Student"
        SUPPORTER = "SUPPORTER", "Peer supporter"

    request = models.ForeignKey(SupportRequest, on_delete=models.CASCADE, related_name="messages")
    author_id = models.PositiveBigIntegerField()
    author_role = models.CharField(max_length=9, choices=Author.choices)
    body = models.TextField(max_length=3000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
