# Questions and decisions

This file records the questions asked during implementation, the answers
received, the architectural decisions taken and the assumptions still open.
Sources: functional specification (CdC fonctionnel v1.0), technical
specification (CdC technique v1.0), UML design document v1.0, the course
slides (Introduction, Django first steps, URLs/Forms/Templates,
Authentication 1-2 and 2-2, Reverse proxy / Load balancer / Service discovery)
and the IQAMA overview image.

## 1. Questions asked and answers

| # | Question | Why it mattered | Answer (team) |
|---|----------|-----------------|---------------|
| Q1 | The technical spec requires a plain HTML/CSS/JS front end "without an extra framework", the project brief requires shadcn/ui (React). Which wins? | Decides the whole frontend stack. | **Vanilla HTML/CSS/JS.** shadcn/ui is used as the *design language* (token names, component anatomy, states), re-implemented in CSS + ES modules. No React. |
| Q2 | The UML document limits jobs to administrators (no applications) and well-being to a resource catalogue; the overview image adds local businesses publishing jobs, applications, support requests and peer supporters. Which scope? | Changes actors, roles, models and permissions. | **UML core + extensions.** Every UML use case is implemented as specified; the image's features are added as clearly flagged extensions. |
| Q3 | Docker is not installed on the development machine; the course teaches Traefik + Consul. How should the platform run and be verified? | Decides gateway and registry technology. | **Django gateway + Django registry** (no external binaries). Docker files are still provided. |
| Q4 | The spec says French UI for v1; the brief asks for Arabic RTL. Which languages? | i18n scope. | **English and Arabic (RTL).** |

## 2. Conflicts found in the documents and how they were resolved

| Conflict | Sources | Decision |
|---|---|---|
| Database: PostgreSQL (CdC) vs SQLite (project brief §17) | CdC technique §2, brief §17 | **SQLite**, one file per service, as the later and explicit brief requires. Separation per service is kept exactly as the CdC asks ("chaque service possède sa propre base"). Limitations documented in README. |
| Frontend technology | CdC technique §2 vs brief §16 | Q1: vanilla. |
| Who publishes job offers | CdC FP4 / UML vs image | Q2: admins publish directly; local businesses (new `EMPLOYER` role) submit offers that an admin must approve. |
| Well-being scope | UML (catalogue only) vs image (support requests, peer supporters) | Q2: catalogue as specified + confidential peer support as extension. Professional care stays out of scope (CdC §1.3). |
| Real-time chat is out of scope (CdC §1.3) but peer support needs conversations | CdC §1.3 | Asynchronous messages (no websockets, no live updates). |
| Interface language: French (CdC §3.1) | CdC §3.1 vs Q4 | Q4: English + Arabic. French can be added as a third dictionary without code changes. |
| Gateway: CdC allows "a reverse proxy or simple configuration"; course shows Traefik | CdC §1.2, course | Q3: Django gateway implementing the same responsibilities (routing, discovery, load balancing, auth check, throttling). |
| Registry: course shows Consul | course "Service discovery" | Q3: Django registry implementing Consul's workflow (Register, Query, health checks, deregistration). |
| Identity service | The brief lists six services; the CdC lists an identity service as a separate service | Identity is a **seventh, separate** service (centralised authentication, as the course's Authentication 2-2 lecture requires). It is infrastructure for the six business services. |
| Event categories | UML enum vs image (workshops, competitions) | Added `WORKSHOP` and `COMPETITION` to the UML enum. |
| Residence | UML: maintenance + complaint; image: administrative documents, shared areas | Added `ADMINISTRATIVE` type (certificate, room change) and `area` (room / shared area). |
| Lost & found | UML: contact info only; image: "arrange a safe way to recover it" | Added private *recovery requests* (claims) visible only to the author. |

## 3. Architectural decisions

| ID | Decision | Rationale |
|---|---|---|
| D1 | 9 deployable components: registry, gateway, identity + 6 business services. | One business domain per service (course: "a microservice performs one business task"). Registry and gateway are infrastructure. |
| D2 | Django + Django REST Framework for every component. | Mandatory; DRF gives serializers, validation, permissions, pagination, as taught. |
| D3 | Database per service: one SQLite file per service, path configurable (`SQLITE_PATH`) for Docker volumes. | Course "Database per service"; CdC §3.3. No cross-service foreign keys: references are plain ids (`owner_id`, `student_id`). |
| D4 | Centralised JWT authentication with `djangorestframework-simplejwt` (Authentication 2-2: "authentification centralisée, valider le token sur chaque requête"). Identity signs tokens; every service validates them **locally** with the shared key and rebuilds the user from claims (`role`, `name`, `email`, `company`). | No service reads the Identity database, no duplicated user tables, works when Identity is briefly down. |
| D5 | Custom user model with `email` as `USERNAME_FIELD`, `role` field, and one Django `Group` per role created automatically (Authentication 2-2: `Compte`, `CompteManager`, groups initialised in `apps.py`). | Course pattern. |
| D6 | Service-to-service calls use a separate short-lived **service JWT** (60 s, different key, audience `iqama-internal`), on `/internal/v1/...` endpoints that the gateway never routes. | Course: "restreindre les appels inter-services: requêtes authentifiées via JWT". A user token can never call an internal endpoint. |
| D7 | Synchronous REST only, no message broker. | The CdC specifies HTTP/REST + JSON; no requirement needs asynchronous delivery. A broker would be unjustified infrastructure (brief §6). |
| D8 | Service registry: self-registration + heartbeats (every 10 s) + active HTTP health checks by the registry (every 10 s, DOWN after 2 failures or 45 s without heartbeat) + automatic deregistration after 5 min DOWN + deregistration on SIGTERM. | Same workflow as Consul in the course (register, query, health check). |
| D9 | Client-side discovery: the gateway and services query the registry, cache results 5 s, fall back to the stale cache if the registry is down, round-robin across instances, fail over to the next instance on connection errors. | Load balancing as in the Traefik lecture; resilience if the registry restarts. |
| D10 | Gateway responsibilities: prefix routing, early JWT rejection, login rate-limit (10/min/IP), uniform error envelope, 503 when a service is down, 504 on timeout, `X-Request-ID` propagation, API composition for admin statistics, static frontend hosting (single origin, no CORS). | API Gateway definition from the Introduction lecture (routing, authentication, throttling, aggregation). |
| D11 | Account deletion = "saga"-like orchestration by Identity: each service purges the user's data through its internal API; if any service fails, the account is **suspended** (not deleted) and the admin retries later. | No distributed transactions across databases; consistent failure behaviour. Implements the data-removal procedure of CdC §5.1. |
| D12 | Uniform error format `{"error": {"code", "message", "details"}}` across all services and the gateway. | One error contract for the frontend. |
| D13 | Shared library `libs/iqama-common` (microservice chassis): auth, permissions, registry client, error handler, pagination, health view, test helpers. **No models, no business rules.** | Avoids copy-pasting infrastructure in 9 places while keeping domains independent. Each service pins it in its own requirements. |
| D14 | Frontend: vanilla ES modules, hash router, served by the gateway; shadcn/ui token vocabulary in CSS custom properties; Lucide icons (pinned CDN build); English/Arabic dictionaries; logical CSS properties for RTL; light/dark themes. | Q1, Q4. |
| D15 | Tokens stored in `localStorage` (15-minute access token, refresh token blacklisted on logout). All rendering uses `textContent`; `innerHTML` is forbidden in the UI kit. | Acceptable trade-off for an SPA without a BFF; XSS is the main risk and is mitigated at the rendering layer. |

## 4. Assumptions (non-blocking, chosen and documented)

* Visitors only see home, login and registration (UML Appendix B default). Every service API requires a JWT.
* Self-registration creates a `STUDENT`; local businesses self-register as `EMPLOYER`; administrators are created by an administrator (UML UC-VIS-01).
* Employer offers need admin approval; editing a published employer offer sends it back to review.
* Applications are optional per offer (`accepts_applications`); otherwise "how to apply" is shown (UML behaviour).
* Peer supporters are existing student accounts appointed by an admin (looked up through the Identity internal API). Administrators **cannot** read support requests or messages, only anonymous totals.
* Students may stay anonymous towards supporters (default on).
* Emergency guidance shows the Algerian civil protection number (14) and the university health centre; to be confirmed by the team.
* Images/attachments are not part of the MVP (UML Appendix B).
* Optional moderation service (reports, reviews: FP11/FP12) is **not implemented**. Admin hide/restore (UC-ADM-06) is implemented inside marketplace and lost & found.
* Error messages produced by the backend are in English; the frontend translates its own texts and enum labels but shows server validation messages as received.

## 5. Unresolved / to confirm with the supervisor

1. PostgreSQL (CdC) vs SQLite (brief): confirm SQLite is acceptable for the defence.
2. Whether a real Traefik + Consul deployment should be demonstrated (configuration can be added; the Django registry already follows the same model).
3. Emergency numbers and wording for the well-being section.
4. Whether the optional moderation service (FP11, FP12) is expected.
5. Docker Compose files are provided but could not be executed on the development machine (Docker not installed); the gunicorn command used in the images was tested locally.
