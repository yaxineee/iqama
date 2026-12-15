from django.conf import settings
from django.db import connection
from django.http import JsonResponse


def health(request):
    """Liveness + readiness probe used by the registry health checker and Docker."""
    db_ok = True
    if settings.DATABASES:
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        except Exception:  # noqa: BLE001 - any DB failure means "not ready"
            db_ok = False
    status_code = 200 if db_ok else 503
    return JsonResponse(
        {"status": "ok" if db_ok else "degraded", "service": settings.SERVICE_NAME, "database": db_ok},
        status=status_code,
    )
