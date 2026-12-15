from django.utils import timezone
from rest_framework import serializers

from .models import LostFoundReport, RecoveryClaim


class ReportSerializer(serializers.ModelSerializer):
    is_owner = serializers.SerializerMethodField()
    pending_claims = serializers.SerializerMethodField()
    my_claim_status = serializers.SerializerMethodField()

    class Meta:
        model = LostFoundReport
        fields = ["id", "report_type", "title", "description", "category", "event_date", "place", "contact_info",
                  "status", "moderation_reason", "author_id", "author_name", "is_owner", "pending_claims",
                  "my_claim_status", "resolved_at", "created_at", "updated_at"]
        read_only_fields = ["status", "moderation_reason", "author_id", "author_name", "resolved_at",
                            "created_at", "updated_at"]

    def _uid(self):
        return str(getattr(self.context["request"].user, "id", ""))

    def get_is_owner(self, obj):
        return str(obj.author_id) == self._uid()

    def get_pending_claims(self, obj):
        user = self.context["request"].user
        if self.get_is_owner(obj) or user.is_admin:
            return sum(1 for c in obj.claims.all() if c.status == RecoveryClaim.Status.PENDING)
        return None

    def get_my_claim_status(self, obj):
        claim = next((c for c in obj.claims.all() if str(c.claimant_id) == self._uid()), None)
        return claim.status if claim else None

    def validate_event_date(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("The date cannot be in the future.")
        return value


class ClaimSerializer(serializers.ModelSerializer):
    report_title = serializers.CharField(source="report.title", read_only=True)
    report_type = serializers.CharField(source="report.report_type", read_only=True)

    class Meta:
        model = RecoveryClaim
        fields = ["id", "report", "report_title", "report_type", "claimant_id", "claimant_name", "claimant_contact",
                  "message", "status", "created_at", "decided_at"]
        read_only_fields = ["report", "claimant_id", "claimant_name", "status", "created_at", "decided_at"]


class ModerationSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True)
