from django.db import models


class ServiceInstance(models.Model):
    """One running instance of a service (a service may have several instances)."""

    class Status(models.TextChoices):
        UP = "UP", "Up"
        DOWN = "DOWN", "Down"

    service_name = models.CharField(max_length=64, db_index=True)
    instance_id = models.CharField(max_length=128, unique=True)
    host = models.CharField(max_length=255)
    port = models.PositiveIntegerField()
    base_url = models.URLField(max_length=255)
    health_url = models.URLField(max_length=255)
    metadata = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.UP)
    consecutive_failures = models.PositiveIntegerField(default=0)
    registered_at = models.DateTimeField(auto_now_add=True)
    last_heartbeat = models.DateTimeField()
    last_check = models.DateTimeField(null=True, blank=True)
    last_status_change = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["service_name", "instance_id"]
        indexes = [models.Index(fields=["service_name", "status"])]

    def __str__(self):
        return f"{self.service_name}/{self.instance_id} ({self.status})"
