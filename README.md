# IQAMA

IQAMA is a web platform for students living in university residences. It
brings six services into one place: a student marketplace, job offers, lost &
found, mental health and peer support, residence requests, and events.

It is built as **microservices**. Each service is its own Django project with
its own process, settings, API, database, migrations, tests and Dockerfile.
A gateway is the single entry point and a registry lets services find each
other.

University project for the courses *Web Avancé et Microservices* (WAMS) and
*Gestion de Projet* (GP), academic year 2026-2027. The project documents
(CdC fonctionnel, CdC technique, UML design document) are in
[documentation/specs/](documentation/specs/). Decisions and open questions are
in [QUESTIONS_AND_DECISIONS.md](QUESTIONS_AND_DECISIONS.md).

## Quick start

Requires Python 3.11+ (tested with 3.12). No Docker, no Node.js. On Linux or
macOS:

```bash
git clone https://github.com/yaxineee/iqama.git
cd iqama
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python scripts/iqamactl.py migrate
.venv/bin/python scripts/iqamactl.py seed
.venv/bin/python scripts/iqamactl.py up
```

On Windows, use `.venv\Scripts\pip` and `.venv\Scripts\python` instead.

`migrate` creates `.env` with random secrets and builds every service's
database; `seed` adds the demo accounts; `up` starts the registry, the seven
services and the gateway. Then open **http://127.0.0.1:8000** and sign in with
`student@iqama.test`, `employer@iqama.test` or `admin@iqama.test`. The
password is the `DEMO_PASSWORD` value in the generated `.env` file. Stop the
platform with Ctrl-C. Details follow below.

## Contents

1. [Technologies](#technologies)
2. [Architecture](#architecture)
3. [Services](#services)
4. [Directory structure](#directory-structure)
5. [Installation](#installation)
6. [Configuration](#configuration)
7. [Databases and migrations](#databases-and-migrations)
8. [Running](#running)
9. [Using the platform](#using-the-platform)
10. [API](#api)
11. [Tests](#tests)
12. [Docker](#docker)
13. [Known limitations](#known-limitations)

## Technologies

| Layer | Choice |
|---|---|
| Backend | Python 3.12, Django 5.2 LTS, Django REST Framework 3.16 |
| Authentication | djangorestframework-simplejwt 5.5 (JWT, rotation, blacklist) |
| Filtering, docs | django-filter, drf-spectacular (OpenAPI 3 + Swagger UI) |
| Databases | SQLite, one file per service |
| Inter-service | HTTP/REST + JSON (`requests`), service JWTs |
| Gateway, registry | Django (custom, see [ARCHITECTURE.md](documentation/ARCHITECTURE.md)) |
| Frontend | HTML, CSS, JavaScript ES modules (no framework, no build step), shadcn/ui design language, Lucide icons, English + Arabic (RTL), light/dark. Design system: [frontend/DESIGN.md](frontend/DESIGN.md) |
| Serving | `runserver` locally, gunicorn in containers |

## Architecture

```mermaid
flowchart LR
    Browser --> Gateway["API gateway :8000"]
    Gateway --> Registry["Service registry :8500"]
    Gateway --> Identity[":8001 identity"]
    Gateway --> M[":8002 marketplace"]
    Gateway --> J[":8003 jobs"]
    Gateway --> L[":8004 lost-found"]
    Gateway --> H[":8005 mental-health"]
    Gateway --> R[":8006 residence"]
    Gateway --> E[":8007 events"]
    Identity & M & J & L & H & R & E -. register / heartbeat .-> Registry
```

* The browser only talks to the **gateway**, which also serves the frontend.
* The gateway asks the **registry** which instances of a service are healthy,
  then forwards the request (round-robin, failover, 503 if none).
* **Identity** issues JWTs at login. Every service checks the token itself
  with the shared signing key. No service reads another service's database.
* Services call each other only through internal REST endpoints protected by
  short-lived service tokens.

Full explanation, sequence diagrams, failure handling and the link with the
course: [documentation/ARCHITECTURE.md](documentation/ARCHITECTURE.md).
Database diagrams: [documentation/DATABASE.md](documentation/DATABASE.md).
API reference: [documentation/API.md](documentation/API.md).
Team handbook for newcomers, in English and Arabic (PDF, about 46 pages per language):
[documentation/IQAMA-Team-Handbook.pdf](documentation/IQAMA-Team-Handbook.pdf)
(rebuild with `python3 documentation/handbook/build.py`, needs Google Chrome).

## Services

| Service | Port | Responsibility | Main rules |
|---|---|---|---|
| **registry** | 8500 | Register, discover, health-check and deregister instances | Instance DOWN after 2 failed checks or 45 s without heartbeat; removed after 5 min |
| **gateway** | 8000 | Single entry point, routing, token pre-check, login throttling, error format, statistics, frontend | No database |
| **identity** | 8001 | Accounts (student, administrator, local business), login/logout, JWT, profile, account administration | Self-registration = student; admins created by admins; suspended accounts cannot log in; deletion purges data in every service |
| **marketplace** | 8002 | Items for sale or exchange, services offered or requested | Only the owner edits; others see ACTIVE listings; admins hide/restore |
| **jobs** | 8003 | Job offers, local business approval workflow, applications | Students see PUBLISHED offers; business offers need admin approval; one application per offer |
| **lost-found** | 8004 | Lost/found reports, private recovery requests | Title, description, category, date required; date not in the future; resolved reports leave the list |
| **mental-health** | 8005 | Well-being resources, peer supporters, confidential support requests | Only published resources; disclaimer on every resource; admins never see request contents |
| **residence** | 8006 | Maintenance, complaints and administrative requests | Reference + status + history; NEW → IN_PROGRESS/REJECTED → RESOLVED/REJECTED; reason required to reject |
| **events** | 8007 | Events and registrations | Duplicate registration refused by a DB constraint; capacity; cancellation keeps registrations |

Features from the UML document are implemented as specified; features that
come from the overview image (local businesses, applications, peer support,
recovery requests, administrative requests, shared areas, workshops and
competitions) are flagged as **extensions** in code comments and in
QUESTIONS_AND_DECISIONS.md. The optional moderation service (content reports,
reviews) is not implemented.

## Directory structure

```
iqama/
├── api-gateway/              Django project: gateway (proxy, status, stats, frontend hosting)
├── registry-service/         Django project: service registry + health checker
├── services/
│   ├── identity-service/     accounts app: custom user, JWT, admin
│   ├── marketplace-service/  marketplace app
│   ├── jobs-service/         jobs app
│   ├── lost-found-service/   lostfound app
│   ├── mental-health-service/ wellbeing app
│   ├── residence-service/    residence app
│   └── events-service/       events app
│       ├── manage.py
│       ├── <name>_project/   settings.py, urls.py, wsgi.py
│       ├── <app>/            models, serializers, views, urls, migrations/, tests/
│       ├── requirements.txt
│       └── Dockerfile
├── libs/iqama-common/        shared chassis: JWT auth, permissions, registry client, errors, pagination, health
├── frontend/                 index.html, DESIGN.md (design system), assets/css (tokens, components, layout), assets/js (app, pages, locales)
├── scripts/
│   ├── iqamactl.py           migrate / seed / up / test for the whole platform
│   └── integration_test.py   end-to-end checks against a running platform
├── documentation/            ARCHITECTURE.md, DATABASE.md, API.md
├── docker-compose.yml
├── .env.example
├── requirements-dev.txt
└── QUESTIONS_AND_DECISIONS.md
```

## Installation

Requirements: Python 3.11+ (tested with 3.12) and a browser. No Node.js, no
Docker needed for local development.

```bash
cd iqama
python3 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements-dev.txt
```

(`uv venv .venv && uv pip install --python .venv/bin/python -r requirements-dev.txt` works too.)

## Configuration

All settings come from environment variables; nothing secret is in the code.
`scripts/iqamactl.py` creates `.env` from `.env.example` on first use with
**freshly generated random secrets**. To do it by hand:

```bash
cp .env.example .env
```

| Variable | Used by | Meaning |
|---|---|---|
| `JWT_SIGNING_KEY` | identity, every service, gateway | Signs/validates user tokens (shared secret) |
| `SERVICE_JWT_KEY` | every component | Signs/validates service-to-service tokens (different key) |
| `JWT_ACCESS_MINUTES`, `JWT_REFRESH_DAYS` | identity | Token lifetimes (15 min / 7 days) |
| `REGISTRY_URL` | services, gateway | Registry address |
| `HEARTBEAT_INTERVAL` | services | Seconds between heartbeats (10) |
| `SERVICE_HOST`, `SERVICE_PORT`, `SERVICE_BASE_URL`, `SERVICE_INSTANCE_ID` | each service | How the instance registers itself |
| `SQLITE_PATH` | each service | Location of its SQLite file (Docker volume) |
| `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `ALLOWED_HOSTS` | each component | Standard Django settings |
| `DEMO_PASSWORD` | identity `seed_demo` | Password of the demo accounts |
| `LOGIN_RATE_LIMIT`, `GATEWAY_TIMEOUT` | gateway | Login attempts/minute/IP (10), upstream timeout (10 s) |

## Databases and migrations

Each service owns one SQLite file (`<service>/db.sqlite3` locally,
`/data/db.sqlite3` in its own Docker volume). Migrations are versioned in each
app's `migrations/` folder.

Migrate everything:

```bash
.venv/bin/python scripts/iqamactl.py migrate
```

Migrate one service only (example):

```bash
cd services/events-service && ../../.venv/bin/python manage.py migrate
```

Create the demo accounts (`admin@iqama.test`, `student@iqama.test`,
`student2@iqama.test`, `employer@iqama.test`, password = `DEMO_PASSWORD` in
`.env`):

```bash
.venv/bin/python scripts/iqamactl.py seed
```

## Running

### The whole platform

```bash
.venv/bin/python scripts/iqamactl.py up
```

This migrates, then starts the registry, the seven services and the gateway,
each as its own process (logs in `logs/`). Open **http://127.0.0.1:8000**.
Stop with Ctrl-C (each service deregisters itself).

Run two instances of a service to see load balancing:

```bash
.venv/bin/python scripts/iqamactl.py up --replicas marketplace=2
```

### One service on its own

Each service works alone (it retries registration until the registry is up):

```bash
cd services/marketplace-service
```

```bash
SERVICE_PORT=8002 ../../.venv/bin/python manage.py runserver --noreload 127.0.0.1:8002
```

It answers on `http://127.0.0.1:8002/api/v1/marketplace/...` and
`/api/v1/marketplace/docs/`. Use the same `.env` values (`set -a; . ../../.env; set +a`)
so it shares the JWT key.

## Using the platform

| Role | What to try |
|---|---|
| Student | Publish a marketplace listing, close it; report a found object; ask for peer support; submit a residence request and follow its history; register to an event (a second registration is refused) |
| Local business | Register at `#/register/business`, write a job offer, submit it for review, accept an application |
| Administrator | Dashboard statistics, approve job offers, publish events and resources, process residence requests, hide content, appoint peer supporters, suspend/delete accounts, view the registry on "Platform" |

The interface switches between English and Arabic (right-to-left) and between
light and dark themes from the header. It is responsive from 320 px phones to
large screens.

## API

Summary in [documentation/API.md](documentation/API.md); interactive Swagger
UI per service, for example http://127.0.0.1:8000/api/v1/events/docs/
(use "Authorize" with an access token from `POST /api/v1/auth/login/`).

## Tests

Unit and API tests of every component (models, validation, business rules,
authentication, role and ownership permissions, internal endpoints, error
format, registry health logic, gateway routing/failover):

```bash
.venv/bin/python scripts/iqamactl.py test
```

One component:

```bash
cd services/residence-service && ../../.venv/bin/python manage.py test
```

End-to-end tests against the running platform (gateway routing, JWT
propagation, discovery, cross-service calls, load balancing, account purge in
six databases, crash detection, fault isolation and recovery). Start the
platform with two marketplace replicas first:

```bash
.venv/bin/python scripts/iqamactl.py up --replicas marketplace=2
```

```bash
.venv/bin/python scripts/integration_test.py
```

The integration test deliberately kills the events service and restarts it
outside `iqamactl`; stop that process yourself afterwards if needed.

Last results on the development machine: 126 unit/API tests passed
(registry 10, identity 24, marketplace 15, jobs 14, lost-found 11, mental-health 15,
residence 12, events 13, gateway 12); integration test 25/25 checks passed.

## Docker

Every component has a Dockerfile (build context = repository root because of
the shared library) and `docker-compose.yml` starts the whole platform with
one named volume per database:

```bash
cp .env.example .env
```

```bash
docker compose up --build
```

Then seed the demo accounts:

```bash
docker compose exec identity python manage.py seed_demo
```

Put real random values in `.env` before starting (the example values are
placeholders). Data survives `docker compose down` / `up` because each SQLite
file lives in its own named volume (`docker compose down -v` deletes them).

**Not verified:** Docker is not installed on the machine used to build the
project, so the images and the Compose file have not been run. The gunicorn
command they use was tested locally (registration on start, deregistration on
SIGTERM).

## Known limitations

* SQLite allows one writer at a time per file: fine for this academic,
  single-host deployment, not for high write concurrency. Each service can be
  moved to PostgreSQL by changing its own `DATABASES`.
* A suspended user keeps a valid access token until it expires (max 15 min);
  refresh is refused immediately.
* Backend validation messages are in English; the interface itself is
  translated.
* No HTTPS (local development), no message broker, no distributed tracing.
* Images/attachments are not supported (not part of the MVP).
* The Lucide icons and web fonts load from public CDNs; offline, the interface
  still works with system fonts but icons are missing.
