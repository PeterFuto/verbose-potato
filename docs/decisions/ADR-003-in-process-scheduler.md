# ADR-003 — In-Process Scheduler vs. Dedicated Worker

**Date:** 2026-04-20
**Status:** Accepted
**Decided in:** DECISION_LOG.md row 18 (Q3.3) and row 45 (Q7.5)

---

## Context

The system requires a background job that polls NewsAPI every 5 minutes, processes
new events, matches them against all active alerts, and dispatches notifications.
This job must run continuously alongside the web server.

Two architectural approaches were evaluated:

**Option A — In-process scheduler (APScheduler)**
The background job runs inside the FastAPI process using APScheduler. Both the web
server and the job share the same database session factory and application config.
Deployed as a single container.

**Option B — Dedicated worker process (Celery + Redis)**
The polling job runs as a separate worker process. A Redis broker coordinates task
queuing. Deployed as two containers (web + worker) with a Redis sidecar.

---

## Decision

**Option A: APScheduler running in-process alongside FastAPI.**

APScheduler is started during `lifespan` (FastAPI startup hook) and shares the app's
SQLAlchemy `async_sessionmaker`. The scheduler is configured with an `AsyncIOScheduler`
so it operates on the same event loop as FastAPI.

```python
# startup pseudocode
scheduler = AsyncIOScheduler()
scheduler.add_job(polling_cycle, "interval", seconds=POLL_INTERVAL_SECONDS)
scheduler.start()
```

The polling cycle (`polling_cycle`) is a single async function that:
1. Calls NewsPoller
2. Calls AlertMatcher
3. Dispatches via Notifier

---

## Rationale

**Scale fit:** The job runs once every 5 minutes. It makes one HTTP request to NewsAPI,
inserts at most ~100 rows, and evaluates at most ~1,000 alerts. Total runtime per cycle:
well under 10 seconds. There is no queue, no fan-out, no burst traffic.

**Deployment simplicity:** Option A is one container. Option B is three containers
(web, worker, Redis). Fly.io free tier allocates one machine. Adding a Redis sidecar
and a separate worker either requires a paid plan or splits the process manually —
neither is justified at this scale.

**Operational complexity:** With Option B, a failure in the broker or worker is
invisible to the web server. With Option A, APScheduler logs job failures directly
to the application log. For a single-operator deployment, this is simpler to reason about.

**Upgrade path:** If the system grows beyond the in-process model (e.g. 10,000 users,
multiple workers needed), APScheduler can be replaced with ARQ or Celery by extracting
the `polling_cycle` function with no changes to its internal logic. The interface is
already clean.

---

## Alternatives Rejected

| Alternative | Reason rejected |
|-------------|----------------|
| Celery + Redis | Two extra services; overkill for one job running every 5 minutes at <100 users |
| ARQ (async Redis Queue) | Same broker dependency as Celery; no advantage over APScheduler at this scale |
| External cron (platform-level) | Fly.io cron triggers an HTTP endpoint — requires building a protected `/poll` endpoint and managing cron config separately; more moving parts than in-process |
| Separate Python script on a cron schedule | No shared process context; requires its own DB connection pool; harder to deploy and monitor |

---

## Consequences

- The APScheduler job and FastAPI share the same process. A crash in the job (unhandled
  exception) will be caught by APScheduler's job executor and logged, but will not
  crash the web server. However, a crash in the main event loop (e.g. OOM) kills both.
- The polling job must be idempotent: re-running it should not produce duplicate events
  or duplicate notifications. This is guaranteed by the `UNIQUE` constraint on
  `events.source_id` and the `UNIQUE` constraint on `notifications_sent(alert_id,
  event_id, channel)`.
- Job execution is not distributed. If horizontal scaling is ever introduced, each
  instance would run its own polling job, causing duplicate ingestion. At that point,
  a dedicated worker with a queue is the right migration path.
