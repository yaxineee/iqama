from rest_framework import serializers

from .models import RequestStatus, RequestStatusHistory, ResidenceRequest


class HistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = RequestStatusHistory
        fields = ["id", "old_status", "new_status", "changed_by_role", "comment", "changed_at"]


class ResidenceRequestSerializer(serializers.ModelSerializer):
    history = HistorySerializer(many=True, read_only=True)
    allowed_transitions = serializers.SerializerMethodField()

    class Meta:
        model = ResidenceRequest
        fields = ["id", "reference", "request_type", "category", "area", "residence", "block", "room", "title",
                  "description", "status", "student_id", "student_name", "student_email", "allowed_transitions",
                  "history", "created_at", "updated_at"]
        # The student can never choose or change the status (UC-STU-12).
        read_only_fields = ["reference", "status", "student_id", "student_name", "student_email", "created_at",
                            "updated_at"]

    def get_allowed_transitions(self, obj):
        if not self.context["request"].user.is_admin:
            return []
        return [s for s in RequestStatus.values if obj.can_move_to(s)]

    def validate(self, attrs):
        rtype, category = attrs.get("request_type"), attrs.get("category")
        if rtype == ResidenceRequest.Type.ADMINISTRATIVE and category not in ResidenceRequest.ADMIN_CATEGORIES:
            raise serializers.ValidationError({"category": "Choose an administrative category."})
        if rtype != ResidenceRequest.Type.ADMINISTRATIVE and category in {"CERTIFICATE", "ROOM_CHANGE"}:
            raise serializers.ValidationError({"category": "This category is for administrative requests."})
        if rtype == ResidenceRequest.Type.MAINTENANCE and attrs.get("area") == "ROOM" and not attrs.get("room"):
            raise serializers.ValidationError({"room": "Indicate the room concerned."})
        return attrs


class StatusChangeSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=RequestStatus.choices)
    comment = serializers.CharField(max_length=2000, required=False, allow_blank=True)

    def validate(self, attrs):
        if attrs["status"] == RequestStatus.REJECTED and not attrs.get("comment", "").strip():
            raise serializers.ValidationError({"comment": "Give a reason when rejecting a request."})
        return attrs
