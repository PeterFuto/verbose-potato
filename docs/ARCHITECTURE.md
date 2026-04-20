# System Architecture

Derived entirely from locked decisions in DECISION_LOG.md. No decision is made here
that is not already recorded there.

---

## Overview

A single-process web application that polls a news API on a recurring schedule,
matches incoming events against user-defined keyword alerts, and dispatches
notifications to email and/or Slack. An admin view provides read-only system
observability.

---

## Component Diagram

```
┌──────────────────────────────────────────────────────────┐
│                     Single Process                        │
│                                                          │
│   ┌──────────────────────┐   ┌────────────────────────┐  │
│   │     FastAPI App       │   │   APScheduler Job      │  │
│   │                      │   │   (every 5 minutes)    │  │
│   │  POST /api/auth/*    │   │                        │  │
│   │  GET  /api/alerts    │   │  1. Poll NewsAPI        │  │
│   │  POST /api/alerts    │   │  2. Upsert new events   │  │
│   │  DEL  /api/alerts/:id│   │  3. Run AlertMatcher    │  │
│   │  GET  /api/settings  │   │  4. Dispatch via        │  │
│   │  PATCH/api/settings  │   │     Notifier interface  │  │
│   │  GET  /admin  (HTML) │   │                        │  │
│   └──────────┬───────────┘   └───────────┬────────────┘  │
│              │                           │               │
│              └─────────────┬─────────────┘               │
│                            │                             │
│                    ┌───────▼────────┐                    │
│                    │   PostgreSQL   │                    │
│                    │  (SQLAlchemy)  │                    │
│                    └───────────────┘                    │
└──────────────────────────────────────────────────────────┘
                  │                       │
          ┌───────▼───────┐       ┌───────▼───────┐
          │   SendGrid    │       │  Slack Webhook │
          │  (email send) │       │  (HTTP POST)   │
          └───────────────┘       └───────────────┘
```

---

## Components

### FastAPI App
Handles all HTTP traffic. Two route groups:

- **`/api/*`** — JSON REST API. Requires session token in `Authorization: Bearer` header
  (except `/api/auth/register` and `/api/auth/login`).
- **`/admin`** — Server-rendered HTML via Jinja2. Requires admin session. Read-only.

### APScheduler Background Job
Runs inside the same process as FastAPI, started at application startup. Fires every
5 minutes. Executes the polling cycle (see below). Shares the SQLAlchemy database session.

### NewsPoller
Called by the scheduler job. Fetches the latest headlines from NewsAPI. Inserts any
events not already in the `events` table (deduped by `source_id`). Returns the list
of newly inserted event IDs for the matcher to process.

### AlertMatcher
Receives new event IDs from NewsPoller. For each new event, loads all active alerts
and checks whether any keyword in the alert appears in the event title or description
(case-insensitive substring match). For each match, applies two guards before
dispatching:

1. **Dedup guard** — has a notification already been sent for this `(alert_id, event_id,
   channel)` combination? If yes, skip.
2. **Cooldown guard** — has this alert fired for this user within the last 60 minutes
   (`last_notified_at`)? If yes, skip.

If both guards pass, calls `Notifier.send()` for each configured channel.

### Notifier Interface
Abstract base class with one method: `send(user, alert, event) -> bool`.

| Implementation | Transport |
|----------------|-----------|
| `EmailNotifier` | SendGrid HTTP API — sends plain-text email to `user.email` |
| `SlackNotifier` | HTTP POST to `user.slack_webhook_url` with JSON payload |

Adding a new channel requires implementing this interface and registering the
implementation against a channel name string. No other code changes needed.

On success: writes a `notifications_sent` row with `status='sent'`, updates
`alert.last_notified_at`.

On failure: writes `status='retry_pending'`. A follow-up retry fires after 60 seconds.
If the retry also fails, status becomes `'failed'`. No further action.

### Admin View
A single Jinja2-rendered HTML page at `/admin`. No JavaScript framework. Three
read-only tables: Users, Alerts, and the last 100 Notification Log rows. Accessible
only to users with `is_admin = true`.

---

## Polling Cycle (Data Flow)

```
Scheduler fires
      │
      ▼
NewsPoller.fetch()
  → GET newsapi.org/v2/top-headlines
  → for each article:
      if events.source_id not exists → INSERT event
  → return [new_event_ids]
      │
      ▼
AlertMatcher.run(new_event_ids)
  → load all active alerts
  → for each (event, alert) pair:
      if keyword match:
        for each channel in alert.channels:
          if no notifications_sent row exists (alert_id, event_id, channel):
            if alert.last_notified_at is None OR > 60 min ago:
              Notifier.send(user, alert, event)
              → success: INSERT notifications_sent(status='sent')
                         UPDATE alert.last_notified_at = now()
              → failure: INSERT notifications_sent(status='retry_pending')
                         schedule retry in 60s
```

---

## Auth Flow

1. User registers via `POST /api/auth/register` → password hashed with bcrypt → user row inserted.
2. User logs in via `POST /api/auth/login` → password verified → session token (UUID)
   generated → session row inserted with `expires_at = now() + 30 days`.
3. All protected endpoints read `Authorization: Bearer <token>` → look up session →
   attach user to request context.
4. `ADMIN_EMAIL` env var: on first successful login by a user whose email matches this
   value, `is_admin` is set to `true` if not already set.

> **Dashboard UI note:** The frontend stores the session token in `sessionStorage`.
> This is intentional for prototype simplicity. Known tradeoff: `sessionStorage` is
> readable by any JavaScript executing on the page, so an XSS vulnerability would expose
> the token. Acceptable for V1; production hardening would use HttpOnly cookies.

---

## Deployment

```
Local:
  docker compose up
  → app container (FastAPI + APScheduler)
  → postgres container

Production (Fly.io):
  fly deploy
  → single machine running the Docker image
  → Fly Postgres managed add-on
  → env vars set via: fly secrets set KEY=value
```

Environment variables required at runtime:

| Variable | Purpose |
|----------|---------|
| `DATABASE_URL` | PostgreSQL connection string |
| `NEWSAPI_KEY` | NewsAPI.org API key |
| `SENDGRID_API_KEY` | SendGrid API key for email dispatch |
| `EMAIL_FROM` | Sender address for outbound email |
| `SECRET_KEY` | Used for session token signing (if applicable) |
| `ADMIN_EMAIL` | Email address to auto-promote to admin on first login |
| `POLL_INTERVAL_SECONDS` | Default: 300 (5 minutes) |

---

## What is explicitly out of scope for V1

- Market data and disaster-specific feeds (Q3.4, deferred)
- Historical event querying (Q3.6, deferred)
- Audit log (Q5.5, deferred)
- Compliance/GDPR controls (Q6.4, deferred)
- Staging environment
- Horizontal scaling / HA
- Slack OAuth (per-user webhook URL only)
- Digest or batch notification modes
