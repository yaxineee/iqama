from datetime import timedelta
from unittest import mock

import requests
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from iqama_common.testing import RoleClientMixin
from registry.health import run_health_checks
from registry.models import ServiceInstance

BASE = "/api/v1/registry"


def payload(instance_id="marketplace-1", name="marketplace", port=8002):
    return {
        "service_name": name,
        "instance_id": instance_id,
        "host": "127.0.0.1",
        "port": port,
        "base_url": f"http://127.0.0.1:{port}",
        "health_url": f"http://127.0.0.1:{port}/health/",
        "metadata": {"version": "1.0.0"},
    }


class Ok:
    status_code = 200


class RegistryApiTests(RoleClientMixin, APITestCase):
    def setUp(self):
        self.as_service()

    def test_requires_service_credentials(self):
        self.anonymous()
        self.assertEqual(self.client.get(f"{BASE}/services/").status_code, 401)
        self.as_student()
        self.assertIn(self.client.get(f"{BASE}/services/").status_code, (401, 403))

    def test_register_and_discover(self):
        self.assertEqual(self.client.post(f"{BASE}/instances/", payload()).status_code, 201)
        res = self.client.get(f"{BASE}/services/marketplace/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["instances"][0]["base_url"], "http://127.0.0.1:8002")

    def test_reregister_is_idempotent(self):
        self.client.post(f"{BASE}/instances/", payload())
        self.assertEqual(self.client.post(f"{BASE}/instances/", payload()).status_code, 200)
        self.assertEqual(ServiceInstance.objects.count(), 1)

    def test_heartbeat_unknown_instance_returns_404(self):
        self.assertEqual(self.client.put(f"{BASE}/instances/ghost/heartbeat/").status_code, 404)

    def test_deregister(self):
        self.client.post(f"{BASE}/instances/", payload())
        self.assertEqual(self.client.delete(f"{BASE}/instances/marketplace-1/").status_code, 204)
        self.assertEqual(self.client.get(f"{BASE}/services/marketplace/").data["instances"], [])

    def test_catalogue_groups_instances(self):
        self.client.post(f"{BASE}/instances/", payload("m-1"))
        self.client.post(f"{BASE}/instances/", payload("m-2", port=9002))
        self.client.post(f"{BASE}/instances/", payload("e-1", "events", 8007))
        services = {s["name"]: s for s in self.client.get(f"{BASE}/services/").data["services"]}
        self.assertEqual(services["marketplace"]["healthy_instances"], 2)
        self.assertEqual(services["events"]["status"], "UP")

    def test_invalid_payload_uses_error_envelope(self):
        res = self.client.post(f"{BASE}/instances/", {"service_name": "bad name!"})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data["error"]["code"], "validation_error")


@override_settings(FAILURES_BEFORE_DOWN=2, HEARTBEAT_TTL=45, DEREGISTER_AFTER=300)
class HealthCheckTests(RoleClientMixin, APITestCase):
    def setUp(self):
        self.as_service()
        self.client.post(f"{BASE}/instances/", payload())

    def failing_get(self, *args, **kwargs):
        raise requests.ConnectionError("refused")

    def test_detects_unavailable_then_recovers(self):
        run_health_checks(http_get=self.failing_get)
        self.assertEqual(ServiceInstance.objects.get().status, "UP")  # one failure is tolerated
        run_health_checks(http_get=self.failing_get)
        self.assertEqual(ServiceInstance.objects.get().status, "DOWN")
        self.assertEqual(self.client.get(f"{BASE}/services/marketplace/").data["instances"], [])

        run_health_checks(http_get=mock.Mock(return_value=Ok()))
        self.assertEqual(ServiceInstance.objects.get().status, "UP")

    def test_missing_heartbeat_marks_down(self):
        ServiceInstance.objects.update(last_heartbeat=timezone.now() - timedelta(seconds=60))
        run_health_checks(http_get=mock.Mock(return_value=Ok()))
        self.assertEqual(ServiceInstance.objects.get().status, "DOWN")

    def test_long_dead_instance_is_deregistered(self):
        ServiceInstance.objects.update(last_heartbeat=timezone.now() - timedelta(seconds=600))
        run_health_checks(http_get=self.failing_get)
        run_health_checks(http_get=self.failing_get)
        self.assertFalse(ServiceInstance.objects.exists())
