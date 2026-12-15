#!/usr/bin/env python3
"""End-to-end tests against a RUNNING platform (python scripts/iqamactl.py up --replicas marketplace=2).

Everything goes through the API Gateway, exactly like the browser. It checks
gateway routing, JWT propagation, cross-service calls, database independence,
load balancing, failure detection by the registry and recovery.

    python scripts/integration_test.py            # uses http://127.0.0.1:8000
"""
import os
import signal
import subprocess
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
GATEWAY = os.environ.get("GATEWAY_URL", "http://127.0.0.1:8000")
API = f"{GATEWAY}/api/v1"
ENV = {}
for line in (ROOT / ".env").read_text().splitlines():
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        ENV[k.strip()] = v.strip()
PASSWORD = ENV.get("DEMO_PASSWORD")

results = []


def check(name, condition, detail=""):
    results.append((name, bool(condition)))
    print(f"  [{'PASS' if condition else 'FAIL'}] {name}" + (f" — {detail}" if detail and not condition else ""))
    return condition


def login(email, password=PASSWORD):
    res = requests.post(f"{API}/auth/login/", json={"email": email, "password": password})
    res.raise_for_status()
    return {"Authorization": f"Bearer {res.json()['access']}"}, res.json()


def main():
    print(f"IQAMA integration tests against {GATEWAY}\n")

    print("1. Gateway, registry and discovery")
    status = requests.get(f"{API}/system/status/").json()
    check("all six business services + identity are UP", all(v == "UP" for v in status["services"].values()), status)
    admin, _ = login("admin@iqama.test")
    catalogue = requests.get(f"{API}/system/services/", headers=admin).json()["services"]
    names = {s["name"] for s in catalogue}
    check("registry catalogue lists every service",
          {"identity", "marketplace", "jobs", "lost-found", "mental-health", "residence", "events"} <= names, names)
    check("services are not exposed to students", requests.get(f"{API}/system/services/",
                                                                headers=login("student@iqama.test")[0]).status_code == 403)
    check("unknown route -> 404 envelope", requests.get(f"{API}/unknown/").json()["error"]["code"] == "not_found")
    check("forged token rejected by gateway", requests.get(f"{API}/events/", headers={"Authorization": "Bearer x.y.z"}).status_code == 401)

    print("\n2. Authentication propagation")
    email = f"it-{uuid.uuid4().hex[:6]}@iqama.test"
    reg = requests.post(f"{API}/auth/register/", json={
        "email": email, "first_name": "Integration", "last_name": "Student", "student_number": uuid.uuid4().hex[:8],
        "residence": "Résidence A", "room": "A-1", "password": "Blue-Harbor-73!", "password_confirm": "Blue-Harbor-73!"})
    check("student registration via gateway", reg.status_code == 201, reg.text)
    student, login_data = login(email, "Blue-Harbor-73!")
    student_id = login_data["user"]["id"]
    check("unauthenticated access refused by services", requests.get(f"{API}/marketplace/listings/").status_code == 401)
    check("same JWT accepted by all services",
          all(requests.get(f"{API}/{p}", headers=student).status_code == 200 for p in
              ["marketplace/listings/", "jobs/offers/", "lost-found/reports/", "wellbeing/resources/",
               "residence/requests/", "events/"]))

    print("\n3. Business workflows through the gateway")
    cat = requests.get(f"{API}/marketplace/categories/?kind=ITEM", headers=student).json()[0]["id"]
    listing = requests.post(f"{API}/marketplace/listings/", headers=student, json={
        "listing_type": "ITEM", "transaction_type": "SALE", "condition": "GOOD", "title": "IT desk lamp",
        "description": "integration", "category": cat, "price": "500", "contact_info": "0550"})
    check("marketplace: publish listing", listing.status_code == 201, listing.text)
    other, _ = login("student2@iqama.test")
    check("marketplace: other student cannot edit (403)",
          requests.patch(f"{API}/marketplace/listings/{listing.json()['id']}/", headers=other, json={"title": "x"}).status_code == 403)

    start = datetime.now(timezone.utc) + timedelta(days=2)
    event = requests.post(f"{API}/events/", headers=admin, json={
        "title": "IT football", "description": "d", "place": "Stadium", "category": "SPORT",
        "start_at": start.isoformat(), "end_at": (start + timedelta(hours=2)).isoformat(), "capacity": 10}).json()
    requests.post(f"{API}/events/{event['id']}/publish/", headers=admin)
    first = requests.post(f"{API}/events/{event['id']}/register/", headers=student)
    dup = requests.post(f"{API}/events/{event['id']}/register/", headers=student)
    check("events: register then duplicate refused", first.status_code == 201 and dup.status_code == 409, dup.text)

    req = requests.post(f"{API}/residence/requests/", headers=student, json={
        "request_type": "MAINTENANCE", "category": "PLUMBING", "area": "ROOM", "room": "A-1", "title": "Leak",
        "description": "Tap"}).json()
    moved = requests.post(f"{API}/residence/requests/{req['id']}/status/", headers=admin,
                          json={"status": "IN_PROGRESS", "comment": "Scheduled"}).json()
    check("residence: admin moves request, history recorded", moved["status"] == "IN_PROGRESS" and len(moved["history"]) == 2)

    print("\n4. Synchronous inter-service communication via discovery")
    sup = requests.post(f"{API}/wellbeing/supporters/", headers=admin, json={"email": email, "bio": "IT", "topics": "STRESS"})
    check("mental-health resolved account through identity API", sup.status_code == 201 and sup.json()["user_id"] == student_id, sup.text)
    stats = requests.get(f"{API}/system/stats/", headers=admin).json()["services"]
    check("gateway aggregates stats from every service", all(v["available"] for v in stats.values()), stats)

    print("\n5. Load balancing across replicas")
    served = {requests.get(f"{API}/marketplace/listings/", headers=student).headers.get("X-Served-By") for _ in range(6)}
    check("marketplace requests spread over 2 instances", len(served) >= 2, served)

    print("\n6. Data ownership: account deletion purges every service through its API")
    deleted = requests.delete(f"{API}/users/{student_id}/", headers=admin)
    check("identity orchestrated purge in 6 services", deleted.status_code == 200 and len(deleted.json()["results"]) == 6, deleted.text)
    check("listing removed from marketplace DB", requests.get(f"{API}/marketplace/listings/{listing.json()['id']}/", headers=admin).status_code == 404)
    regs = requests.get(f"{API}/events/{event['id']}/registrations/", headers=admin).json()
    check("registration removed from events DB", all(r["student_id"] != student_id for r in regs))

    print("\n7. Failure detection and recovery (events service)")
    port = 8007
    pid = subprocess.run(["lsof", "-t", f"-iTCP:{port}", "-sTCP:LISTEN"], capture_output=True, text=True).stdout.split()
    if not check("found events process", pid):
        return summary()
    os.kill(int(pid[0]), signal.SIGKILL)  # crash: no clean deregistration
    res = requests.get(f"{API}/events/", headers=admin)
    check("gateway answers 503 envelope while events is down", res.status_code == 503 and res.json()["error"]["code"] == "service_unavailable", res.text)
    check("other services keep working (fault isolation)", requests.get(f"{API}/jobs/offers/", headers=admin).status_code == 200)
    deadline = time.time() + 40
    while time.time() < deadline and requests.get(f"{API}/system/status/").json()["services"]["events"] != "DOWN":
        time.sleep(2)
    check("registry health checks mark events DOWN", requests.get(f"{API}/system/status/").json()["services"]["events"] == "DOWN")
    stats = requests.get(f"{API}/system/stats/", headers=admin).json()["services"]
    check("stats still displayed with events marked unavailable", not stats["events"]["available"] and stats["jobs"]["available"])

    env = {**os.environ, **ENV, "SERVICE_HOST": "127.0.0.1", "SERVICE_PORT": str(port), "SERVICE_INSTANCE_ID": f"events-{port}",
           "PYTHONUNBUFFERED": "1"}
    log = open(ROOT / "logs" / f"events-{port}.log", "a")
    subprocess.Popen([str(ROOT / ".venv/bin/python"), "manage.py", "runserver", "--noreload", f"127.0.0.1:{port}"],
                     cwd=ROOT / "services/events-service", env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    deadline = time.time() + 30
    while time.time() < deadline:
        if requests.get(f"{API}/events/", headers=admin).status_code == 200:
            break
        time.sleep(1)
    check("events re-registers and traffic recovers", requests.get(f"{API}/events/", headers=admin).status_code == 200)
    check("event data survived the crash (SQLite persistence)",
          requests.get(f"{API}/events/{event['id']}/", headers=admin).status_code == 200)
    return summary()


def summary():
    passed = sum(1 for _, ok in results if ok)
    print(f"\n{passed}/{len(results)} checks passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
