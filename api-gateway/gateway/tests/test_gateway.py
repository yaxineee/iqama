from unittest import mock

import requests
from django.test import SimpleTestCase, override_settings

from gateway import proxy
from iqama_common.exceptions import ServiceUnavailable
from iqama_common.testing import make_token

INSTANCES = [{"instance_id": "m-1", "base_url": "http://a:1"}, {"instance_id": "m-2", "base_url": "http://b:2"}]


class Upstream:
    def __init__(self, status=200, content=b'{"ok": true}'):
        self.status_code = status
        self.content = content
        self.headers = {"Content-Type": "application/json"}


@override_settings(LOGIN_RATE_LIMIT=3)
class ProxyTests(SimpleTestCase):
    def setUp(self):
        proxy._login_attempts.clear()

    @mock.patch("gateway.proxy.requests.request", return_value=Upstream())
    @mock.patch("gateway.proxy.registry.ordered_instances", return_value=INSTANCES)
    def test_routes_by_prefix_and_keeps_path(self, discover, request):
        res = self.client.get("/api/v1/wellbeing/resources/?page=2", HTTP_AUTHORIZATION=f"Bearer {make_token(1)}")
        self.assertEqual(res.status_code, 200)
        discover.assert_called_with("mental-health")
        method, url = request.call_args.args
        self.assertEqual((method, url), ("GET", "http://a:1/api/v1/wellbeing/resources/?page=2"))
        self.assertTrue(request.call_args.kwargs["headers"]["Authorization"].startswith("Bearer "))
        self.assertEqual(res["X-Served-By"], "m-1")
        self.assertIn("X-Request-ID", res)

    def test_unknown_prefix(self):
        res = self.client.get("/api/v1/nope/x/")
        self.assertEqual(res.status_code, 404)
        self.assertEqual(res.json()["error"]["code"], "not_found")

    def test_invalid_and_expired_tokens_rejected_before_routing(self):
        res = self.client.get("/api/v1/events/", HTTP_AUTHORIZATION="Bearer forged.token.value")
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.json()["error"]["code"], "token_not_valid")
        res = self.client.get("/api/v1/events/", HTTP_AUTHORIZATION="Basic abc")
        self.assertEqual(res.status_code, 401)

    @mock.patch("gateway.proxy.registry.invalidate")
    @mock.patch("gateway.proxy.registry.ordered_instances", return_value=INSTANCES)
    def test_failover_to_next_instance(self, discover, invalidate):
        with mock.patch("gateway.proxy.requests.request",
                        side_effect=[requests.ConnectionError("refused"), Upstream(201)]) as request:
            res = self.client.post("/api/v1/marketplace/listings/", data="{}", content_type="application/json",
                                   HTTP_AUTHORIZATION=f"Bearer {make_token(1)}")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res["X-Served-By"], "m-2")
        self.assertEqual(request.call_count, 2)
        invalidate.assert_called_with("marketplace")

    @mock.patch("gateway.proxy.requests.request", side_effect=requests.ConnectionError("refused"))
    @mock.patch("gateway.proxy.registry.ordered_instances", return_value=INSTANCES)
    def test_all_instances_down(self, discover, request):
        res = self.client.get("/api/v1/marketplace/listings/")
        self.assertEqual(res.status_code, 503)
        self.assertEqual(res.json()["error"]["code"], "service_unavailable")

    @mock.patch("gateway.proxy.registry.ordered_instances", side_effect=ServiceUnavailable("none"))
    def test_no_registered_instance(self, discover):
        res = self.client.get("/api/v1/events/")
        self.assertEqual(res.status_code, 503)
        self.assertIn("events", res.json()["error"]["message"])

    @mock.patch("gateway.proxy.requests.request", side_effect=requests.Timeout("slow"))
    @mock.patch("gateway.proxy.registry.ordered_instances", return_value=INSTANCES[:1])
    def test_timeout(self, discover, request):
        self.assertEqual(self.client.post("/api/v1/events/1/register/").status_code, 504)

    @mock.patch("gateway.proxy.requests.request", return_value=Upstream(401))
    @mock.patch("gateway.proxy.registry.ordered_instances", return_value=INSTANCES)
    def test_login_rate_limit(self, discover, request):
        codes = [self.client.post("/api/v1/auth/login/", data="{}", content_type="application/json").status_code
                 for _ in range(4)]
        self.assertEqual(codes, [401, 401, 401, 429])


class SystemTests(SimpleTestCase):
    @mock.patch("gateway.views.registry.discover")
    def test_status_is_public(self, discover):
        discover.side_effect = lambda name, use_cache=True: [] if name == "events" else [{"base_url": "x"}]
        data = self.client.get("/api/v1/system/status/").json()
        self.assertEqual(data["services"]["events"], "DOWN")
        self.assertEqual(data["services"]["marketplace"], "UP")

    def test_stats_admin_only(self):
        self.assertEqual(self.client.get("/api/v1/system/stats/").status_code, 401)
        res = self.client.get("/api/v1/system/stats/", HTTP_AUTHORIZATION=f"Bearer {make_token(1)}")
        self.assertEqual(res.status_code, 403)

    @mock.patch("gateway.views.registry.call_service")
    def test_stats_partial_failure(self, call):
        def side_effect(service, *args, **kwargs):
            if service == "jobs":
                raise ServiceUnavailable("down")
            response = mock.Mock(status_code=200)
            response.json.return_value = {"service": service}
            return response
        call.side_effect = side_effect
        res = self.client.get("/api/v1/system/stats/", HTTP_AUTHORIZATION=f"Bearer {make_token(9, 'ADMIN')}")
        services = res.json()["services"]
        self.assertFalse(services["jobs"]["available"])
        self.assertTrue(services["events"]["available"])

    @override_settings(FRONTEND_DIR="/nonexistent")
    def test_frontend_traversal_blocked(self):
        self.assertEqual(self.client.get("/../../etc/passwd").status_code, 404)
