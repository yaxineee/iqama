from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class LostFoundReport(models.Model):
    class Type(models.TextChoices):
        LOST = "LOST", "Lost"
        FOUND = "FOUND", "Found"

    class Category(models.TextChoices):
        DOCUMENTS = "DOCUMENTS", "Documents"
        KEYS = "KEYS", "Keys"
        ELECTRONICS = "ELECTRONICS", "Electronics"
        CLOTHING = "CLOTHING", "Clothing"
        BAGS = "BAGS", "Bags"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        RESOLVED = "RESOLVED", "Resolved"
        HIDDEN = "HIDDEN", "Hidden by moderation"

    report_type = models.CharField(max_length=5, choices=Type.choices)
    title = models.CharField(max_length=120)
    description = models.TextField(max_length=3000)
    category = models.CharField(max_length=12, choices=Category.choices)
    event_date = models.DateField(help_text="Date the object was lost or found.")
    place = models.CharField(max_length=150, blank=True)
    contact_info = models.CharField(max_length=200)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.OPEN, db_index=True)
    moderation_reason = models.CharField(max_length=255, blank=True)
    author_id = models.PositiveBigIntegerField(db_index=True)
    author_name = models.CharField(max_length=160)
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-event_date", "-created_at"]
        indexes = [models.Index(fields=["status", "report_type", "category"])]

    def __str__(self):
        return f"[{self.report_type}] {self.title}"

    def clean(self):
        if self.event_date and self.event_date > timezone.localdate():
            raise ValidationError({"event_date": "The date cannot be in the future."})


class RecoveryClaim(models.Model):
    """Extension (overview image: arrange a safe way to recover the object).

    A student who believes a FOUND object is theirs (or who found a LOST one)
    sends a private message to the author; only the author and admins see it.
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACCEPTED = "ACCEPTED", "Accepted"
        DECLINED = "DECLINED", "Declined"

    report = models.ForeignKey(LostFoundReport, on_delete=models.CASCADE, related_name="claims")
    claimant_id = models.PositiveBigIntegerField(db_index=True)
    claimant_name = models.CharField(max_length=160)
    claimant_contact = models.CharField(max_length=200)
    message = models.TextField(max_length=2000, help_text="Proof of ownership or where the object is.")
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["report", "claimant_id"], name="one_claim_per_report")]
