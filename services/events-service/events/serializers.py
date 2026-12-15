from rest_framework import serializers

from .models import Event, EventRegistration


class EventSerializer(serializers.ModelSerializer):
    registered_count = serializers.SerializerMethodField()
    remaining_places = serializers.SerializerMethodField()
    is_full = serializers.SerializerMethodField()
    is_past = serializers.BooleanField(read_only=True)
    my_registration_status = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = ["id", "title", "description", "place", "category", "organizer", "start_at", "end_at", "capacity",
                  "status", "cancel_reason", "registered_count", "remaining_places", "is_full", "is_past",
                  "my_registration_status", "created_at", "updated_at"]
        read_only_fields = ["status", "cancel_reason", "created_at", "updated_at"]

    def _registered(self, obj):
        return sum(1 for r in obj.registrations.all() if r.status == EventRegistration.Status.REGISTERED)

    def get_registered_count(self, obj):
        return self._registered(obj)

    def get_remaining_places(self, obj):
        return None if obj.capacity is None else max(obj.capacity - self._registered(obj), 0)

    def get_is_full(self, obj):
        return obj.capacity is not None and self._registered(obj) >= obj.capacity

    def get_my_registration_status(self, obj):
        uid = str(self.context["request"].user.id)
        reg = next((r for r in obj.registrations.all() if str(r.student_id) == uid), None)
        return reg.status if reg else None

    def validate(self, attrs):
        start = attrs.get("start_at", getattr(self.instance, "start_at", None))
        end = attrs.get("end_at", getattr(self.instance, "end_at", None))
        if start and end and end <= start:
            raise serializers.ValidationError({"end_at": "The end must be after the start."})
        if self.instance and "capacity" in attrs and attrs["capacity"] is not None:
            current = self.instance.registered_count()
            if attrs["capacity"] < current:
                raise serializers.ValidationError(
                    {"capacity": f"The capacity cannot be lower than the {current} current registrations."})
        return attrs


class RegistrationSerializer(serializers.ModelSerializer):
    event_title = serializers.CharField(source="event.title", read_only=True)
    event_start_at = serializers.DateTimeField(source="event.start_at", read_only=True)
    event_place = serializers.CharField(source="event.place", read_only=True)
    event_status = serializers.CharField(source="event.status", read_only=True)

    class Meta:
        model = EventRegistration
        fields = ["id", "event", "event_title", "event_start_at", "event_place", "event_status", "student_id",
                  "student_name", "student_email", "status", "registered_at", "cancelled_at"]


class CancelEventSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True)
