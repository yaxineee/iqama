from django.db import models
from django.utils import timezone


class JobOffer(models.Model):
    class ContractType(models.TextChoices):
        INTERNSHIP = "INTERNSHIP", "Internship"
        PART_TIME = "PART_TIME", "Part-time"
        FULL_TIME = "FULL_TIME", "Full-time"
        TEMPORARY = "TEMPORARY", "Temporary"  # extension: "part-time & temporary jobs" (overview image)
        FREELANCE = "FREELANCE", "Freelance"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PENDING_REVIEW = "PENDING_REVIEW", "Pending review"  # extension: employer offers need approval
        PUBLISHED = "PUBLISHED", "Published"
        ARCHIVED = "ARCHIVED", "Archived"

    title = models.CharField(max_length=150)
    company_name = models.CharField(max_length=150)
    description = models.TextField(max_length=6000)
    location = models.CharField(max_length=150)
    contract_type = models.CharField(max_length=12, choices=ContractType.choices)
    salary_info = models.CharField(max_length=100, blank=True)
    how_to_apply = models.CharField(max_length=300, blank=True, help_text="Email, phone number or link.")
    accepts_applications = models.BooleanField(default=False, help_text="Extension: apply through IQAMA.")
    deadline = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT, db_index=True)
    review_note = models.CharField(max_length=300, blank=True)
    # References to Identity.User by identifier only.
    created_by_id = models.PositiveBigIntegerField()
    employer_id = models.PositiveBigIntegerField(null=True, blank=True, db_index=True,
                                                 help_text="Set when a local business owns the offer.")
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-published_at", "-created_at"]

    def __str__(self):
        return f"{self.title} — {self.company_name}"

    @property
    def is_closed(self):
        return bool(self.deadline and self.deadline < timezone.localdate())


class JobApplication(models.Model):
    """Extension (overview image: "submit applications")."""

    class Status(models.TextChoices):
        SUBMITTED = "SUBMITTED", "Submitted"
        REVIEWED = "REVIEWED", "Reviewed"
        ACCEPTED = "ACCEPTED", "Accepted"
        REJECTED = "REJECTED", "Rejected"
        WITHDRAWN = "WITHDRAWN", "Withdrawn"

    offer = models.ForeignKey(JobOffer, on_delete=models.CASCADE, related_name="applications")
    student_id = models.PositiveBigIntegerField(db_index=True)
    student_name = models.CharField(max_length=160)
    student_email = models.EmailField()
    contact_phone = models.CharField(max_length=30, blank=True)
    message = models.TextField(max_length=3000)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SUBMITTED)
    employer_note = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["offer", "student_id"], name="one_application_per_offer")]
