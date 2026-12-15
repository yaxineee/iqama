from rest_framework import serializers

from .models import PeerSupporter, ResourceCategory, SupportMessage, SupportRequest, WellbeingResource

DISCLAIMER = ("These resources are informative and do not replace the advice of a health professional. "
              "In an emergency, contact the emergency services or the university health centre.")


class CategorySerializer(serializers.ModelSerializer):
    resource_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = ResourceCategory
        fields = ["id", "name", "slug", "description", "order", "resource_count"]


class ResourceSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    category_slug = serializers.CharField(source="category.slug", read_only=True)
    disclaimer = serializers.SerializerMethodField()

    class Meta:
        model = WellbeingResource
        fields = ["id", "title", "summary", "content", "url", "resource_type", "category", "category_name", "category_slug", "status",
                  "published_at", "created_at", "updated_at", "disclaimer"]
        read_only_fields = ["status", "published_at", "created_at", "updated_at"]

    def get_disclaimer(self, obj):
        return DISCLAIMER


class SupporterSerializer(serializers.ModelSerializer):
    class Meta:
        model = PeerSupporter
        fields = ["id", "display_name", "bio", "topics", "is_available"]


class SupporterAdminSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(write_only=True, help_text="Email of an existing IQAMA account.")
    active_requests = serializers.SerializerMethodField()

    class Meta:
        model = PeerSupporter
        fields = ["id", "user_id", "email", "display_name", "bio", "topics", "is_available", "active_requests",
                  "created_at"]
        read_only_fields = ["user_id", "display_name", "created_at"]

    def get_active_requests(self, obj):
        return obj.requests.filter(status=SupportRequest.Status.ASSIGNED).count()

    def validate_topics(self, value):
        topics = [t.strip().upper() for t in value.split(",") if t.strip()]
        unknown = set(topics) - set(SupportRequest.Topic.values)
        if unknown:
            raise serializers.ValidationError(f"Unknown topics: {', '.join(sorted(unknown))}.")
        return ",".join(topics)


class MessageSerializer(serializers.ModelSerializer):
    is_mine = serializers.SerializerMethodField()

    class Meta:
        model = SupportMessage
        fields = ["id", "author_role", "body", "is_mine", "created_at"]
        read_only_fields = ["author_role", "created_at"]

    def get_is_mine(self, obj):
        return str(obj.author_id) == str(self.context["request"].user.id)


class SupportRequestSerializer(serializers.ModelSerializer):
    """Shape depends on the viewer: the supporter never sees the name of an anonymous student."""

    supporter_name = serializers.CharField(source="supporter.display_name", read_only=True, default=None)
    preferred_supporter = serializers.PrimaryKeyRelatedField(
        queryset=PeerSupporter.objects.filter(is_available=True), write_only=True, required=False, allow_null=True)
    viewer_role = serializers.SerializerMethodField()
    message_count = serializers.SerializerMethodField()

    class Meta:
        model = SupportRequest
        fields = ["id", "topic", "message", "is_anonymous", "student_name", "status", "supporter", "supporter_name",
                  "preferred_supporter", "viewer_role", "message_count", "created_at", "updated_at", "closed_at"]
        read_only_fields = ["student_name", "status", "supporter", "created_at", "updated_at", "closed_at"]

    def get_viewer_role(self, obj):
        return "STUDENT" if str(obj.student_id) == str(self.context["request"].user.id) else "SUPPORTER"

    def get_message_count(self, obj):
        return obj.messages.count()

    def to_representation(self, obj):
        data = super().to_representation(obj)
        if data["viewer_role"] == "SUPPORTER" and obj.is_anonymous:
            data["student_name"] = None
        return data
