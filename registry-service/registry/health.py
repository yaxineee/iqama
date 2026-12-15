"""Active health checking + TTL + automatic deregistration."""
import logging
import threading
from datetime import timedelta

import requests
from django.conf import settings
from django.db import close_old_connections
from django.utils import timezone

from .models import ServiceInstance

logger = logging.getLogger("iqama.registry.health")


def _set_status(instance, status, now):
    if instance.status != status:
        logger.warning("%s/%s is now %s", instance.service_name, instance.instance_id, status)
        instance.status = status
        instance.last_status_change = now


def check_instance(instance, now=None, http_get=requests.get):
    now = now or timezone.now()
    try:
        response = http_get(instance.health_url, timeout=settings.HEALTH_CHECK_TIMEOUT)
        healthy = response.status_code == 200
    except requests.RequestException:
        healthy = False

    instance.last_check = now
    if healthy:
        instance.consecutive_failures = 0
        _set_status(instance, ServiceInstance.Status.UP, now)
    else:
        instance.consecutive_failures += 1
        if instance.consecutive_failures >= settings.FAILURES_BEFORE_DOWN:
            _set_status(instance, ServiceInstance.Status.DOWN, now)
    # An instance that stopped sending heartbeats is considered gone even if its port answers.
    if now - instance.last_heartbeat > timedelta(seconds=settings.HEARTBEAT_TTL):
        _set_status(instance, ServiceInstance.Status.DOWN, now)
    instance.save()
    return instance.status


def run_health_checks(http_get=requests.get):
    """One sweep over every instance. Returns {instance_id: status}."""
    now = timezone.now()
    results = {}
    for instance in ServiceInstance.objects.all():
        results[instance.instance_id] = check_instance(instance, now, http_get)
    stale = ServiceInstance.objects.filter(
        status=ServiceInstance.Status.DOWN, last_heartbeat__lt=now - timedelta(seconds=settings.DEREGISTER_AFTER)
    )
    for instance in stale:
        logger.warning("Deregistering %s (no heartbeat for %ss)", instance.instance_id, settings.DEREGISTER_AFTER)
        results[instance.instance_id] = "DEREGISTERED"
    stale.delete()
    return results


def _loop(stop):
    while not stop.wait(settings.HEALTH_CHECK_INTERVAL):
        try:
            run_health_checks()
        except Exception:  # noqa: BLE001 - the checker must never die
            logger.exception("Health check sweep failed")
        finally:
            close_old_connections()


def start_health_checker():
    stop = threading.Event()
    threading.Thread(target=_loop, args=(stop,), name="registry-health-checker", daemon=True).start()
    return stop
