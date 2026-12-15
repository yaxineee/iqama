import django_filters
from django.db.models import Count, Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from iqama_common.exceptions import BusinessRuleError
from iqama_common.permissions import IsAdmin, IsAdminOrReadOnly, IsInternalService, IsStudent
from iqama_common.service_auth import ServiceTokenAuthentication

from .models import Event, EventRegistration
from .serializers import CancelEventSerializer, EventSerializer, RegistrationSerializer


class EventFilter(django_filters.FilterSet):
    when = django_filters.ChoiceFilter(choices=[("upcoming", "upcoming"), ("past", "past")], method="filter_when")
    date_from = django_filters.DateFilter(field_name="start_at", lookup_expr="date__gte")
    date_to = django_filters.DateFilter(field_name="start_at", lookup_expr="date__lte")

    class Meta:
        model = Event
        fields = ["category", "status"]

    def filter_when(self, qs, name, value):
        now = timezone.now()
        return qs.filter(start_at__gt=now) if value == "upcoming" else qs.filter(start_at__lte=now).order_by("-start_at")


class EventViewSet(viewsets.ModelViewSet):
    """UC-STU-09/10/11 and UC-ADM-03."""

    serializer_class = EventSerializer
    filterset_class = EventFilter
    search_fields = ["title", "description", "place", "organizer"]
    ordering_fields = ["start_at", "created_at"]

    def get_permissions(self):
        perms = [permissions.IsAuthenticated(), IsAdminOrReadOnly()]
        if self.action in ("register", "cancel_registration"):
            perms = [permissions.IsAuthenticated(), IsStudent()]
        elif self.action == "my_registrations":
            perms = [permissions.IsAuthenticated()]
        elif self.action in ("registrations", "publish", "cancel"):
            perms = [permissions.IsAuthenticated(), IsAdmin()]
        return perms

    def get_queryset(self):
        qs = Event.objects.prefetch_related("registrations")
        if self.request.user.is_admin:
            return qs
        if self.action == "list":
            return qs.filter(status=Event.Status.PUBLISHED)
        # A cancelled event stays readable so registered students can see what happened.
        return qs.filter(status__in=[Event.Status.PUBLISHED, Event.Status.CANCELLED])

    def perform_create(self, serializer):
        serializer.save(created_by_id=self.request.user.uid)

    def perform_destroy(self, instance):
        if instance.registrations.exists():
            raise BusinessRuleError("This event has registrations: cancel it instead (registrations are kept).")
        instance.delete()

    @extend_schema(request=None)
    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        event = self.get_object()
        if event.status != Event.Status.DRAFT:
            raise BusinessRuleError("Only a draft event can be published.")
        if event.is_past:
            raise BusinessRuleError("This event is in the past.")
        event.status = Event.Status.PUBLISHED
        event.save()
        return Response(self.get_serializer(event).data)

    @extend_schema(request=CancelEventSerializer)
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        event = self.get_object()
        if event.status == Event.Status.CANCELLED:
            raise BusinessRuleError("This event is already cancelled.")
        serializer = CancelEventSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event.status, event.cancel_reason = Event.Status.CANCELLED, serializer.validated_data.get("reason", "")
        event.save()
        return Response(self.get_serializer(event).data)

    @extend_schema(request=None, responses=RegistrationSerializer)
    @action(detail=True, methods=["post"])
    def register(self, request, pk=None):
        event = self.get_object()
        user = request.user
        try:
            registration = event.register(student_id=user.uid, student_name=user.full_name, student_email=user.email)
        except ValueError as exc:
            raise BusinessRuleError(str(exc))
        return Response(RegistrationSerializer(registration).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=None, responses=RegistrationSerializer)
    @action(detail=True, methods=["post"], url_path="cancel-registration")
    def cancel_registration(self, request, pk=None):
        event = self.get_object()
        registration = event.registrations.filter(student_id=request.user.uid,
                                                  status=EventRegistration.Status.REGISTERED).first()
        if not registration:
            raise BusinessRuleError("You are not registered for this event.")
        if event.is_past:
            raise BusinessRuleError("The event has already started; the registration can no longer be cancelled.")
        registration.status, registration.cancelled_at = EventRegistration.Status.CANCELLED, timezone.now()
        registration.save()
        return Response(RegistrationSerializer(registration).data)

    @action(detail=True, methods=["get"])
    def registrations(self, request, pk=None):
        """Participants list for the administration."""
        event = self.get_object()
        qs = event.registrations.all()
        if request.query_params.get("status"):
            qs = qs.filter(status=request.query_params["status"])
        return Response(RegistrationSerializer(qs, many=True).data)

    @action(detail=False, methods=["get"], url_path="my-registrations")
    def my_registrations(self, request):
        qs = EventRegistration.objects.filter(student_id=request.user.uid).select_related("event")
        if request.query_params.get("status"):
            qs = qs.filter(status=request.query_params["status"])
        page = self.paginate_queryset(qs.order_by("-event__start_at"))
        return self.get_paginated_response(RegistrationSerializer(page, many=True).data)


class InternalUserDataView(APIView):
    authentication_classes = [ServiceTokenAuthentication]
    permission_classes = [IsInternalService]

    def delete(self, request, user_id):
        qs = EventRegistration.objects.filter(student_id=user_id)
        count = qs.count()
        qs.delete()
        return Response({"service": "events", "deleted_registrations": count})


class InternalStatsView(APIView):
    authentication_classes = [ServiceTokenAuthentication]
    permission_classes = [IsInternalService]

    def get(self, request):
        by_status = dict(Event.objects.values_list("status").annotate(n=Count("id")))
        active = EventRegistration.objects.filter(status=EventRegistration.Status.REGISTERED).count()
        upcoming = Event.objects.filter(Q(status=Event.Status.PUBLISHED) & Q(start_at__gt=timezone.now())).count()
        return Response({"service": "events", "events": {"total": sum(by_status.values()), "by_status": by_status,
                                                         "upcoming": upcoming}, "registrations": active})
