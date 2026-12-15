# Build from the repository root so the shared chassis library is available:
#   docker build -f services/mental-health-service/Dockerfile -t iqama/mental-health-service .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SQLITE_PATH=/data/db.sqlite3 \
    SERVICE_PORT=8000

WORKDIR /app
COPY libs/iqama-common /libs/iqama-common
COPY services/mental-health-service/requirements.txt /tmp/requirements.txt
RUN sed 's#-e ../../libs/iqama-common#/libs/iqama-common#' /tmp/requirements.txt > /tmp/req.txt \
    && pip install --no-cache-dir -r /tmp/req.txt
COPY services/mental-health-service/ /app/
RUN mkdir -p /data && useradd --create-home --uid 1000 iqama && chown -R iqama /app /data
USER iqama

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health/', timeout=2).status == 200 else 1)"
# One worker per container: scale with more containers (each registers itself in the registry).
CMD ["sh", "-c", "python manage.py migrate --noinput && exec gunicorn mentalhealth_project.wsgi:application --bind 0.0.0.0:8000 --workers 1 --threads 4 --access-logfile -"]
