#!/usr/bin/env python3
"""Start / migrate / test the whole IQAMA platform locally without Docker.

    python scripts/iqamactl.py migrate            # migrate every service's own SQLite DB
    python scripts/iqamactl.py seed               # demo accounts (needs DEMO_PASSWORD in .env)
    python scripts/iqamactl.py up                 # start registry, 7 services, gateway (Ctrl-C stops)
    python scripts/iqamactl.py up --replicas marketplace=2
    python scripts/iqamactl.py test               # run every service's unit/API test-suite

Each service is a separate OS process with its own port, settings and database;
they find each other only through the Service Registry.
"""
import argparse
import os
import secrets
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_VENV_PY = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
PYTHON = os.environ.get("IQAMA_PYTHON") or str(_VENV_PY)

# name, directory, port  (ports can be overridden with <NAME>_PORT)
REGISTRY = ("registry", "registry-service", 8500)
SERVICES = [
    ("identity", "services/identity-service", 8001),
    ("marketplace", "services/marketplace-service", 8002),
    ("jobs", "services/jobs-service", 8003),
    ("lost-found", "services/lost-found-service", 8004),
    ("mental-health", "services/mental-health-service", 8005),
    ("residence", "services/residence-service", 8006),
    ("events", "services/events-service", 8007),
]
GATEWAY = ("gateway", "api-gateway", 8000)
ALL = [REGISTRY, *SERVICES, GATEWAY]


def ensure_env():
    """Create a local .env with random secrets the first time (never committed)."""
    env_file = ROOT / ".env"
    if not env_file.exists():
        example = (ROOT / ".env.example").read_text(encoding="utf-8")
        content = example.replace("change-me-jwt-signing-key", secrets.token_urlsafe(48))
        content = content.replace("change-me-service-key", secrets.token_urlsafe(48))
        content = content.replace("change-me-demo-password", "Iqama-" + secrets.token_urlsafe(9))
        env_file.write_text(content, encoding="utf-8")
        print(f"Created {env_file} with fresh random secrets.")
    values = {}
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
    return values


def base_env():
    env = os.environ.copy()
    env.update({k: v for k, v in ensure_env().items() if k not in os.environ})
    env.setdefault("REGISTRY_URL", f"http://127.0.0.1:{REGISTRY[2]}")
    env["PYTHONUNBUFFERED"] = "1"
    return env


def port_of(name, default):
    return int(os.environ.get(f"{name.upper().replace('-', '_')}_PORT", default))


def manage(directory, *args, env=None, check=True):
    return subprocess.run([PYTHON, "manage.py", *args], cwd=ROOT / directory, env=env or base_env(), check=check)


def cmd_migrate(_):
    for name, directory, _ in ALL:
        if name == "gateway":
            continue  # no database
        print(f"== {name}: migrate")
        manage(directory, "migrate", "--noinput", "-v", "0")


def cmd_seed(_):
    manage("services/identity-service", "seed_demo")


def cmd_test(_):
    failures = []
    for name, directory, _ in ALL:
        print(f"\n===== {name} =====", flush=True)
        env = base_env()
        env["LOG_LEVEL"] = "CRITICAL"
        if manage(directory, "test", "-v", "1", env=env, check=False).returncode != 0:
            failures.append(name)
    print("\nFAILED: " + ", ".join(failures) if failures else "\nAll service test-suites passed.")
    sys.exit(1 if failures else 0)


def wait_for(url, timeout=30):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return True
        except OSError:
            time.sleep(0.3)
    return False


def start(name, directory, port, env, logs, instance_suffix=""):
    env = env.copy()
    env.update({"SERVICE_HOST": "127.0.0.1", "SERVICE_PORT": str(port),
                "SERVICE_INSTANCE_ID": f"{name}-{port}{instance_suffix}"})
    log = open(logs / f"{name}-{port}.log", "a", encoding="utf-8")
    proc = subprocess.Popen([PYTHON, "manage.py", "runserver", "--noreload", f"127.0.0.1:{port}"],
                            cwd=ROOT / directory, env=env, stdout=log, stderr=subprocess.STDOUT)
    return proc


def cmd_up(args):
    env = base_env()
    replicas = dict(item.split("=") for item in args.replicas)
    logs = ROOT / "logs"
    logs.mkdir(exist_ok=True)
    if not args.no_migrate:
        cmd_migrate(args)
    procs = []

    def stop(*_):
        print("\nStopping IQAMA…")
        for proc in reversed(procs):
            proc.send_signal(signal.SIGTERM)
        for proc in procs:
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        sys.exit(0)

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)

    name, directory, port = REGISTRY
    port = port_of(name, port)
    procs.append(start(name, directory, port, env, logs))
    if not wait_for(f"http://127.0.0.1:{port}/health/"):
        print("Registry failed to start; see logs/registry-*.log")
        stop()
    print(f"registry      http://127.0.0.1:{port}")

    for name, directory, port in SERVICES:
        port = port_of(name, port)
        for i in range(int(replicas.get(name, 1))):
            procs.append(start(name, directory, port + 100 * i, env, logs))
            print(f"{name:<13} http://127.0.0.1:{port + 100 * i}")
    name, directory, port = GATEWAY
    port = port_of(name, port)
    procs.append(start(name, directory, port, env, logs))
    wait_for(f"http://127.0.0.1:{port}/health/")
    print(f"\nIQAMA is up: http://127.0.0.1:{port}   (logs in ./logs, Ctrl-C to stop)")
    while True:
        for proc in procs:
            if proc.poll() is not None and not args.keep_going:
                print(f"A process exited (pid {proc.pid}, code {proc.returncode}); see ./logs")
        time.sleep(2)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("migrate").set_defaults(func=cmd_migrate)
    sub.add_parser("seed").set_defaults(func=cmd_seed)
    sub.add_parser("test").set_defaults(func=cmd_test)
    up = sub.add_parser("up")
    up.add_argument("--replicas", nargs="*", default=[], help="e.g. marketplace=2 events=2")
    up.add_argument("--no-migrate", action="store_true")
    up.add_argument("--keep-going", action="store_true", default=True)
    up.set_defaults(func=cmd_up)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
