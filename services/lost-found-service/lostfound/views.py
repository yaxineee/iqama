import django_filters
from django.db.models import Count, Q
from django.http import Http404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import exceptions, mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from iqama_common.exceptions import BusinessRuleError
from iqama_common.permissions import IsAdmin, IsInternalService, IsStudent
from iqama_common.service_auth import ServiceTokenAuthentication

from .models import LostFoundReport, RecoveryClaim
from .serializers import ClaimSerializer, ModerationSerializer, ReportSerializer


class ReportFilter(django_filters.FilterSet):
    mine = django_filters.BooleanFilter(method="filter_mine")
    date_from = django_filters.DateFilter(field_name="event_date", lookup_expr="gte")
    date_to = django_filters.DateFilter(field_name="event_date", lookup_expr="lte")

    class Meta:
        model = LostFoundReport
        fields = ["report_type", "category", "status"]

    def filter_mine(self, qs, name, value):
        return qs.filter(author_id=self.request.user.uid) if value else qs


class IsAuthorOrAdminForWrites(permissions.BasePermission):
    message = "You can only modify your own reports."

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS or view.action == "claim":
            return True
        return request.user.is_admin or obj.author_id == request.user.uid


class ReportViewSet(viewsets.ModelViewSet):
    """UC-STU-05/06/07, UC-STU-14, UC-ADM-06."""

    serializer_class = ReportSerializer
    filterset_class = ReportFilter
    search_fields = ["title", "description", "place"]
    ordering_fields = ["event_date", "created_at"]

    def get_permissions(self):
        perms = [permissions.IsAuthenticated(), IsAuthorOrAdminForWrites()]
        if self.action in ("create", "claim"):
            perms.append(IsStudent())
        if self.action in ("hide", "restore"):
            perms.append(IsAdmin())
        return perms

    def get_queryset(self):
        qs = LostFoundReport.objects.prefetch_related("claims")
        user = self.request.user
        if user.is_admin:
            return qs
        if self.action == "list" and self.request.query_params.get("mine") not in ("true", "1", "True"):
            # Main list: resolved and hidden reports leave it (UC-STU-05).
            return qs.filter(status=LostFoundReport.Status.OPEN)
        return qs.filter(Q(status=LostFoundReport.Status.OPEN) | Q(author_id=user.uid))

    def get_object(self):
        try:
            return super().get_object()
        except Http404:
            raise exceptions.NotFound("This report is no longer available.")

    def perform_create(self, serializer):
        serializer.save(author_id=self.request.user.uid, author_name=self.request.user.full_name)

    def perform_update(self, serializer):
        if serializer.instance.status == LostFoundReport.Status.HIDDEN and not self.request.user.is_admin:
            raise BusinessRuleError("This report was hidden by the administration and cannot be edited.")
        serializer.save()

    def _set(self, report, status_value, **extra):
        report.status = status_value
        for key, value in extra.items():
            setattr(report, key, value)
        report.save()
        return Response(self.get_serializer(report).data)

    @extend_schema(request=None)
    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        """Object returned or found: the report leaves the main list."""
        report = self.get_object()
        if report.status != LostFoundReport.Status.OPEN:
            raise BusinessRuleError("Only an open report can be marked as resolved.")
        return self._set(report, LostFoundReport.Status.RESOLVED, resolved_at=timezone.now())

    @extend_schema(request=ModerationSerializer)
    @action(detail=True, methods=["post"])
    def hide(self, request, pk=None):
        serializer = ModerationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return self._set(self.get_object(), LostFoundReport.Status.HIDDEN,
                         moderation_reason=serializer.validated_data.get("reason", ""))

    @extend_schema(request=None)
    @action(detail=True, methods=["post"])
    def restore(self, request, pk=None):
        report = self.get_object()
        if report.status != LostFoundReport.Status.HIDDEN:
            raise BusinessRuleError("Only a hidden report can be restored.")
        return self._set(report, LostFoundReport.Status.OPEN, moderation_reason="")

    @extend_schema(request=ClaimSerializer, responses=ClaimSerializer)
    @action(detail=True, methods=["post"])
    def claim(self, request, pk=None):
        """Extension: privately contact the author to recover the object."""
        report = self.get_object()
        user = request.user
        if report.author_id == user.uid:
            raise BusinessRuleError("You cannot send a recovery request on your own report.")
        if report.status != LostFoundReport.Status.OPEN:
            raise BusinessRuleError("This report is no longer open.")
        if report.claims.filter(claimant_id=user.uid).exists():
            raise BusinessRuleError("You have already sent a recovery request for this report.")
        serializer = ClaimSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        claim = serializer.save(report=report, claimant_id=user.uid, claimant_name=user.full_name)
        return Response(ClaimSerializer(claim).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"])
    def claims(self, request, pk=None):
        report = self.get_object()
        if not (request.user.is_admin or report.author_id == request.user.uid):
            self.permission_denied(request, "Only the author can read recovery requests.")
        return Response(ClaimSerializer(report.claims.all(), many=True).data)


class ClaimViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Claims I sent (as claimant) or received (on my reports)."""

    serializer_class = ClaimSerializer
    filterset_fields = ["status", "report"]

    def get_queryset(self):
        user = self.request.user
        qs = RecoveryClaim.objects.select_related("report")
        if user.is_admin:
            return qs
        return qs.filter(Q(claimant_id=user.uid) | Q(report__author_id=user.uid))

    def _decide(self, request, new_status):
        claim = self.get_object()
        if claim.report.author_id != request.user.uid:
            self.permission_denied(request, "Only the report's author can answer this request.")
        if claim.status != RecoveryClaim.Status.PENDING:
            raise BusinessRuleError("This request has already been answered.")
        claim.status = new_status
        claim.decided_at = timezone.now()
        claim.save()
        return Response(self.get_serializer(claim).data)

    @extend_schema(request=None)
    @action(detail=True, methods=["post"])
    def accept(self, request, pk=None):
        return self._decide(request, RecoveryClaim.Status.ACCEPTED)

    @extend_schema(request=None)
    @action(detail=True, methods=["post"])
    def decline(self, request, pk=None):
        return self._decide(request, RecoveryClaim.Status.DECLINED)


# ----------------------------------------------------------------- internal
class InternalUserDataView(APIView):
    authentication_classes = [ServiceTokenAuthentication]
    permission_classes = [IsInternalService]

    def delete(self, request, user_id):
        claims = RecoveryClaim.objects.filter(claimant_id=user_id)
        reports = LostFoundReport.objects.filter(author_id=user_id)
        counts = {"deleted_claims": claims.count(), "deleted_reports": reports.count()}
        claims.delete()
        reports.delete()
        return Response({"service": "lost-found", **counts})


class InternalStatsView(APIView):
    authentication_classes = [ServiceTokenAuthentication]
    permission_classes = [IsInternalService]

    def get(self, request):
        by_type = dict(LostFoundReport.objects.values_list("report_type").annotate(n=Count("id")))
        by_status = dict(LostFoundReport.objects.values_list("status").annotate(n=Count("id")))
        return Response({"service": "lost-found", "reports": {"total": sum(by_status.values()), "by_type": by_type,
                                                              "by_status": by_status}})
