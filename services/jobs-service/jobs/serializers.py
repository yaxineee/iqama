from django.utils import timezone
from rest_framework import serializers

from .models import JobApplication, JobOffer


class JobOfferSerializer(serializers.ModelSerializer):
    is_closed = serializers.BooleanField(read_only=True)
    is_mine = serializers.SerializerMethodField()
    my_application_status = serializers.SerializerMethodField()
    applications_count = serializers.SerializerMethodField()

    class Meta:
        model = JobOffer
        fields = [
            "id", "title", "company_name", "description", "location", "contract_type", "salary_info", "how_to_apply",
            "accepts_applications", "deadline", "status", "review_note", "employer_id", "is_closed", "is_mine",
            "my_application_status", "applications_count", "published_at", "created_at", "updated_at",
        ]
        read_only_fields = ["status", "review_note", "employer_id", "published_at", "created_at", "updated_at"]
        # A local business always publishes under the name carried by its token.
        extra_kwargs = {"company_name": {"required": False}}

    def _user(self):
        return self.context["request"].user

    def get_is_mine(self, obj):
        user = self._user()
        return obj.employer_id is not None and str(obj.employer_id) == str(user.id)

    def get_my_application_status(self, obj):
        user = self._user()
        if not getattr(user, "is_student", False):
            return None
        app = next((a for a in obj.applications.all() if a.student_id == user.uid), None)
        return app.status if app else None

    def get_applications_count(self, obj):
        user = self._user()
        if user.is_admin or self.get_is_mine(obj):
            return sum(1 for a in obj.applications.all() if a.status != JobApplication.Status.WITHDRAWN)
        return None

    def validate_deadline(self, value):
        if value and value < timezone.localdate() and (not self.instance or self.instance.deadline != value):
            raise serializers.ValidationError("The deadline cannot be in the past.")
        return value

    def validate(self, attrs):
        user = self._user()
        if user.is_employer:
            attrs["company_name"] = user.company_name or attrs.get("company_name") or getattr(self.instance, "company_name", "")
        if not attrs.get("company_name", getattr(self.instance, "company_name", "")):
            raise serializers.ValidationError({"company_name": "This field is required."})
        accepts = attrs.get("accepts_applications", getattr(self.instance, "accepts_applications", False))
        how = attrs.get("how_to_apply", getattr(self.instance, "how_to_apply", ""))
        if not accepts and not how:
            raise serializers.ValidationError({"how_to_apply": "Explain how to apply (email, phone or link)."})
        return attrs


class ReviewSerializer(serializers.Serializer):
    note = serializers.CharField(max_length=300, required=False, allow_blank=True)


class ApplicationSerializer(serializers.ModelSerializer):
    offer_title = serializers.CharField(source="offer.title", read_only=True)
    company_name = serializers.CharField(source="offer.company_name", read_only=True)

    class Meta:
        model = JobApplication
        fields = ["id", "offer", "offer_title", "company_name", "student_id", "student_name", "student_email",
                  "contact_phone", "message", "status", "employer_note", "created_at", "updated_at"]
        read_only_fields = ["offer", "student_id", "student_name", "student_email", "status", "employer_note",
                            "created_at", "updated_at"]


class DecisionSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["REVIEWED", "ACCEPTED", "REJECTED"])
    note = serializers.CharField(max_length=300, required=False, allow_blank=True)
