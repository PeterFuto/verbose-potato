# Data Model

All tables use PostgreSQL. UUIDs as primary keys. Timestamps are `TIMESTAMPTZ` (UTC).
Schema managed by Alembic migrations.

---

## Entity Relationship Summary

```
users ──< sessions
users ──< alerts ──< notifications_sent >── events
users ──< notifications_sent
```

---

## Table: `users`

The central identity record. Stores credentials, admin flag, and Slack webhook URL
(the only per-user channel config needed — email uses the account email directly).

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | UUID | PK, DEFAULT gen_random_uuid() | |
| `email` | VARCHAR(255) | NOT NULL, UNIQUE | Doubles as the email notification destination |
| `password_hash` | VARCHAR(255) | NOT NULL | bcrypt hash |
| `is_admin` | BOOLEAN | NOT NULL, DEFAULT false | Promoted via ADMIN_EMAIL env var or CLI command |
| `slack_webhook_url` | TEXT | NULLABLE | Incoming webhook URL pasted by user; NULL = Slack not configured |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() | |

**Indexes:** `email` (unique index, used for login lookup)

---

## Table: `sessions`

One row per active login session. Token is a random UUID. Expires after 30 days.

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | UUID | PK, DEFAULT gen_random_uuid() | |
| `user_id` | UUID | NOT NULL, FK → users.id ON DELETE CASCADE | |
| `token` | VARCHAR(255) | NOT NULL, UNIQUE | Random UUID, sent as Bearer token |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() | |
| `expires_at` | TIMESTAMPTZ | NOT NULL | now() + 30 days at creation |

**Indexes:** `token` (unique index, used on every authenticated request)

---

## Table: `alerts`

A user's keyword-match notification rule. Channels and keywords stored as PostgreSQL
TEXT arrays.

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | UUID | PK, DEFAULT gen_random_uuid() | |
| `user_id` | UUID | NOT NULL, FK → users.id ON DELETE CASCADE | |
| `name` | VARCHAR(255) | NOT NULL | Display name chosen by the user |
| `keywords` | TEXT[] | NOT NULL | e.g. `{"earthquake","tsunami"}` — case-insensitive at match time |
| `channels` | TEXT[] | NOT NULL | Subset of `{"email","slack"}` — must be non-empty |
| `last_notified_at` | TIMESTAMPTZ | NULLABLE | Updated each time a notification is dispatched; used for 1-hour cooldown |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() | |

**Constraints:**
- Application enforces max 10 alerts per user before INSERT (no DB-level check needed)
- `channels` must contain at least one valid value — validated at API layer

**Indexes:** `(user_id)` — for listing a user's alerts and enforcing the 10-alert cap

---

## Table: `events`

Stores news events ingested from NewsAPI. Acts as the canonical event store for
matching and deduplication. Only the fields needed for matching and notification
content are stored.

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | UUID | PK, DEFAULT gen_random_uuid() | Internal ID |
| `source_id` | VARCHAR(255) | NOT NULL, UNIQUE | NewsAPI article ID — prevents duplicate ingestion |
| `title` | TEXT | NOT NULL | Matched against alert keywords |
| `description` | TEXT | NULLABLE | Also matched against alert keywords |
| `url` | TEXT | NOT NULL | Included in notification body |
| `source_name` | VARCHAR(255) | NULLABLE | e.g. "BBC News" |
| `published_at` | TIMESTAMPTZ | NOT NULL | As reported by NewsAPI |
| `fetched_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() | When this system ingested the event |

**Indexes:** `source_id` (unique index, used on every ingest to check for duplicates)

---

## Table: `notifications_sent`

Records every notification dispatch attempt. Serves two purposes:
1. **Deduplication** — prevents re-notifying the same (alert, event, channel) combination.
2. **Audit / admin view** — admin can see delivery history and failure status.

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | UUID | PK, DEFAULT gen_random_uuid() | |
| `user_id` | UUID | NOT NULL, FK → users.id ON DELETE CASCADE | Denormalised from alert for easier admin queries |
| `alert_id` | UUID | NOT NULL, FK → alerts.id ON DELETE CASCADE | |
| `event_id` | UUID | NOT NULL, FK → events.id ON DELETE RESTRICT | |
| `channel` | VARCHAR(20) | NOT NULL | `'email'` or `'slack'` |
| `status` | VARCHAR(20) | NOT NULL | `'sent'`, `'retry_pending'`, `'failed'` |
| `error_message` | TEXT | NULLABLE | Populated on failure |
| `sent_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() | |

**Constraints:**
- UNIQUE `(alert_id, event_id, channel)` — core deduplication constraint

**Indexes:**
- Unique index on `(alert_id, event_id, channel)` — checked before every dispatch
- `(user_id, sent_at DESC)` — used by admin view to fetch last 100 rows efficiently

---

## Status State Machine

### `notifications_sent.status`

```
                    ┌─────────────────┐
   dispatch attempt │  retry_pending  │
  ─────────────────►│                 │
                    └────────┬────────┘
                             │ retry fires after 60s
                ┌────────────┴────────────┐
                │                         │
                ▼                         ▼
           ┌─────────┐              ┌──────────┐
           │  sent   │              │  failed  │
           └─────────┘              └──────────┘
           (terminal)               (terminal)
```

First attempt success → INSERT with `status='sent'` directly (skip `retry_pending`).

---

## Migration Strategy

- All schema changes managed via Alembic versioned migrations in `alembic/versions/`.
- `alembic upgrade head` runs automatically on container startup before the app serves traffic.
- No raw SQL outside of migration files and SQLAlchemy model definitions.
