"""Client side of the IQAMA Service Registry.

Responsibilities (same workflow as Consul in the course: Register -> Query):
* register this instance at start-up (name, address, port, health URL);
* send periodic heartbeats and re-register if the registry forgot us
  (e.g. after a registry restart);
* deregister on clean shutdown;
* discover healthy instances of another service, with a short cache and a
  stale-cache fallback when the registry itself is unreachable;
* call another service with client-side round-robin load balancing and
  failover to the next instance.
"""
import atexit
import itertools
import logging
import os
import socket
import threading
import time
import uuid

import requests
from django.conf import settings

from .service_auth import mint_service_token
from .exceptions import ServiceUnavailable

logger = logging.getLogger("iqama.registry")

DISCOVERY_CACHE_SECONDS = 5
_cache = {}
_cache_lock = threading.Lock()
_counters = {}
_state = {"instance_id": None, "thread": None, "stop": threading.Event()}


def registry_url():
    return getattr(settings, "REGISTRY_URL", None) or os.environ.get("REGISTRY_URL", "http://127.0.0.1:8500")


def _headers():
    return {"Authorization": f"Service {mint_service_token()}"}


# ------------------------------------------------------------------ discovery
def discover(service_name, use_cache=True):
    """Return the list of healthy instances [{base_url, instance_id, ...}]."""
    now = time.monotonic()
    with _cache_lock:
        cached = _cache.get(service_name)
    if use_cache and cached and now - cached[0] < DISCOVERY_CACHE_SECONDS:
        return cached[1]
    try:
        response = requests.get(
            f"{registry_url()}/api/v1/registry/services/{service_name}/", headers=_headers(), timeout=2
        )
        response.raise_for_status()
        instances = response.json().get("instances", [])
    except (requests.RequestException, ValueError) as exc:
        if cached:
            logger.warning("Registry unreachable (%s); using stale cache for %s", exc, service_name)
            return cached[1]
        raise ServiceUnavailable(f"Service registry unreachable while locating '{service_name}'.") from exc
    with _cache_lock:
        _cache[service_name] = (now, instances)
    return instances


def invalidate(service_name):
    with _cache_lock:
        _cache.pop(service_name, None)


def ordered_instances(service_name):
    """Instances in round-robin order (client-side load balancing)."""
    instances = discover(service_name)
    if not instances:
        raise ServiceUnavailable(f"No healthy instance of '{service_name}' is registered.")
    counter = _counters.setdefault(service_name, itertools.count())
    start = next(counter) % len(instances)
    return instances[start:] + instances[:start]


def call_service(service_name, method, path, timeout=5, **kwargs):
    """Call another service's internal API using a discovered address."""
    headers = {**kwargs.pop("headers", {}), **_headers()}
    last_error = None
    for instance in ordered_instances(service_name):
        url = instance["base_url"].rstrip("/") + path
        try:
            return requests.request(method, url, headers=headers, timeout=timeout, **kwargs)
        except requests.RequestException as exc:
            last_error = exc
            logger.warning("Call to %s failed (%s); trying next instance", url, exc)
    invalidate(service_name)
    raise ServiceUnavailable(f"Service '{service_name}' did not respond.") from last_error


# --------------------------------------------------------------- registration
def _instance_payload():
    host = os.environ.get("SERVICE_HOST", "127.0.0.1")
    port = int(os.environ.get("SERVICE_PORT", "8000"))
    base_url = os.environ.get("SERVICE_BASE_URL", f"http://{host}:{port}")
    return {
        "service_name": settings.SERVICE_NAME,
        "instance_id": _state["instance_id"],
        "host": host,
        "port": port,
        "base_url": base_url,
        "health_url": f"{base_url}/health/",
        "metadata": {"version": getattr(settings, "SERVICE_VERSION", "1.0.0"), "hostname": socket.gethostname()},
    }


def register():
    response = requests.post(
        f"{registry_url()}/api/v1/registry/instances/", json=_instance_payload(), headers=_headers(), timeout=3
    )
    response.raise_for_status()
    logger.info("Registered %s as %s", settings.SERVICE_NAME, _state["instance_id"])


def heartbeat():
    response = requests.put(
        f"{registry_url()}/api/v1/registry/instances/{_state['instance_id']}/heartbeat/",
        headers=_headers(),
        timeout=3,
    )
    if response.status_code == 404:
        register()
    else:
        response.raise_for_status()


def deregister():
    if not _state["instance_id"]:
        return
    _state["stop"].set()
    try:
        requests.delete(
            f"{registry_url()}/api/v1/registry/instances/{_state['instance_id']}/", headers=_headers(), timeout=2
        )
        logger.info("Deregistered %s", _state["instance_id"])
    except requests.RequestException:
        pass


def _loop(interval):
    registered = False
    while not _state["stop"].is_set():
        try:
            if registered:
                heartbeat()
            else:
                register()
                registered = True
        except requests.RequestException as exc:
            registered = False
            logger.warning("Registry not reachable (%s); will retry", exc)
        _state["stop"].wait(interval)


def start_registration():
    if _state["thread"]:
        return
    _state["instance_id"] = os.environ.get(
        "SERVICE_INSTANCE_ID", f"{settings.SERVICE_NAME}-{socket.gethostname()}-{uuid.uuid4().hex[:6]}"
    )
    interval = int(os.environ.get("HEARTBEAT_INTERVAL", "10"))
    thread = threading.Thread(target=_loop, args=(interval,), name="registry-heartbeat", daemon=True)
    _state["thread"] = thread
    thread.start()
    atexit.register(deregister)
    # Deregister on SIGTERM too (docker stop / platform.py shutdown), not only on normal exit.
    try:
        import signal
        import sys

        previous = signal.getsignal(signal.SIGTERM)

        def _on_term(signum, frame):
            deregister()
            if callable(previous):
                previous(signum, frame)
            sys.exit(0)

        signal.signal(signal.SIGTERM, _on_term)
    except ValueError:  # not in the main thread (e.g. some WSGI servers)
        pass
