from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import Category, Listing


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug", "kind", "is_active"]


class ListingSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    category_slug = serializers.CharField(source="category.slug", read_only=True)
    is_owner = serializers.SerializerMethodField()

    class Meta:
        model = Listing
        fields = [
            "id", "listing_type", "transaction_type", "condition", "exchange_wish", "service_direction", "budget",
            "title", "description", "category", "category_name", "category_slug", "price", "contact_info", "status",
            "moderation_reason", "owner_id", "owner_name", "is_owner", "created_at", "updated_at",
        ]
        # owner is always taken from the token, status changes go through dedicated actions.
        read_only_fields = ["status", "moderation_reason", "owner_id", "owner_name", "created_at", "updated_at"]

    def get_is_owner(self, obj):
        user = self.context["request"].user
        return str(obj.owner_id) == str(getattr(user, "id", ""))

    def validate_category(self, value):
        if not value.is_active:
            raise serializers.ValidationError("This category is not available.")
        return value

    def validate(self, attrs):
        if self.instance and "listing_type" in attrs and attrs["listing_type"] != self.instance.listing_type:
            raise serializers.ValidationError({"listing_type": "The listing type cannot be changed."})
        candidate = Listing(**{**self._current_values(), **attrs})
        try:
            candidate.clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict)
        # clean() normalises fields that do not apply to the listing type
        for field in ("transaction_type", "condition", "exchange_wish", "service_direction", "budget"):
            attrs[field] = getattr(candidate, field)
        return attrs

    def _current_values(self):
        if not self.instance:
            return {}
        return {f.name: getattr(self.instance, f.name) for f in Listing._meta.concrete_fields if f.name != "id"}


class ModerationSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True)
