import django_filters
from django.http import Http404
from django.db.models import Count, Q
from drf_spectacular.utils import extend_schema
from rest_framework import exceptions, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from iqama_common.exceptions import BusinessRuleError
from iqama_common.permissions import IsAdmin, IsAdminOrReadOnly, IsInternalService, IsStudent
from iqama_common.service_auth import ServiceTokenAuthentication

from .models import Category, Listing
from .serializers import CategorySerializer, ListingSerializer, ModerationSerializer


class CategoryViewSet(viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    permission_classes = [IsAdminOrReadOnly]
    pagination_class = None
    filterset_fields = ["kind"]

    def get_queryset(self):
        qs = Category.objects.all()
        if not getattr(self.request.user, "is_admin", False):
            qs = qs.filter(is_active=True)
        return qs

    def perform_destroy(self, instance):
        if instance.listings.exists():
            raise BusinessRuleError("This category is used by listings; deactivate it instead.")
        instance.delete()


class ListingFilter(django_filters.FilterSet):
    min_price = django_filters.NumberFilter(field_name="price", lookup_expr="gte")
    max_price = django_filters.NumberFilter(field_name="price", lookup_expr="lte")
    mine = django_filters.BooleanFilter(method="filter_mine")

    class Meta:
        model = Listing
        fields = ["listing_type", "transaction_type", "service_direction", "category", "condition", "status"]

    def filter_mine(self, queryset, name, value):
        if value:
            return queryset.filter(owner_id=self.request.user.uid)
        return queryset


class IsOwnerOrAdminForWrites(permissions.BasePermission):
    message = "You can only modify your own listings."

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return getattr(request.user, "is_admin", False) or obj.owner_id == request.user.uid


class ListingViewSet(viewsets.ModelViewSet):
    """UC-STU-01/02/03, UC-STU-14 and UC-ADM-06.

    Visibility: other students see ACTIVE listings only; owners also see their
    closed/hidden listings ("My listings"); administrators see everything.
    """

    serializer_class = ListingSerializer
    filterset_class = ListingFilter
    search_fields = ["title", "description", "category__name"]
    ordering_fields = ["created_at", "price", "title"]

    def get_permissions(self):
        perms = [permissions.IsAuthenticated(), IsOwnerOrAdminForWrites()]
        if self.action == "create":
            perms.append(IsStudent())
        if self.action in ("hide", "restore"):
            perms.append(IsAdmin())
        return perms

    def get_queryset(self):
        qs = Listing.objects.select_related("category")
        user = self.request.user
        if getattr(user, "is_admin", False):
            return qs
        return qs.filter(Q(status=Listing.Status.ACTIVE) | Q(owner_id=user.uid))

    def get_object(self):
        try:
            return super().get_object()
        except Http404:
            raise exceptions.NotFound("This listing is no longer available.")

    def perform_create(self, serializer):
        user = self.request.user
        serializer.save(owner_id=user.uid, owner_name=user.full_name, status=Listing.Status.ACTIVE)

    def perform_update(self, serializer):
        if serializer.instance.status == Listing.Status.HIDDEN and not self.request.user.is_admin:
            raise BusinessRuleError("This listing was hidden by the administration and cannot be edited.")
        serializer.save()

    def _set_status(self, listing, new_status, reason=None):
        listing.status = new_status
        if reason is not None:
            listing.moderation_reason = reason
        listing.save(update_fields=["status", "moderation_reason", "updated_at"])
        return Response(self.get_serializer(listing).data)

    @extend_schema(request=None)
    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        """Owner marks the listing as sold / exchanged / no longer offered."""
        listing = self.get_object()
        if listing.status != Listing.Status.ACTIVE:
            raise BusinessRuleError("Only an active listing can be closed.")
        return self._set_status(listing, Listing.Status.CLOSED)

    @extend_schema(request=None)
    @action(detail=True, methods=["post"])
    def reopen(self, request, pk=None):
        listing = self.get_object()
        if listing.status != Listing.Status.CLOSED:
            raise BusinessRuleError("Only a closed listing can be reopened; hidden listings cannot be republished.")
        return self._set_status(listing, Listing.Status.ACTIVE)

    @extend_schema(request=ModerationSerializer)
    @action(detail=True, methods=["post"])
    def hide(self, request, pk=None):
        serializer = ModerationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return self._set_status(self.get_object(), Listing.Status.HIDDEN, serializer.validated_data.get("reason", ""))

    @extend_schema(request=None)
    @action(detail=True, methods=["post"])
    def restore(self, request, pk=None):
        listing = self.get_object()
        if listing.status != Listing.Status.HIDDEN:
            raise BusinessRuleError("Only a hidden listing can be restored.")
        return self._set_status(listing, Listing.Status.ACTIVE, "")


# ----------------------------------------------------------------- internal
class InternalUserDataView(APIView):
    """DELETE /internal/v1/users/<id>/data/ — called by Identity when an account is deleted."""

    authentication_classes = [ServiceTokenAuthentication]
    permission_classes = [IsInternalService]

    def delete(self, request, user_id):
        deleted, _ = Listing.objects.filter(owner_id=user_id).delete()
        return Response({"service": "marketplace", "deleted_listings": deleted})


class InternalStatsView(APIView):
    authentication_classes = [ServiceTokenAuthentication]
    permission_classes = [IsInternalService]

    def get(self, request):
        by_type = dict(Listing.objects.values_list("listing_type").annotate(n=Count("id")))
        by_status = dict(Listing.objects.values_list("status").annotate(n=Count("id")))
        return Response({"service": "marketplace", "listings": {"total": sum(by_status.values()),
                                                                 "by_type": by_type, "by_status": by_status}})
