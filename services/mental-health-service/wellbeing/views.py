from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import exceptions, mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from iqama_common.exceptions import BusinessRuleError
from iqama_common.permissions import IsAdmin, IsAdminOrReadOnly, IsInternalService, IsStudent
from iqama_common.registry import call_service
from iqama_common.service_auth import ServiceTokenAuthentication

from .models import PeerSupporter, ResourceCategory, SupportMessage, SupportRequest, WellbeingResource
from .serializers import (
    CategorySerializer,
    MessageSerializer,
    ResourceSerializer,
    SupporterAdminSerializer,
    SupporterSerializer,
    SupportRequestSerializer,
)


# ---------------------------------------------------------------- resources
class CategoryViewSet(viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    permission_classes = [IsAdminOrReadOnly]
    pagination_class = None

    def get_queryset(self):
        published = Count("resources", filter=Q(resources__status=WellbeingResource.Status.PUBLISHED))
        qs = ResourceCategory.objects.annotate(resource_count=published)
        if not self.request.user.is_admin:
            qs = qs.filter(resource_count__gt=0)  # 2a: empty categories are not displayed
        return qs

    def perform_destroy(self, instance):
        if instance.resources.exists():
            raise BusinessRuleError("This category still contains resources.")
        instance.delete()


class ResourceViewSet(viewsets.ModelViewSet):
    """UC-STU-08 / UC-ADM-04."""

    serializer_class = ResourceSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["category", "resource_type", "status"]
    search_fields = ["title", "summary", "content"]
    ordering_fields = ["published_at", "title"]

    def get_queryset(self):
        qs = WellbeingResource.objects.select_related("category")
        if not self.request.user.is_admin:
            qs = qs.filter(status=WellbeingResource.Status.PUBLISHED)
        return qs

    def perform_create(self, serializer):
        serializer.save(created_by_id=self.request.user.uid)

    def perform_update(self, serializer):
        resource = serializer.save()
        if resource.status == WellbeingResource.Status.PUBLISHED:
            self._check(resource)

    def _check(self, resource):
        try:
            resource.check_publishable()
        except DjangoValidationError as exc:
            raise exceptions.ValidationError(exc.message_dict)

    @extend_schema(request=None)
    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        resource = self.get_object()
        self._check(resource)
        resource.status = WellbeingResource.Status.PUBLISHED
        resource.published_at = resource.published_at or timezone.now()
        resource.save()
        return Response(self.get_serializer(resource).data)

    @extend_schema(request=None)
    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        resource = self.get_object()
        resource.status = WellbeingResource.Status.ARCHIVED
        resource.save()
        return Response(self.get_serializer(resource).data)


# ----------------------------------------------------- peer support (extension)
def current_supporter(request):
    return PeerSupporter.objects.filter(user_id=request.user.uid).first()


class SupporterViewSet(viewsets.ModelViewSet):
    """Students browse available supporters; administrators appoint them."""

    def get_serializer_class(self):
        return SupporterAdminSerializer if self.request.user.is_admin else SupporterSerializer

    def get_permissions(self):
        perms = [permissions.IsAuthenticated()]
        if self.action not in ("list", "retrieve", "me"):
            perms.append(IsAdmin())
        return perms

    def get_queryset(self):
        qs = PeerSupporter.objects.all()
        return qs if self.request.user.is_admin else qs.filter(is_available=True)

    def perform_create(self, serializer):
        email = serializer.validated_data.pop("email")
        # Inter-service call: resolve the account through the Identity service API (never its DB).
        response = call_service("identity", "GET", "/internal/v1/users/lookup/", params={"email": email})
        if response.status_code == 404:
            raise exceptions.ValidationError({"email": "No IQAMA account uses this email."})
        if response.status_code != 200:
            raise BusinessRuleError("The identity service could not verify this account.")
        account = response.json()
        if account["role"] != "STUDENT" or not account["is_active"]:
            raise exceptions.ValidationError({"email": "Peer supporters must be active student accounts."})
        if PeerSupporter.objects.filter(user_id=account["id"]).exists():
            raise exceptions.ValidationError({"email": "This student is already a peer supporter."})
        serializer.save(user_id=account["id"], display_name=account["full_name"])

    def perform_update(self, serializer):
        serializer.validated_data.pop("email", None)
        serializer.save()

    @action(detail=False, methods=["get"])
    def me(self, request):
        supporter = current_supporter(request)
        return Response({"is_supporter": bool(supporter),
                         "supporter": SupporterSerializer(supporter).data if supporter else None})


class SupportRequestViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
                            viewsets.GenericViewSet):
    """Confidential: a request is visible ONLY to its student and to its supporter
    (plus unassigned requests to available supporters, anonymised). Administrators
    get aggregated figures only (see `overview`)."""

    serializer_class = SupportRequestSerializer
    filterset_fields = ["status", "topic"]

    def get_permissions(self):
        perms = [permissions.IsAuthenticated()]
        if self.action == "create":
            perms.append(IsStudent())
        if self.action == "overview":
            perms.append(IsAdmin())
        return perms

    def get_queryset(self):
        user = self.request.user
        if user.is_admin and self.action != "overview":
            return SupportRequest.objects.none()
        cond = Q(student_id=user.uid)
        supporter = current_supporter(self.request)
        if supporter:
            cond |= Q(supporter=supporter)
            if supporter.is_available:
                cond |= Q(status=SupportRequest.Status.OPEN, supporter__isnull=True)
        qs = SupportRequest.objects.filter(cond).select_related("supporter").prefetch_related("messages")
        scope = self.request.query_params.get("scope")
        if scope == "mine":
            qs = qs.filter(student_id=user.uid)
        elif scope == "assigned" and supporter:
            qs = qs.filter(supporter=supporter)
        elif scope == "queue" and supporter:
            qs = qs.filter(status=SupportRequest.Status.OPEN, supporter__isnull=True).exclude(student_id=user.uid)
        return qs

    def perform_create(self, serializer):
        user = self.request.user
        preferred = serializer.validated_data.pop("preferred_supporter", None)
        if preferred and preferred.user_id == user.uid:
            raise exceptions.ValidationError({"preferred_supporter": "You cannot choose yourself."})
        serializer.save(student_id=user.uid, student_name=user.full_name, supporter=preferred,
                        status=SupportRequest.Status.ASSIGNED if preferred else SupportRequest.Status.OPEN)

    def _role_on(self, req):
        if req.student_id == self.request.user.uid:
            return SupportMessage.Author.STUDENT
        supporter = current_supporter(self.request)
        if supporter and req.supporter_id == supporter.pk:
            return SupportMessage.Author.SUPPORTER
        return None

    @extend_schema(request=None)
    @action(detail=True, methods=["post"])
    def claim(self, request, pk=None):
        req = self.get_object()
        supporter = current_supporter(request)
        if not supporter or not supporter.is_available:
            self.permission_denied(request, "Only available peer supporters can take a request.")
        if req.student_id == request.user.uid:
            raise BusinessRuleError("You cannot take your own request.")
        if req.status != SupportRequest.Status.OPEN or req.supporter_id:
            raise BusinessRuleError("This request has already been taken.")
        req.supporter, req.status = supporter, SupportRequest.Status.ASSIGNED
        req.save()
        return Response(self.get_serializer(req).data)

    @extend_schema(request=None)
    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        req = self.get_object()
        if not self._role_on(req):
            self.permission_denied(request, "You are not part of this conversation.")
        if req.status == SupportRequest.Status.CLOSED:
            raise BusinessRuleError("This request is already closed.")
        req.status, req.closed_at = SupportRequest.Status.CLOSED, timezone.now()
        req.save()
        return Response(self.get_serializer(req).data)

    @extend_schema(request=MessageSerializer, responses=MessageSerializer(many=True))
    @action(detail=True, methods=["get", "post"])
    def messages(self, request, pk=None):
        req = self.get_object()
        role = self._role_on(req)
        if not role:
            self.permission_denied(request, "Take this request before reading or writing messages.")
        if request.method == "POST":
            if req.status == SupportRequest.Status.CLOSED:
                raise BusinessRuleError("This conversation is closed.")
            serializer = MessageSerializer(data=request.data, context={"request": request})
            serializer.is_valid(raise_exception=True)
            serializer.save(request=req, author_id=request.user.uid, author_role=role)
            req.save(update_fields=["updated_at"])
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(MessageSerializer(req.messages.all(), many=True, context={"request": request}).data)

    @action(detail=False, methods=["get"])
    def overview(self, request):
        """Administrators: aggregated, non-identifying figures only."""
        by_status = dict(SupportRequest.objects.values_list("status").annotate(n=Count("id")))
        by_topic = dict(SupportRequest.objects.values_list("topic").annotate(n=Count("id")))
        return Response({"by_status": by_status, "by_topic": by_topic,
                         "available_supporters": PeerSupporter.objects.filter(is_available=True).count()})


# ----------------------------------------------------------------- internal
class InternalUserDataView(APIView):
    authentication_classes = [ServiceTokenAuthentication]
    permission_classes = [IsInternalService]

    def delete(self, request, user_id):
        requests_qs = SupportRequest.objects.filter(student_id=user_id)
        counts = {"deleted_support_requests": requests_qs.count(),
                  "removed_supporter_profile": PeerSupporter.objects.filter(user_id=user_id).exists()}
        requests_qs.delete()
        SupportMessage.objects.filter(author_id=user_id).delete()
        PeerSupporter.objects.filter(user_id=user_id).delete()  # their requests go back to OPEN below
        SupportRequest.objects.filter(supporter__isnull=True, status=SupportRequest.Status.ASSIGNED).update(
            status=SupportRequest.Status.OPEN)
        return Response({"service": "mental-health", **counts})


class InternalStatsView(APIView):
    authentication_classes = [ServiceTokenAuthentication]
    permission_classes = [IsInternalService]

    def get(self, request):
        return Response({"service": "mental-health",
                         "resources": {"published": WellbeingResource.objects.filter(status="PUBLISHED").count(),
                                       "total": WellbeingResource.objects.count()},
                         "support_requests": dict(SupportRequest.objects.values_list("status").annotate(n=Count("id")))})
