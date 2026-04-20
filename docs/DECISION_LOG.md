# Decision Log

This file records every architectural and design decision made during the project.
Entries are added as open questions (see QUESTIONS.md) are resolved.
Never delete rows — supersede them with a new entry if a decision changes.

**Status key:** `DECIDED` — active decision · `DEFERRED` — explicitly out of scope for V1

---

| # | Date | Question | Decision | Rationale | Alternatives Rejected |
|---|------|----------|----------|-----------|-----------------------|
| 1 | 2026-04-20 | Q1.1 — Who are the users? | Individual consumers, self-serve | Simplest user model; avoids B2B complexity, multi-tenancy, and provisioning flows | Enterprise employees, internal staff, API clients |
| 2 | 2026-04-20 | Q1.2 — How do users get accounts? | Self-serve email + password signup | No external dependencies; buildable in under an hour; no invite or provisioning flow needed | Invite-only, admin-provisioned, SSO federation |
| 3 | 2026-04-20 | Q1.3 — More than two roles? | Two roles only: `user` and `admin` (boolean flag on user record) | Flat roles are trivially implementable; RBAC adds no value at this scale | Read-only viewer, org admin, super-admin hierarchy |
| 4 | 2026-04-20 | Q1.4 — Multi-tenant? | No — single tenant, all users in one namespace | No B2B requirement; multi-tenancy would multiply schema complexity for zero gain | Org-scoped data isolation |
| 5 | 2026-04-20 | Q1.5 — What does admin access add? | Read-only view of all users, alerts, and notification log | Provides oversight without write-permission complexity | Full CRUD on other users' data |
| 6 | 2026-04-20 | Q1.6 — Credentials: this system or IdP? | This system — email + password + bcrypt + DB session tokens | Zero external dependencies; acceptable for prototype scale | Auth0, Okta, Google OAuth |
| 7 | 2026-04-20 | Q2.1 — What exactly is an alert? | Named keyword rule matching event title/description | Simplest possible rule model; no query language needed | Saved search with filters, category subscription, ML classification |
| 8 | 2026-04-20 | Q2.2 — What can an alert match on? | Keywords against event title and description only | Bounded scope; no external reference data needed | Geography, source, severity, asset symbol, Boolean combinations |
| 9 | 2026-04-20 | Q2.3 — Who defines "important"? | Inclusion in the news feed = important; user narrows by keyword | Delegates editorial judgement to the source; avoids building a severity layer | Editorial team classification, ML scoring, user-defined thresholds |
| 10 | 2026-04-20 | Q2.4 — Alerts per user limit? | Max 10 active alerts per user, enforced at API layer | Prevents abuse; simple integer check; covers all realistic user needs | Unlimited, tiered by plan |
| 11 | 2026-04-20 | Q2.5 — Personal or shareable? | Strictly personal | Eliminates visibility and ownership complexity entirely | Org-shared alerts, public alert templates |
| 12 | 2026-04-20 | Q2.6 — Alert lifecycle? | Two states: active and deleted (hard delete) | Simplest possible state machine | Pause, expiry date, soft delete, archive |
| 13 | 2026-04-20 | Q2.7 — Deduplication required? | Yes — `notifications_sent(user_id, event_id)` prevents duplicate sends | Without dedup a single breaking story would spam every matching user | No dedup, digest-based dedup |
| 14 | 2026-04-20 | Q2.8 — Acceptable notification latency? | Within 5 minutes (polling interval as floor) | Aligns with polling; streaming infrastructure not justified for a prototype | Real-time (<10s) streaming, hourly batch |
| 15 | 2026-04-20 | Q2.9 — Example categories exhaustive or illustrative? | Illustrative — open-ended keyword matching, no hardcoded categories | Hardcoded categories create maintenance burden and limit user expression | Fixed category taxonomy |
| 16 | 2026-04-20 | Q3.1 — Data source? | NewsAPI.org free tier | Free, well-documented, covers general breaking news; no paid contract needed | Bloomberg (paid), USGS (disaster-only), custom scraping |
| 17 | 2026-04-20 | Q3.2 — Store events or query on demand? | Store lightweight event record in DB after each poll | Enables deduplication; decouples matching from API availability; one API call per cycle regardless of alert count | On-demand query per alert (multiplies API calls with alert count) |
| 18 | 2026-04-20 | Q3.3 — Polling or push? | Poll every 5 minutes via APScheduler background job | NewsAPI does not offer push; polling is simple and meets the 5-minute latency target | Webhook ingestion (source does not support it) |
| 19 | 2026-04-20 | Q3.4 — How is a market movement defined? | DEFERRED — financial data requires paid APIs and domain-specific threshold logic | — | — |
| 20 | 2026-04-20 | Q3.5 — Licensing constraints on data sources? | NewsAPI free tier is non-commercial; acceptable for prototype; send headline + URL only, no raw article body | Avoids redistribution violations; commercial deployment requires paid plan | Ignoring licensing (unacceptable risk) |
| 21 | 2026-04-20 | Q3.6 — Historical event data in scope? | DEFERRED — real-time forward-only for V1 | — | — |
| 22 | 2026-04-20 | Q4.1 — How does email sending work? | SendGrid HTTP API, free tier (100 emails/day) | No SMTP infrastructure to manage; free at prototype volume; well-documented | AWS SES (requires AWS account setup), Postmark, self-hosted SMTP |
| 23 | 2026-04-20 | Q4.2 — What is in an email notification? | Subject: `[Alert: {name}] {title}`; Body: title, 200-char description, URL, footer note; plain text only | Plain text is simpler and more reliably delivered than HTML; content is sufficient to act on | HTML template, full article body |
| 24 | 2026-04-20 | Q4.3 — How does Slack integration work? | Per-user incoming webhook URL pasted in account settings | Zero OAuth complexity; no Slack app registration needed; user controls destination | Per-user OAuth Slack app install |
| 25 | 2026-04-20 | Q4.4 — Slack destination? | Wherever the user's webhook routes — fully user-controlled in Slack | No system-side configuration needed; user creates the webhook in Slack and picks the channel | System-managed channel selection |
| 26 | 2026-04-20 | Q4.5 — "Extensible channels" technically? | Abstract `Notifier` base class with `send(user, alert, event)`; Email and Slack as two concrete implementations | Clean interface with near-zero overhead; adding a channel = one new class | Public plugin API, webhook abstraction layer, dynamic class loading |
| 27 | 2026-04-20 | Q4.6 — Frequency limits or digests? | Per-alert 1-hour cooldown via `last_notified_at` timestamp on the alert record | Prevents floods without building a digest system; simple timestamp comparison | No limits, daily digest mode |
| 28 | 2026-04-20 | Q4.7 — Delivery failure handling? | Log failure; retry once after 60 seconds; mark `failed` if retry also fails | Covers transient failures without a full retry queue; failures visible in admin log | Silent ignore, immediate channel disable, dead-letter queue |
| 29 | 2026-04-20 | Q5.1 — What is an admin and how granted? | `is_admin` boolean on User; `ADMIN_EMAIL` env var promotes that user on first login; subsequent admins via CLI command | No chicken-and-egg problem; no in-app admin UI needed to create the first admin | In-app admin promotion UI, separate admin user table |
| 30 | 2026-04-20 | Q5.2 — What does admin view show? | Single page: (1) Users table, (2) Alerts table, (3) last-100 notification log entries | Single page is buildable in hours; covers all observability needs in the brief | Health dashboards, system metrics, real-time feeds |
| 31 | 2026-04-20 | Q5.3 — Can admins modify other users' alerts? | Read-only — admins observe, cannot mutate | Eliminates write-permission complexity and audit requirements for admin actions | Full CRUD admin access |
| 32 | 2026-04-20 | Q5.4 — Can admins configure the system? | No — all config via environment variables only | No in-app config surface to build or secure | In-app config UI with live reload |
| 33 | 2026-04-20 | Q5.5 — Audit log required? | DEFERRED — no compliance requirement identified for V1 | — | — |
| 34 | 2026-04-20 | Q5.6 — Admin view needs delivery status? | Yes — included in notification log section (status: sent / failed per row) | Already covered by Q5.2 decision; no additional work required | Separate delivery dashboard |
| 35 | 2026-04-20 | Q6.1 — How many users expected? | Fewer than 100 for this build | Single-server architecture sufficient; no scaling infrastructure needed | Thousands or millions requiring queues and horizontal scaling |
| 36 | 2026-04-20 | Q6.2 — Alerts per user volume? | Max 10 per user; ~1,000 system-wide ceiling | Single polling job handles 1,000 alert evaluations every 5 minutes comfortably | Unlimited alerts requiring per-user worker pools |
| 37 | 2026-04-20 | Q6.3 — Delivery reliability SLA? | Best-effort with one retry; no SLA commitment | No enterprise reliability requirement identified; failures are logged | Guaranteed delivery with dead-letter queue and SLA |
| 38 | 2026-04-20 | Q6.4 — Compliance requirements? | DEFERRED — no compliance requirements for a prototype | — | — |
| 39 | 2026-04-20 | Q6.5 — Cost constraints? | Free tiers only: NewsAPI, SendGrid, Fly.io/Railway | Zero spend; all chosen services have usable free tiers at prototype volume | Paid tiers (not justified at this scale) |
| 40 | 2026-04-20 | Q6.6 — Required uptime? | Best-effort; single instance; no HA | Prototype does not require SLA; HA adds unjustified infrastructure complexity | 99.9%+ requiring load balancing and failover |
| 41 | 2026-04-20 | Q7.1 — Where is this deployed? | Fly.io free tier (Railway as fallback); managed PostgreSQL add-on | Simple deploy from Docker image; free; minimal ops overhead | AWS/GCP (overkill), on-prem (no infrastructure available) |
| 42 | 2026-04-20 | Q7.2 — Existing platform to integrate with? | No — greenfield standalone service | No constraints; full freedom over stack and structure | Existing auth/API gateway integration |
| 43 | 2026-04-20 | Q7.3 — Environments required? | Local dev and production only; no staging | Docker Compose parity between local and prod is sufficient; staging adds no value at this scale | Dev + staging + prod pipeline |
| 44 | 2026-04-20 | Q7.4 — Who operates after launch? | The builder; no dedicated ops team | Operational tooling scoped accordingly: platform crash alerts + admin notification log | Dedicated SRE team, on-call rotation |
| 45 | 2026-04-20 | Q7.5 — Required tech stack? | Python 3.12, FastAPI, SQLAlchemy + Alembic, PostgreSQL, APScheduler, Jinja2, Docker | Well-known stack; FastAPI is fast to build with; APScheduler avoids a separate worker service; Alembic handles migrations cleanly | Node.js, Go, Ruby (no requirement stated; Python is the pragmatic choice) |

---

## How to use this log

1. When a decision changes, add a new row with a note referencing the superseded row number. Do not delete rows.
2. For decisions with significant architectural consequence, create a full ADR in `/docs/decisions/`.
3. DEFERRED items are reviewed when V1 is complete or when a concrete requirement drives them back onto the scope.
