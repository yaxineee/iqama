# IQAMA databases

Each component owns exactly one SQLite file. Nothing else opens it.

| Component | Default file (local) | Docker volume path | Migrations |
|---|---|---|---|
| Registry | `registry-service/db.sqlite3` | `registry-data:/data/db.sqlite3` | `registry/migrations/` |
| Identity | `services/identity-service/db.sqlite3` | `identity-data:/data/db.sqlite3` | `accounts/migrations/` (+ simplejwt blacklist) |
| Marketplace | `services/marketplace-service/db.sqlite3` | `marketplace-data:/data/db.sqlite3` | `marketplace/migrations/` (0002 = default categories) |
| Jobs | `services/jobs-service/db.sqlite3` | `jobs-data:/data/db.sqlite3` | `jobs/migrations/` |
| Lost & found | `services/lost-found-service/db.sqlite3` | `lost-found-data:/data/db.sqlite3` | `lostfound/migrations/` |
| Mental health | `services/mental-health-service/db.sqlite3` | `mental-health-data:/data/db.sqlite3` | `wellbeing/migrations/` (0002 = default categories) |
| Residence | `services/residence-service/db.sqlite3` | `residence-data:/data/db.sqlite3` | `residence/migrations/` |
| Events | `services/events-service/db.sqlite3` | `events-data:/data/db.sqlite3` | `events/migrations/` |
| Gateway | none | none | none (`DATABASES = {}`) |

The path is set by `SQLITE_PATH` (see `iqama_common.conf.sqlite_database`).

Rules applied:

* no foreign key crosses a service boundary; references to a user are plain
  integers (`owner_id`, `student_id`, `author_id`, `created_by_id`, `employer_id`, `claimant_id`, `user_id`);
* names shown in lists are snapshots taken from the JWT when the row is created;
* uniqueness and business constraints are enforced in the database where it matters
  (one registration per student and event, one application per student and offer,
  one claim per student and report, non-negative price);
* when an account is deleted, each service deletes its own rows through its internal API.

Note: business services install `django.contrib.auth` and `contenttypes` because
DRF/simplejwt import them; the corresponding tables exist in their files but stay
**empty**. Users live only in the Identity database.

## Identity

```mermaid
erDiagram
    USER {
        bigint id PK
        string email UK "login"
        string password "PBKDF2 hash"
        string first_name
        string last_name
        string role "STUDENT | ADMIN | EMPLOYER"
        string phone
        string student_number UK "nullable"
        string residence
        string room
        string company_name "employers"
        bool is_active "false = suspended"
        bool is_staff
        datetime date_joined
    }
    GROUP { int id PK  string name UK "one per role" }
    OUTSTANDING_TOKEN { bigint id PK  string jti UK  datetime expires_at }
    BLACKLISTED_TOKEN { bigint id PK  datetime blacklisted_at }
    USER }o--o{ GROUP : "member of"
    USER ||--o{ OUTSTANDING_TOKEN : issued
    OUTSTANDING_TOKEN ||--o| BLACKLISTED_TOKEN : "revoked by logout/rotation"
```

## Marketplace

```mermaid
erDiagram
    CATEGORY { bigint id PK  string name  string slug UK  string kind "ITEM | SERVICE"  bool is_active }
    LISTING {
        bigint id PK
        string listing_type "ITEM | SERVICE"
        string transaction_type "SALE | EXCHANGE (items)"
        string condition "NEW | GOOD | FAIR"
        string exchange_wish
        string service_direction "OFFER | REQUEST (services)"
        decimal budget
        string title
        text description
        decimal price ">= 0, informative"
        string contact_info
        string status "ACTIVE | CLOSED | HIDDEN"
        string moderation_reason
        bigint owner_id "-> Identity.User (id only)"
        string owner_name "snapshot"
        datetime created_at
        datetime updated_at
    }
    CATEGORY ||--o{ LISTING : classifies
```

Index: `(status, listing_type, -created_at)`.

## Jobs

```mermaid
erDiagram
    JOB_OFFER {
        bigint id PK
        string title
        string company_name
        text description
        string location
        string contract_type "PART_TIME | TEMPORARY | INTERNSHIP | FREELANCE | FULL_TIME | OTHER"
        string salary_info
        string how_to_apply
        bool accepts_applications
        date deadline
        string status "DRAFT | PENDING_REVIEW | PUBLISHED | ARCHIVED"
        string review_note
        bigint created_by_id "-> Identity.User"
        bigint employer_id "-> Identity.User, nullable"
        datetime published_at
    }
    JOB_APPLICATION {
        bigint id PK
        bigint offer_id FK
        bigint student_id "-> Identity.User"
        string student_name "snapshot"
        string student_email "snapshot"
        string contact_phone
        text message
        string status "SUBMITTED | REVIEWED | ACCEPTED | REJECTED | WITHDRAWN"
        string employer_note
    }
    JOB_OFFER ||--o{ JOB_APPLICATION : receives
```

Constraint: `UNIQUE(offer_id, student_id)`.

## Lost & found

```mermaid
erDiagram
    LOST_FOUND_REPORT {
        bigint id PK
        string report_type "LOST | FOUND"
        string title
        text description
        string category "DOCUMENTS | KEYS | ELECTRONICS | CLOTHING | BAGS | OTHER"
        date event_date "not in the future"
        string place
        string contact_info
        string status "OPEN | RESOLVED | HIDDEN"
        string moderation_reason
        bigint author_id "-> Identity.User"
        string author_name "snapshot"
        datetime resolved_at
    }
    RECOVERY_CLAIM {
        bigint id PK
        bigint report_id FK
        bigint claimant_id "-> Identity.User"
        string claimant_name
        string claimant_contact
        text message
        string status "PENDING | ACCEPTED | DECLINED"
        datetime decided_at
    }
    LOST_FOUND_REPORT ||--o{ RECOVERY_CLAIM : receives
```

Constraint: `UNIQUE(report_id, claimant_id)`. Index: `(status, report_type, category)`.

## Mental health and well-being

```mermaid
erDiagram
    RESOURCE_CATEGORY { bigint id PK  string name  string slug UK  string description  int order }
    WELLBEING_RESOURCE {
        bigint id PK
        string title
        string summary
        text content
        string url
        string resource_type "ARTICLE | VIDEO | EXERCISE | LINK"
        bigint category_id FK
        string status "DRAFT | PUBLISHED | ARCHIVED"
        bigint created_by_id "-> Identity.User"
        datetime published_at
    }
    PEER_SUPPORTER { bigint id PK  bigint user_id UK "-> Identity.User"  string display_name  string bio  string topics  bool is_available }
    SUPPORT_REQUEST {
        bigint id PK
        bigint student_id "-> Identity.User"
        string student_name "hidden from supporter if anonymous"
        bool is_anonymous
        string topic
        text message
        string status "OPEN | ASSIGNED | CLOSED"
        bigint supporter_id FK "nullable"
        datetime closed_at
    }
    SUPPORT_MESSAGE { bigint id PK  bigint request_id FK  bigint author_id  string author_role "STUDENT | SUPPORTER"  text body }
    RESOURCE_CATEGORY ||--o{ WELLBEING_RESOURCE : groups
    PEER_SUPPORTER |o--o{ SUPPORT_REQUEST : handles
    SUPPORT_REQUEST ||--o{ SUPPORT_MESSAGE : contains
```

Confidentiality is enforced in the queryset: a request is visible only to its
student, to its assigned supporter and (while unassigned) to available
supporters, anonymised. Administrators get counts only.

## Residence

```mermaid
erDiagram
    RESIDENCE_REQUEST {
        bigint id PK
        string reference UK "RES-YYYY-NNNNN"
        string request_type "MAINTENANCE | COMPLAINT | ADMINISTRATIVE"
        string category
        string area "ROOM | SHARED"
        string residence
        string block
        string room
        string title
        text description
        string status "NEW | IN_PROGRESS | RESOLVED | REJECTED"
        bigint student_id "-> Identity.User"
        string student_name
        string student_email
    }
    REQUEST_STATUS_HISTORY {
        bigint id PK
        bigint request_id FK
        string old_status
        string new_status
        bigint changed_by_id
        string changed_by_role
        text comment
        datetime changed_at
    }
    RESIDENCE_REQUEST ||--|{ REQUEST_STATUS_HISTORY : "history (first line = NEW)"
```

Allowed transitions: `NEW → IN_PROGRESS | REJECTED`, `IN_PROGRESS → RESOLVED | REJECTED`; final states cannot change; rejecting requires a comment.

## Events

```mermaid
erDiagram
    EVENT {
        bigint id PK
        string title
        text description
        string place
        string category "CULTURAL | SPORT | ACADEMIC | SOCIAL | WORKSHOP | COMPETITION | OTHER"
        string organizer
        datetime start_at
        datetime end_at "> start_at"
        int capacity "nullable = unlimited"
        string status "DRAFT | PUBLISHED | CANCELLED"
        string cancel_reason
        bigint created_by_id
    }
    EVENT_REGISTRATION {
        bigint id PK
        bigint event_id FK
        bigint student_id "-> Identity.User"
        string student_name
        string student_email
        string status "REGISTERED | CANCELLED"
        datetime registered_at
        datetime cancelled_at
    }
    EVENT ||--o{ EVENT_REGISTRATION : "composition"
```

Constraint: `UNIQUE(event_id, student_id)` (FP7). Re-registering after a cancellation reactivates the same row.

## Registry

```mermaid
erDiagram
    SERVICE_INSTANCE {
        bigint id PK
        string service_name
        string instance_id UK
        string host
        int port
        string base_url
        string health_url
        json metadata
        string status "UP | DOWN"
        int consecutive_failures
        datetime last_heartbeat
        datetime last_check
    }
```

## Commands

```bash
python scripts/iqamactl.py migrate          # every service migrates its own file
cd services/events-service && python manage.py migrate   # one service only
python scripts/iqamactl.py seed             # demo accounts in the Identity DB
```
