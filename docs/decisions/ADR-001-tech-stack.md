# ADR-001 — Tech Stack Selection

**Date:** 2026-04-20
**Status:** Accepted
**Decided in:** DECISION_LOG.md row 45 (Q7.5)

---

## Context

The project is a greenfield standalone service with no existing codebase or platform
constraints. The build window is short. The scale target is fewer than 100 users.
The team is the builder/developer. Cost must be zero (free tiers only).

The tech stack choice is unconstrained by external requirements but must satisfy:
- Deployable as a single Docker container
- Supports an embedded background scheduler (avoids a separate worker process)
- Provides a web framework fast enough to build CRUD routes and HTML admin views
  without scaffolding overhead
- Mature ORM with migration support
- Free-tier hosting compatibility

---

## Decision

**Python 3.12 · FastAPI · SQLAlchemy + Alembic · PostgreSQL · APScheduler · Jinja2 · Docker**

| Component | Choice | Role |
|-----------|--------|------|
| Language | Python 3.12 | Application language |
| Web framework | FastAPI | HTTP routing, request validation via Pydantic, OpenAPI docs for free |
| ORM | SQLAlchemy (async) | Database access |
| Migrations | Alembic | Schema versioning |
| Database | PostgreSQL | Primary data store; TEXT[] arrays used for keywords and channels |
| Background jobs | APScheduler | In-process scheduler for the 5-minute polling job |
| Templating | Jinja2 | Server-rendered HTML for the admin view |
| Container | Docker + Compose | Parity between local dev and production |

---

## Rationale

**Python** is the pragmatic choice for a rapid solo build: large standard library,
bcrypt/httpx/pydantic all available as first-class packages.

**FastAPI** over Flask/Django: built-in Pydantic validation means request schemas are
enforced without writing validators; auto-generated OpenAPI docs are free; async
support aligns with SQLAlchemy async sessions.

**APScheduler** over Celery/RQ: runs inside the same process, requires no Redis broker,
no separate worker dyno. At fewer than 100 users and a 5-minute polling interval the
in-process overhead is negligible. Saves a second container and eliminates a queue
dependency.

**PostgreSQL TEXT[] arrays** for `keywords` and `channels`: avoids a join table for
a simple list with no per-item metadata. Supported natively by SQLAlchemy.

**Alembic** is the standard SQLAlchemy migration companion; its auto-generate feature
produces migration scripts from model changes with minimal manual work.

---

## Alternatives Rejected

| Alternative | Reason rejected |
|-------------|----------------|
| Node.js / TypeScript | No stated requirement; Python is faster to build for this profile |
| Go | Verbose for CRUD-heavy apps; ORM ecosystem less mature |
| Django | More opinionated than needed; DRF adds serializer boilerplate for a small API |
| Redis + Celery | Requires a broker container; overkill for one background job at this scale |
| SQLite | Fly.io persistent volumes add complexity; managed Postgres is simpler at this hosting target |
| MongoDB | No document-model advantage here; relational constraints are valuable for FK integrity |

---

## Consequences

- All contributors must be comfortable with Python async and SQLAlchemy 2.x async patterns.
- If scale grows beyond ~100 concurrent users, APScheduler's in-process model should
  be revisited in favour of a dedicated worker (Celery or ARQ).
- PostgreSQL TEXT[] is not portable to MySQL/SQLite — acceptable given the PostgreSQL-only deployment target.
