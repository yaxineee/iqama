# IQAMA architecture

## 1. Overview

```mermaid
flowchart LR
    B["Browser<br/>HTML · CSS · JS (EN / AR)"] -->|"HTTPS /api/v1/*<br/>Bearer JWT"| GW["API Gateway<br/>Django · :8000<br/>no database"]
    B -->|"/ (static files)"| GW

    subgraph Infra["Infrastructure"]
      REG["Service Registry<br/>Django · :8500<br/>registry.sqlite3"]
    end

    subgraph Core["Identity"]
      ID["Identity service<br/>:8001<br/>identity.sqlite3"]
    end

    subgraph Business["Six business microservices"]
      MK["Marketplace<br/>:8002<br/>db.sqlite3"]
      JB["Jobs<br/>:8003<br/>db.sqlite3"]
      LF["Lost & Found<br/>:8004<br/>db.sqlite3"]
      MH["Mental health<br/>:8005<br/>db.sqlite3"]
      RS["Residence<br/>:8006<br/>db.sqlite3"]
      EV["Events<br/>:8007<br/>db.sqlite3"]
    end

    GW -- "discover (service JWT)" --> REG
    GW -- "route /auth, /users" --> ID
    GW -- "/marketplace" --> MK
    GW -- "/jobs" --> JB
    GW -- "/lost-found" --> LF
    GW -- "/wellbeing" --> MH
    GW -- "/residence" --> RS
    GW -- "/events" --> EV

    ID & MK & JB & LF & MH & RS & EV -. "register + heartbeat" .-> REG
    REG -. "GET /health/ every 10 s" .-> ID & MK & JB & LF & MH & RS & EV

    ID -- "DELETE /internal/v1/users/{id}/data/<br/>(account deletion)" --> MK & JB & LF & MH & RS & EV
    MH -- "GET /internal/v1/users/lookup/<br/>(appoint supporter)" --> ID
```

Every box is a separate Django project, a separate OS process (or container)
with its own settings, URL configuration, migrations, tests, requirements,
Dockerfile and database file.

| Component | Directory | Port | Database | Responsibility |
|---|---|---|---|---|
| Service registry | `registry-service/` | 8500 | own SQLite | Registration, discovery, health checks, deregistration |
| API gateway | `api-gateway/` | 8000 | none | Single entry point, routing, JWT pre-check, throttling, error envelope, statistics aggregation, serves the frontend |
| Identity | `services/identity-service/` | 8001 | own SQLite | Accounts, roles, login/logout, JWT issuing, admin account management, user-data deletion orchestration |
| Marketplace | `services/marketplace-service/` | 8002 | own SQLite | Items for sale/exchange, services offered/requested, categories, moderation |
| Jobs | `services/jobs-service/` | 8003 | own SQLite | Job offers, approval workflow, applications |
| Lost & found | `services/lost-found-service/` | 8004 | own SQLite | Lost/found reports, recovery requests, moderation |
| Mental health | `services/mental-health-service/` | 8005 | own SQLite | Well-being resources, peer supporters, confidential support requests |
| Residence | `services/residence-service/` | 8006 | own SQLite | Maintenance, complaints, administrative requests, status workflow + history |
| Events | `services/events-service/` | 8007 | own SQLite | Events, registrations, capacity, participants |

## 2. Why these boundaries

Each business service maps to one functional section of the specification
(FP3 to FP8) and one bounded context of the UML class diagram:

* the six domains share **no entity**: a listing, a job offer, a report, a
  resource, a residence request and an event have different lifecycles,
  statuses and rules;
* they only share the *identity* of the person acting, which is a separate
  concern owned by the Identity service and carried by the JWT;
* each can change, be redeployed or fail without the others noticing
  (demonstrated by the failure test, section 6).

Data owned elsewhere is referenced by identifier only (`owner_id`,
`student_id`, `author_id`) with a **snapshot** of the display name taken from
the token at creation time. This avoids synchronous calls to Identity on every
read (better availability) at the cost of names not updating retroactively,
an accepted trade-off.

## 3. Communication

| Kind | Mechanism | Used for |
|---|---|---|
| Client to platform | REST/JSON over HTTP through the gateway, `Authorization: Bearer <access JWT>` | Every user action |
| Gateway to service | REST/JSON, path preserved, instance chosen from the registry (round-robin, failover) | Routing |
| Service to service | REST/JSON on `/internal/v1/...`, `Authorization: Service <service JWT>`, address from the registry | Account purge (Identity → 6 services), supporter appointment (Mental health → Identity), statistics (Gateway → 7 services) |
| Service to registry | REST/JSON with service JWT | Register, heartbeat, deregister, discover |

No message broker is used: no requirement needs asynchronous delivery and the
CdC prescribes HTTP/REST + JSON (D7 in QUESTIONS_AND_DECISIONS.md).

### Request flow

```mermaid
sequenceDiagram
    participant U as Browser
    participant G as Gateway
    participant R as Registry
    participant E as Events (instance)
    U->>G: POST /api/v1/events/12/register/ (Bearer JWT)
    G->>G: verify JWT signature/expiry (reject early if invalid)
    G->>R: GET /api/v1/registry/services/events/ (cached 5 s)
    R-->>G: healthy instances [events-8007, ...]
    G->>E: POST /api/v1/events/12/register/ (+ X-Request-ID, X-Forwarded-For)
    E->>E: validate JWT again, role = STUDENT, business rules
    E-->>G: 201 {registration}
    G-->>U: 201 (+ X-Served-By, X-Request-ID)
```

### Account deletion (cross-service workflow)

```mermaid
sequenceDiagram
    participant A as Admin (browser)
    participant I as Identity
    participant R as Registry
    participant S as Each business service (x6)
    A->>I: DELETE /api/v1/users/42/
    loop marketplace, jobs, lost-found, mental-health, residence, events
      I->>R: discover service
      I->>S: DELETE /internal/v1/users/42/data/ (service JWT)
      S-->>I: 200 {deleted counts}
    end
    alt all services answered
      I->>I: delete account
      I-->>A: 200 {results}
    else one service unavailable
      I->>I: suspend account (cannot log in)
      I-->>A: 503 partial_failure {failed_services}
    end
```

There is no distributed transaction: each service owns its data and deletes it
itself; failures leave the system in a safe state (account suspended) that can
be retried.

## 4. Authentication and authorisation

* **Centralised authentication** (course, Authentication 2-2): Identity is the
  only service storing passwords (Django PBKDF2 hashers) and the only issuer of
  tokens (`djangorestframework-simplejwt`, access 15 min, refresh 7 days,
  rotation + blacklist on logout).
* **Claims**: `user_id`, `role` (`STUDENT`, `ADMIN`, `EMPLOYER`), `email`,
  `name`, `company`.
* **Validation everywhere**: every service uses `JWTStatelessUserAuthentication`
  (no DB lookup) and rebuilds an `IqamaTokenUser`. The gateway also checks the
  signature first (defence in depth).
* **Authorisation per service** with DRF permission classes (`IsAdmin`,
  `IsStudent`, `IsEmployer`, `IsAdminOrReadOnly`, `has_role(...)`) plus
  object-level ownership checks (`owner_id == request.user.uid`). Hiding a
  button is never relied on (FC2).
* **Roles as Django groups** in Identity (`STUDENT`, `ADMIN`, `EMPLOYER`
  groups created on `post_migrate`), as in the course.
* **Suspension**: Identity refuses login and token refresh; already-issued
  access tokens expire within 15 minutes (documented trade-off of stateless
  JWTs).
* **Service-to-service**: separate key, 60-second tokens, `aud=iqama-internal`;
  internal endpoints only accept these.

## 5. Service registry and discovery

```mermaid
stateDiagram-v2
    [*] --> UP: POST /instances/ (register)
    UP --> UP: heartbeat / health 200
    UP --> DOWN: 2 failed health checks or no heartbeat for 45 s
    DOWN --> UP: health 200 again or re-register
    DOWN --> [*]: no heartbeat for 5 min (auto deregistration)
    UP --> [*]: DELETE /instances/{id}/ on SIGTERM
```

* Instances register themselves at start-up (`iqama_common.registry`), with
  `SERVICE_HOST`, `SERVICE_PORT` or `SERVICE_BASE_URL` from the environment
  (never hard-coded addresses: CdC §1.2).
* If the registry restarts and forgets an instance, the next heartbeat gets
  404 and the instance re-registers.
* Discovery returns only `UP` instances. Clients cache 5 s and use the stale
  cache if the registry is unreachable.
* Docker Compose's DNS is not used for routing decisions: the registry is what
  makes several instances of the same service discoverable and load-balanced
  (`python scripts/iqamactl.py up --replicas marketplace=2`).

## 6. Failure handling

| Failure | Behaviour | Verified by |
|---|---|---|
| A business service crashes | Gateway fails over to another instance; if none, returns `503 service_unavailable`; registry marks it DOWN within about 20-30 s; other services keep working; dashboard tiles show "Unavailable" | `scripts/integration_test.py` step 7, gateway unit tests |
| Service comes back | It re-registers; health check marks it UP; traffic resumes; its SQLite data is intact | integration test step 7 |
| Slow service | 10 s timeout, `504 gateway_timeout`; idempotent methods retried on another instance | gateway tests |
| Registry down | Services keep retrying registration; discovery uses the stale cache | registry client code |
| Identity down | Already-logged-in users keep working (tokens validated locally); login fails with 503 | design (D4) |
| Partial failure during account deletion | Account suspended, admin informed which services failed | identity tests |
| Statistics with a service down | That service is reported unavailable; the others are displayed (UC-ADM-08 2a) | gateway tests, integration test |

## 7. Independent deployment

* Each component has its own `requirements.txt`, `Dockerfile` and
  `manage.py`; it can be started alone:
  `cd services/events-service && python manage.py migrate && python manage.py runserver 8007`.
* Containers run one gunicorn worker each; scaling = more containers, each
  registering itself.
* A new version of one service is deployed by restarting only that service;
  no shared schema migration is ever needed.

## 8. Course concepts and where they are implemented

| Lecture concept | Where in the code |
|---|---|
| Microservice = autonomous component, own task, independently deployable | 9 Django projects, separate processes, `scripts/iqamactl.py`, Dockerfiles |
| API Gateway: single entry point, routing, authentication, throttling, aggregation | `api-gateway/gateway/proxy.py`, `api-gateway/gateway/views.py` |
| Service registry & discovery (Consul: register, query, health check) | `registry-service/registry/`, `libs/iqama-common/iqama_common/registry.py` |
| Load balancing (Traefik round robin) | `registry.ordered_instances()` + gateway failover |
| Database per service | one `db.sqlite3` per service, `sqlite_database()` |
| Django MVT, apps, `manage.py`, settings via environment variables, venv/requirements | every service |
| Custom user model with email login and roles (`Compte`, `CompteManager`) | `services/identity-service/accounts/models.py` |
| Groups and permissions created automatically | `accounts/apps.py` (`post_migrate`), `User.save()` |
| JWT with simplejwt (`TokenObtainPairView`, refresh, rotation, blacklist) | `accounts/views.py`, `iqama_common/conf.py` |
| Centralised auth, validate token on every request, per-service permissions, protected ViewSets | `iqama_common/auth.py`, `iqama_common/permissions.py`, each `views.py` |
| Authenticated inter-service calls with JWT | `iqama_common/service_auth.py` |
| Health checks (`/health/`) | `iqama_common/views.py`, registry checker |

Concepts from the course that are **not** implemented: Traefik and Consul
themselves (replaced by Django equivalents, Q3), HTTPS/Let's Encrypt (local
development only), mTLS, message broker, distributed tracing.

## 9. SQLite limitations

SQLite allows one writer at a time per file. Each service has its own file, so
services never contend with each other, and the 20-second busy timeout absorbs
short bursts. It is appropriate for this academic, single-host deployment; it
is **not** suitable for high write concurrency or for several containers
writing the same file. Moving one service to PostgreSQL only requires changing
that service's `DATABASES` setting.
