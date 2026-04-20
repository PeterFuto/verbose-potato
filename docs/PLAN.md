# Plan of Attack

Produced at the end of Entry 001 (requirements discovery), before any architecture or
implementation was started. This document defines what the brief actually requires, how
the work will be sequenced, and what is explicitly out of scope for V1.

---

## What the brief actually requires

The brief says "users can set up alerts" and "get notified when something important
happens." Taken literally, this requires four things not fully spelled out:

1. **A user identity system** — the brief implies personal alerts, which implies accounts.
2. **A definition of "something important"** — the brief gives examples but delegates the
   definition. We need a data source and a rule model.
3. **A notification dispatch system** — email and Slack named explicitly; extensibility
   required.
4. **An admin view** — purpose unstated; interpreted as system observability (read-only
   view of users, alerts, notification log).

The brief also includes one structural constraint: "flexible enough that we can add more
channels later." This means the channel dispatch layer needs an interface, not a
hardcoded branch.

---

## Deliverables

| # | Deliverable | Why it's required |
|---|-------------|-------------------|
| 1 | Decision log (all ambiguities resolved) | Can't build without closing the open questions |
| 2 | Data model | Schema drives everything downstream |
| 3 | API contract | Contract-first prevents drift between layers |
| 4 | Architecture overview | Documents component connections before code is written |
| 5 | Working REST API (auth + alerts + settings) | Core brief requirement |
| 6 | Background poller + alert matcher | Without this there are no notifications |
| 7 | Email + Slack notifiers with abstract interface | "Email and Slack, extensible" requirement |
| 8 | Admin view (read-only) | Explicit brief requirement |
| 9 | Alembic migration | Schema must be reproducibly deployable |
| 10 | Docker Compose stack | Local runnable deliverable |
| 11 | Smoke test run | Evidence the system actually works |
| 12 | Prompt history + this document | Process documentation required by evaluation |

---

## Ordering rationale

**Decisions before architecture.** If architecture is written before closing the
ambiguities, assumptions get embedded silently. The decision log forces those assumptions
to be explicit, numbered, and auditable. Errors caught here cost minutes. Errors caught
after the schema is written cost hours.

**Architecture before code.** The schema and API contract are written before any
implementation. This gives the code a verifiable target — every endpoint and column has
a spec to check against. The scaffold and routers can then be validated against the docs,
not guessed.

**Scaffold before routers.** Getting the module structure right first means router
implementation is filling in stubs against a defined interface, not making structural
decisions mid-build.

**Migration by hand.** Alembic autogenerate requires a running database and compares
against live model metadata — fragile in a fresh environment. Writing by hand and
cross-checking against `DATA_MODEL.md` is more rigorous and produces a migration that is
auditable line by line.

**Smoke test before UI.** The JSON API is tested in isolation before adding a rendering
layer. Bugs are easier to locate when the surface is smaller.

---

## Risks identified up front

| Risk | Mitigation |
|------|-----------|
| NewsAPI free tier: 100 calls/day; 5-min polling = 288 calls/day | Use developer plan (free with registration, 500/day). Flag in ADR-005. |
| "Extensible channels" could mean runtime plugin loading | Interpret as "adding a channel = adding a class." No dynamic loading needed. Document in ADR-002. |
| "Market movements" requires a paid financial data API | Explicitly defer. Not buildable at zero cost without a domain-specific data source. |
| Slack OAuth vs webhook URL | Per-user webhook avoids app registration complexity entirely. Document as rejected alternative. |
| N+1 query in alert matcher (all alerts × all events) | Pre-batch-load users before the match loop. Verify in scaffold review. |
| "What is important?" is subjective | Delegate to the data source (inclusion in the news feed = important); user narrows by keyword. |

---

## 24-hour scope boundary

**In scope:**
- Email + password authentication
- Keyword-based alerts (title + description substring match)
- Email (SendGrid) and Slack (incoming webhook) notifications
- Abstract `Notifier` interface for channel extensibility
- Admin read-only view (users, alerts, notification log)
- PostgreSQL + Alembic migrations
- Docker Compose local deployment

**Explicitly deferred:**
- Market data feeds (Q3.4) — requires paid API
- Historical event queries (Q3.6) — no business driver stated
- Audit logging (Q5.5) — no compliance requirement identified
- Compliance/GDPR controls (Q6.4) — prototype only
- Password reset
- Slack OAuth (per-user webhook is sufficient)
- Horizontal scaling / high availability
- Digest or batched notification modes
