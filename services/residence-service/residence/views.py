from django.db.models import Count
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from iqama_common.exceptions import BusinessRuleError
from iqama_common.permissions import IsAdmin, IsInternalService, IsStudent
from iqama_common.service_auth import ServiceTokenAuthentication

from .models import ResidenceRequest
from .serializers import ResidenceRequestSerializer, StatusChangeSerializer


class ResidenceRequestViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
                              viewsets.GenericViewSet):
    """UC-STU-12 (submit), UC-STU-13 (track own), UC-ADM-05 (process)."""

    serializer_class = ResidenceRequestSerializer
    filterset_fields = ["status", "request_type", "category", "area"]
    search_fields = ["reference", "title", "description", "student_name", "room", "block"]
    ordering_fields = ["created_at", "updated_at", "status"]

    def get_permissions(self):
        perms = [permissions.IsAuthenticated()]
        if self.action == "create":
            perms.append(IsStudent())
        elif self.action == "change_status":
            perms.append(IsAdmin())
        return perms

    def get_queryset(self):
        qs = ResidenceRequest.objects.prefetch_related("history")
        user = self.request.user
        if user.is_admin:
            return qs
        # A student only sees their own requests (ownership checked server-side).
        return qs.filter(student_id=user.uid)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user
        req = ResidenceRequest.submit(student_id=user.uid, student_name=user.full_name, student_email=user.email,
                                      **serializer.validated_data)
        return Response(self.get_serializer(req).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=StatusChangeSerializer, responses=ResidenceRequestSerializer)
    @action(detail=True, methods=["post"], url_path="status")
    def change_status(self, request, pk=None):
        req = self.get_object()
        serializer = StatusChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_status = serializer.validated_data["status"]
        if not req.can_move_to(new_status):
            raise BusinessRuleError(f"Transition {req.status} → {new_status} is not allowed.")
        req.change_status(new_status, by_id=request.user.uid, by_role="ADMIN",
                          comment=serializer.validated_data.get("comment", ""))
        req.refresh_from_db()
        return Response(self.get_serializer(req).data)

    @action(detail=False, methods=["get"], permission_classes=[permissions.IsAuthenticated, IsAdmin])
    def summary(self, request):
        """Counters for the administration dashboard."""
        return Response({"by_status": dict(ResidenceRequest.objects.values_list("status").annotate(n=Count("id"))),
                         "by_type": dict(ResidenceRequest.objects.values_list("request_type").annotate(n=Count("id")))})


class InternalUserDataView(APIView):
    authentication_classes = [ServiceTokenAuthentication]
    permission_classes = [IsInternalService]

    def delete(self, request, user_id):
        qs = ResidenceRequest.objects.filter(student_id=user_id)
        count = qs.count()
        qs.delete()
        return Response({"service": "residence", "deleted_requests": count})


class InternalStatsView(APIView):
    authentication_classes = [ServiceTokenAuthentication]
    permission_classes = [IsInternalService]

    def get(self, request):
        by_status = dict(ResidenceRequest.objects.values_list("status").annotate(n=Count("id")))
        return Response({"service": "residence", "requests": {"total": sum(by_status.values()), "by_status": by_status}})
