import django_filters
from django.db.models import Count, Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from iqama_common.exceptions import BusinessRuleError
from iqama_common.permissions import IsAdmin, IsInternalService, IsStudent, has_role
from iqama_common.service_auth import ServiceTokenAuthentication

from .models import JobApplication, JobOffer
from .serializers import ApplicationSerializer, DecisionSerializer, JobOfferSerializer, ReviewSerializer

IsAdminOrEmployer = has_role("ADMIN", "EMPLOYER")


class OfferFilter(django_filters.FilterSet):
    open = django_filters.BooleanFilter(method="filter_open", label="Only offers whose deadline has not passed")
    mine = django_filters.BooleanFilter(method="filter_mine")

    class Meta:
        model = JobOffer
        fields = ["contract_type", "status", "accepts_applications"]

    def filter_open(self, qs, name, value):
        today = timezone.localdate()
        cond = Q(deadline__isnull=True) | Q(deadline__gte=today)
        return qs.filter(cond) if value else qs.exclude(cond)

    def filter_mine(self, qs, name, value):
        return qs.filter(employer_id=self.request.user.uid) if value else qs


class CanManageOffer(permissions.BasePermission):
    message = "You can only manage your own job offers."

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS and view.action == "retrieve":
            return True
        if request.user.is_admin:
            return True
        return request.user.is_employer and obj.employer_id == request.user.uid


class JobOfferViewSet(viewsets.ModelViewSet):
    """UC-STU-04 (browse) and UC-ADM-02 (manage). Extension: local businesses submit offers for approval."""

    serializer_class = JobOfferSerializer
    filterset_class = OfferFilter
    search_fields = ["title", "company_name", "description", "location"]
    ordering_fields = ["published_at", "deadline", "created_at"]

    def get_permissions(self):
        perms = [permissions.IsAuthenticated()]
        if self.action not in ("list", "retrieve", "apply"):
            perms += [IsAdminOrEmployer(), CanManageOffer()]
        if self.action in ("publish", "reject"):
            perms.append(IsAdmin())
        if self.action == "apply":
            perms.append(IsStudent())
        return perms

    def get_queryset(self):
        qs = JobOffer.objects.prefetch_related("applications")
        user = self.request.user
        if user.is_admin:
            return qs
        if user.is_employer:
            return qs.filter(Q(status=JobOffer.Status.PUBLISHED) | Q(employer_id=user.uid))
        return qs.filter(status=JobOffer.Status.PUBLISHED)

    def perform_create(self, serializer):
        user = self.request.user
        if user.is_employer:
            # A business always publishes under its own name and never publishes directly.
            serializer.save(created_by_id=user.uid, employer_id=user.uid,
                            company_name=user.company_name or serializer.validated_data["company_name"])
        else:
            serializer.save(created_by_id=user.uid)

    def perform_update(self, serializer):
        offer = serializer.instance
        user = self.request.user
        if user.is_employer:
            if offer.status == JobOffer.Status.ARCHIVED:
                raise BusinessRuleError("An archived offer cannot be edited.")
            # Any change to a published offer goes back to review.
            new_status = JobOffer.Status.PENDING_REVIEW if offer.status == JobOffer.Status.PUBLISHED else offer.status
            serializer.save(status=new_status, company_name=user.company_name or offer.company_name)
        else:
            serializer.save()

    def perform_destroy(self, instance):
        if self.request.user.is_employer and instance.applications.exists():
            raise BusinessRuleError("This offer has applications: archive it instead.")
        instance.delete()

    def _transition(self, offer, allowed_from, to, **extra):
        if offer.status not in allowed_from:
            raise BusinessRuleError(f"Cannot move an offer from {offer.status} to {to}.")
        offer.status = to
        for key, value in extra.items():
            setattr(offer, key, value)
        offer.save()
        return Response(self.get_serializer(offer).data)

    @extend_schema(request=None)
    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        """Employer: send a draft to the administration for approval."""
        offer = self.get_object()
        if request.user.is_admin:
            raise BusinessRuleError("Administrators publish directly.")
        return self._transition(offer, [JobOffer.Status.DRAFT], JobOffer.Status.PENDING_REVIEW, review_note="")

    @extend_schema(request=None)
    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        offer = self.get_object()
        if offer.is_closed:
            raise BusinessRuleError("The deadline has passed; update it before publishing.")
        return self._transition(offer, [JobOffer.Status.DRAFT, JobOffer.Status.PENDING_REVIEW, JobOffer.Status.ARCHIVED],
                                JobOffer.Status.PUBLISHED, published_at=timezone.now(), review_note="")

    @extend_schema(request=ReviewSerializer)
    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        serializer = ReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        note = serializer.validated_data.get("note", "")
        if not note:
            raise BusinessRuleError("Give the business a reason for the rejection.")
        return self._transition(self.get_object(), [JobOffer.Status.PENDING_REVIEW], JobOffer.Status.DRAFT, review_note=note)

    @extend_schema(request=None)
    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        return self._transition(self.get_object(), [s for s in JobOffer.Status.values if s != "ARCHIVED"],
                                JobOffer.Status.ARCHIVED)

    @extend_schema(request=ApplicationSerializer, responses=ApplicationSerializer)
    @action(detail=True, methods=["post"])
    def apply(self, request, pk=None):
        """Extension: a student applies through IQAMA (one application per offer)."""
        offer = self.get_object()
        if not offer.accepts_applications:
            raise BusinessRuleError("This offer does not take applications on IQAMA; see how to apply.")
        if offer.is_closed:
            raise BusinessRuleError("The application deadline has passed.")
        serializer = ApplicationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user
        existing = JobApplication.objects.filter(offer=offer, student_id=user.uid).first()
        if existing and existing.status != JobApplication.Status.WITHDRAWN:
            raise BusinessRuleError("You have already applied to this offer.")
        fields = {**serializer.validated_data, "student_name": user.full_name, "student_email": user.email,
                  "status": JobApplication.Status.SUBMITTED, "employer_note": ""}
        if existing:  # re-applying after a withdrawal reuses the record (uniqueness preserved)
            for key, value in fields.items():
                setattr(existing, key, value)
            existing.save()
            application = existing
        else:
            application = JobApplication.objects.create(offer=offer, student_id=user.uid, **fields)
        return Response(ApplicationSerializer(application).data, status=status.HTTP_201_CREATED)


class ApplicationViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = ApplicationSerializer
    filterset_fields = ["offer", "status"]
    ordering_fields = ["created_at"]

    def get_queryset(self):
        qs = JobApplication.objects.select_related("offer")
        user = self.request.user
        if user.is_admin:
            return qs
        if user.is_employer:
            return qs.filter(offer__employer_id=user.uid).exclude(status=JobApplication.Status.WITHDRAWN)
        return qs.filter(student_id=user.uid)

    @extend_schema(request=None)
    @action(detail=True, methods=["post"])
    def withdraw(self, request, pk=None):
        application = self.get_object()
        if application.student_id != request.user.uid:
            self.permission_denied(request, "You can only withdraw your own application.")
        if application.status in (JobApplication.Status.ACCEPTED, JobApplication.Status.REJECTED,
                                  JobApplication.Status.WITHDRAWN):
            raise BusinessRuleError("This application can no longer be withdrawn.")
        application.status = JobApplication.Status.WITHDRAWN
        application.save()
        return Response(self.get_serializer(application).data)

    @extend_schema(request=DecisionSerializer)
    @action(detail=True, methods=["post"])
    def decide(self, request, pk=None):
        application = self.get_object()
        user = request.user
        if not (user.is_admin or (user.is_employer and application.offer.employer_id == user.uid)):
            self.permission_denied(request, "Only the offer's owner can process applications.")
        if application.status in (JobApplication.Status.WITHDRAWN, JobApplication.Status.ACCEPTED,
                                  JobApplication.Status.REJECTED):
            raise BusinessRuleError("This application is already closed.")
        serializer = DecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        application.status = serializer.validated_data["status"]
        application.employer_note = serializer.validated_data.get("note", "")
        application.save()
        return Response(self.get_serializer(application).data)


# ----------------------------------------------------------------- internal
class InternalUserDataView(APIView):
    authentication_classes = [ServiceTokenAuthentication]
    permission_classes = [IsInternalService]

    def delete(self, request, user_id):
        applications = JobApplication.objects.filter(student_id=user_id)
        offers = JobOffer.objects.filter(employer_id=user_id)
        counts = {"deleted_applications": applications.count(), "deleted_offers": offers.count()}
        applications.delete()
        offers.delete()  # cascades to the applications received by those offers
        return Response({"service": "jobs", **counts})


class InternalStatsView(APIView):
    authentication_classes = [ServiceTokenAuthentication]
    permission_classes = [IsInternalService]

    def get(self, request):
        by_status = dict(JobOffer.objects.values_list("status").annotate(n=Count("id")))
        return Response({"service": "jobs", "offers": {"total": sum(by_status.values()), "by_status": by_status},
                         "applications": JobApplication.objects.count()})
