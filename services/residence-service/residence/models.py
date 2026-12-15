from django.db import models, transaction


class RequestStatus(models.TextChoices):
    NEW = "NEW", "New"
    IN_PROGRESS = "IN_PROGRESS", "In progress"
    RESOLVED = "RESOLVED", "Resolved"
    REJECTED = "REJECTED", "Rejected"


# UC-ADM-05: allowed transitions. RESOLVED and REJECTED are final.
TRANSITIONS = {
    RequestStatus.NEW: {RequestStatus.IN_PROGRESS, RequestStatus.REJECTED},
    RequestStatus.IN_PROGRESS: {RequestStatus.RESOLVED, RequestStatus.REJECTED},
    RequestStatus.RESOLVED: set(),
    RequestStatus.REJECTED: set(),
}


class ResidenceRequest(models.Model):
    class Type(models.TextChoices):
        MAINTENANCE = "MAINTENANCE", "Maintenance"
        COMPLAINT = "COMPLAINT", "Complaint"
        ADMINISTRATIVE = "ADMINISTRATIVE", "Administrative request"  # extension (overview image)

    class Category(models.TextChoices):
        PLUMBING = "PLUMBING", "Plumbing"
        ELECTRICITY = "ELECTRICITY", "Electricity"
        FURNITURE = "FURNITURE", "Furniture"
        CLEANING = "CLEANING", "Cleaning"
        NOISE = "NOISE", "Noise"
        SECURITY = "SECURITY", "Security"
        CERTIFICATE = "CERTIFICATE", "Residence certificate"  # extension
        ROOM_CHANGE = "ROOM_CHANGE", "Room change"  # extension
        OTHER = "OTHER", "Other"

    class Area(models.TextChoices):
        ROOM = "ROOM", "My room"
        SHARED = "SHARED", "Shared area"  # extension: shared facilities (overview image)

    ADMIN_CATEGORIES = {Category.CERTIFICATE, Category.ROOM_CHANGE, Category.OTHER}

    reference = models.CharField(max_length=20, unique=True, editable=False, blank=True)
    request_type = models.CharField(max_length=14, choices=Type.choices)
    category = models.CharField(max_length=12, choices=Category.choices)
    area = models.CharField(max_length=6, choices=Area.choices, default=Area.ROOM)
    residence = models.CharField(max_length=120, blank=True)
    block = models.CharField(max_length=30, blank=True)
    room = models.CharField(max_length=30, blank=True)
    title = models.CharField(max_length=150)
    description = models.TextField(max_length=4000)
    status = models.CharField(max_length=11, choices=RequestStatus.choices, default=RequestStatus.NEW, db_index=True)
    student_id = models.PositiveBigIntegerField(db_index=True)
    student_name = models.CharField(max_length=160)
    student_email = models.EmailField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "request_type"])]

    def __str__(self):
        return f"{self.reference} {self.title}"

    def can_move_to(self, new_status):
        return new_status in TRANSITIONS[RequestStatus(self.status)]

    @classmethod
    @transaction.atomic
    def submit(cls, *, student_id, student_name, student_email="", **fields):
        """Creates the request, its reference and the first history line (FP8)."""
        req = cls.objects.create(student_id=student_id, student_name=student_name, student_email=student_email,
                                 status=RequestStatus.NEW, **fields)
        req.reference = f"RES-{req.created_at:%Y}-{req.pk:05d}"
        req.save(update_fields=["reference"])
        req.history.create(old_status="", new_status=RequestStatus.NEW, changed_by_id=student_id,
                           changed_by_role="STUDENT", comment="")
        return req

    @transaction.atomic
    def change_status(self, new_status, *, by_id, by_role, comment=""):
        old = self.status
        self.status = new_status
        self.save(update_fields=["status", "updated_at"])
        return self.history.create(old_status=old, new_status=new_status, changed_by_id=by_id,
                                   changed_by_role=by_role, comment=comment)


class RequestStatusHistory(models.Model):
    request = models.ForeignKey(ResidenceRequest, on_delete=models.CASCADE, related_name="history")
    old_status = models.CharField(max_length=11, choices=RequestStatus.choices, blank=True)
    new_status = models.CharField(max_length=11, choices=RequestStatus.choices)
    changed_by_id = models.PositiveBigIntegerField()
    changed_by_role = models.CharField(max_length=10)
    comment = models.TextField(blank=True, max_length=2000)
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["changed_at", "id"]
        verbose_name_plural = "request status history"
