"""Gateway-owned endpoints: platform status and admin aggregation (UC-ADM-08)."""
import os
from concurrent.futures import ThreadPoolExecutor

import requests
from django.conf import settings
from django.http import FileResponse, Http404
from django.utils._os import safe_join
from rest_framework.response import Response
from rest_framework.views import APIView

from iqama_common import registry
from iqama_common.exceptions import ServiceUnavailable
from iqama_common.permissions import IsAdmin

BUSINESS_SERVICES = sorted(set(settings.GATEWAY_ROUTES.values()))


def _availability(service):
    try:
        return service, len(registry.discover(service, use_cache=False))
    except ServiceUnavailable:
        return service, None


class PlatformStatusView(APIView):
    """GET /api/v1/system/status/ — which services are up (no internal addresses). Public."""

    authentication_classes = []
    permission_classes = []

    def get(self, request):
        with ThreadPoolExecutor(max_workers=len(BUSINESS_SERVICES)) as pool:
            results = dict(pool.map(_availability, BUSINESS_SERVICES))
        registry_up = any(v is not None for v in results.values())
        return Response({
            "registry": "UP" if registry_up else "DOWN",
            "services": {name: ("UP" if count else "DOWN") for name, count in results.items()},
        })


class ServiceCatalogueView(APIView):
    """GET /api/v1/system/services/ — full registry catalogue, administrators only."""

    permission_classes = [IsAdmin]

    def get(self, request):
        try:
            response = requests.get(f"{registry.registry_url()}/api/v1/registry/services/",
                                    headers=registry._headers(), timeout=3)
            response.raise_for_status()
        except requests.RequestException:
            raise ServiceUnavailable("The service registry is unreachable.")
        return Response(response.json())


def _stats(service):
    try:
        response = registry.call_service(service, "GET", "/internal/v1/stats/", timeout=3)
        if response.status_code == 200:
            return service, {"available": True, "data": response.json()}
        return service, {"available": False, "error": f"HTTP {response.status_code}"}
    except ServiceUnavailable as exc:
        return service, {"available": False, "error": str(exc.detail)}


class StatisticsView(APIView):
    """GET /api/v1/system/stats/ — API composition across all services.

    2a: an unavailable service is reported as such; the others are still displayed.
    """

    permission_classes = [IsAdmin]

    def get(self, request):
        with ThreadPoolExecutor(max_workers=len(BUSINESS_SERVICES)) as pool:
            return Response({"services": dict(pool.map(_stats, BUSINESS_SERVICES))})


def frontend(request, path=""):
    """Serves the static web frontend so the browser talks to a single origin (no CORS)."""
    root = settings.FRONTEND_DIR
    target = path or "index.html"
    try:
        full = safe_join(root, target)
    except Exception:  # noqa: BLE001 - path traversal attempt
        raise Http404
    if os.path.isdir(full):
        full = os.path.join(full, "index.html")
    if not os.path.isfile(full):
        raise Http404
    response = FileResponse(open(full, "rb"))
    if target.endswith(".html"):
        response["Cache-Control"] = "no-cache"
    return response
