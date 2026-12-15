from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ServiceInstance


class InstanceSerializer(serializers.ModelSerializer):
    class Meta:
        model = ServiceInstance
        fields = [
            "service_name", "instance_id", "host", "port", "base_url", "health_url", "metadata",
            "status", "consecutive_failures", "registered_at", "last_heartbeat", "last_check",
        ]
        read_only_fields = ["status", "consecutive_failures", "registered_at", "last_heartbeat", "last_check"]
        extra_kwargs = {"instance_id": {"validators": []}}

    def validate_service_name(self, value):
        if not value.replace("-", "").isalnum():
            raise serializers.ValidationError("Use letters, digits and dashes only.")
        return value.lower()


class InstanceRegisterView(APIView):
    """POST /api/v1/registry/instances/ — register (or re-register) an instance."""

    def post(self, request):
        serializer = InstanceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        now = timezone.now()
        instance, created = ServiceInstance.objects.update_or_create(
            instance_id=serializer.validated_data["instance_id"],
            defaults={
                **serializer.validated_data,
                "status": ServiceInstance.Status.UP,
                "consecutive_failures": 0,
                "last_heartbeat": now,
                "last_status_change": now,
            },
        )
        return Response(InstanceSerializer(instance).data, status=status.HTTP_201_CREATED if created else 200)


class InstanceDetailView(APIView):
    def get(self, request, instance_id):
        return Response(InstanceSerializer(get_object_or_404(ServiceInstance, instance_id=instance_id)).data)

    def delete(self, request, instance_id):
        """Deregistration on clean shutdown."""
        get_object_or_404(ServiceInstance, instance_id=instance_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class HeartbeatView(APIView):
    def put(self, request, instance_id):
        instance = get_object_or_404(ServiceInstance, instance_id=instance_id)
        instance.last_heartbeat = timezone.now()
        instance.save(update_fields=["last_heartbeat"])
        return Response({"instance_id": instance_id, "status": instance.status})


class ServiceListView(APIView):
    """GET /api/v1/registry/services/ — catalogue of all services and instances."""

    def get(self, request):
        catalogue = {}
        for instance in ServiceInstance.objects.all():
            entry = catalogue.setdefault(instance.service_name, {"name": instance.service_name, "instances": []})
            entry["instances"].append(InstanceSerializer(instance).data)
        services = []
        for entry in catalogue.values():
            healthy = sum(1 for i in entry["instances"] if i["status"] == "UP")
            entry["healthy_instances"] = healthy
            entry["status"] = "UP" if healthy else "DOWN"
            services.append(entry)
        return Response({"services": sorted(services, key=lambda s: s["name"])})


class ServiceDiscoveryView(APIView):
    """GET /api/v1/registry/services/<name>/ — healthy instances only (discovery query)."""

    def get(self, request, service_name):
        instances = ServiceInstance.objects.filter(service_name=service_name, status=ServiceInstance.Status.UP)
        return Response({
            "service": service_name,
            "instances": [
                {"instance_id": i.instance_id, "base_url": i.base_url, "host": i.host, "port": i.port}
                for i in instances
            ],
        })
