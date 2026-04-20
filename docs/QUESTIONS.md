# Open Questions

All questions surfaced during requirements discovery. Status updated as decisions are made.

**Legend:** `DECIDED` — answered and logged in DECISION_LOG.md · `DEFERRED` — explicitly out of scope for V1

---

## Domain 1 — Users & Auth

### Q1.1 — Who are the users?
**Question:** Who are "users"? Consumers signing up themselves, enterprise employees, internal staff, or API clients?
**Why it blocks:** Determines the auth mechanism (OAuth, SSO, API keys, email/password), data privacy obligations, and whether multi-tenancy is needed.
**Status:** DECIDED
**Answer:** Individual consumers who sign up themselves. No enterprise, B2B, or API-client model.

---

### Q1.2 — How do users get accounts?
**Question:** How do users get accounts? Self-serve signup, invite-only, admin-provisioned, or SSO federation?
**Why it blocks:** Blocks the entire onboarding flow and whether a registration surface needs to be built at all.
**Status:** DECIDED
**Answer:** Self-serve signup with email and password. No invite flow, no SSO, no admin provisioning.

---

### Q1.3 — Are there more than two roles?
**Question:** Is there more than one user role? The brief implies "user" and "admin" — are there others (e.g. read-only viewer, org admin vs. super admin)?
**Why it blocks:** Determines the permission model and whether RBAC is needed.
**Status:** DECIDED
**Answer:** Two roles only: `user` and `admin`. Implemented as a boolean `is_admin` flag on the user record. No RBAC.

---

### Q1.4 — Is the system multi-tenant?
**Question:** Can a user belong to an organisation, and do alerts/data scope to that org?
**Why it blocks:** Fundamentally changes the data model — shared vs. isolated alert configurations and notification logs.
**Status:** DECIDED
**Answer:** No. Single-tenant. All users are independent individuals in a shared namespace. No org concept.

---

### Q1.5 — What does admin access add?
**Question:** What does an admin have access to that a regular user does not?
**Why it blocks:** Cannot scope the admin view until roles are defined.
**Status:** DECIDED
**Answer:** Admins can view all users, all alerts, and the last 100 notification log entries. Read-only — no ability to modify other users' data.

---

### Q1.6 — Are credentials owned by this system or an external IdP?
**Question:** Are user credentials owned by this system or delegated to an identity provider (e.g. Auth0, Okta, Google)?
**Why it blocks:** Determines whether password storage, reset flows, and session management need to be built.
**Status:** DECIDED
**Answer:** Owned by this system. Email + password with bcrypt hashing. Session tokens stored in the database. No external IdP.

---

## Domain 2 — Alert Model

### Q2.1 — What exactly is an alert?
**Question:** What exactly is an "alert"? A saved search? A rule with conditions? A subscription to a named category?
**Why it blocks:** This is the core data entity — every downstream decision (storage, matching engine, UI) depends on its shape.
**Status:** DECIDED
**Answer:** A named keyword rule. The user provides a name and one or more keywords. Any event whose title or description contains any of the keywords triggers the alert.

---

### Q2.2 — What can an alert match on?
**Question:** What fields or signals can an alert match on? Keyword, topic category, geography, source, severity threshold, asset symbol, or combinations?
**Why it blocks:** Determines the rule engine complexity — from a simple tag subscription to a Boolean query language to ML classification.
**Status:** DECIDED
**Answer:** Keywords matched against event title and description only. No geographic, source, severity, or combination filters.

---

### Q2.3 — Who defines "important"?
**Question:** Who or what defines whether an event is "important"? The user via thresholds, an editorial team, an algorithm, or a flag from the data source itself?
**Why it blocks:** "Important" appears to be the primary filter. If undefined, the system has no decision boundary and cannot determine when to fire a notification.
**Status:** DECIDED
**Answer:** Inclusion in the news API feed defines importance — the source makes that editorial call. The user further narrows by keyword. No additional severity layer is built.

---

### Q2.4 — How many alerts can one user create?
**Question:** Is there a limit on how many alerts a single user can create?
**Why it blocks:** Affects resource quotas, billing model, and abuse surface area.
**Status:** DECIDED
**Answer:** Maximum 10 active alerts per user. Hard cap enforced at the API layer before insert.

---

### Q2.5 — Are alerts personal or shareable?
**Question:** Can alerts be shared between users, or are they strictly personal to the creator?
**Why it blocks:** Changes the data ownership model and whether alerts need a visibility/sharing layer.
**Status:** DECIDED
**Answer:** Strictly personal. No sharing, no visibility controls.

---

### Q2.6 — What is the alert lifecycle?
**Question:** Can alerts be paused, given an expiry date, or edited after creation?
**Why it blocks:** Determines the state machine for alert objects (active, paused, expired, deleted).
**Status:** DECIDED
**Answer:** Two states: active and deleted. Hard delete only. No pause, no expiry, no soft delete.

---

### Q2.7 — Is deduplication required?
**Question:** If 50 articles cover the same event, does the user receive 50 notifications or 1?
**Why it blocks:** Directly affects notification volume and user experience. Without dedup, any major event floods users.
**Status:** DECIDED
**Answer:** Yes. A `notifications_sent` table keyed on `(user_id, event_id)` prevents sending the same event to the same user twice.

---

### Q2.8 — What is the acceptable notification latency?
**Question:** What is the acceptable time from event occurrence to notification delivery — seconds, minutes, or hours?
**Why it blocks:** Drives the entire ingestion and matching architecture (polling interval vs. streaming pipeline).
**Status:** DECIDED
**Answer:** Within 5 minutes. The polling job runs every 5 minutes, which is the latency floor. Streaming infrastructure is not justified.

---

### Q2.9 — Are the example categories exhaustive or illustrative?
**Question:** Are "breaking news, market movements, natural disasters" the full set of categories, a first milestone, or illustrative examples of an open-ended system?
**Why it blocks:** If exhaustive, the schema is bounded and can be hardcoded. If illustrative, the matching model must be open-ended and user-configurable.
**Status:** DECIDED
**Answer:** Illustrative. The system is open-ended — users match any content in the news feed by keyword. No hardcoded category taxonomy.

---

## Domain 3 — Data Sources

### Q3.1 — Where does world event data come from?
**Question:** What is the actual source of world event data? Named APIs (NewsAPI, Bloomberg, USGS)? A vendor to be selected? Or is data sourcing out of scope for this build?
**Why it blocks:** Without a concrete source, there is nothing to match alerts against. This may be the single most blocking gap in the brief.
**Status:** DECIDED
**Answer:** NewsAPI.org free tier. Covers general breaking news. Single source for V1. Market data and disaster-specific feeds are deferred.

---

### Q3.2 — Does the system store events or query on demand?
**Question:** Is the system responsible for ingesting and storing events in its own store, or does it query external APIs on-demand for each alert evaluation?
**Why it blocks:** Determines whether an event pipeline and event store are needed, and how cost scales with user/alert count.
**Status:** DECIDED
**Answer:** Store events. A lightweight event record (id, title, description, url, published_at, source) is written to the DB after each poll. Alert matching runs against stored records. This decouples matching from API availability and enables deduplication.

---

### Q3.3 — Polling or push?
**Question:** How frequently should the system check for new events? Is a polling interval acceptable, or is webhook/push delivery from the source required?
**Why it blocks:** Directly determines the latency floor and infrastructure choices (cron job vs. event-driven pipeline).
**Status:** DECIDED
**Answer:** Polling every 5 minutes via an APScheduler background job embedded in the application process. NewsAPI does not offer push delivery.

---

### Q3.4 — How is a "market movement" defined?
**Question:** For market alerts, what constitutes a movement worth notifying? A percentage change threshold? An absolute value change? A specific set of instruments to watch? Who defines the instrument list?
**Why it blocks:** Market data is a licensed, specialised domain. Ambiguity here could mean the feature is not buildable without paid data subscriptions.
**Status:** DEFERRED
**Answer:** Out of scope for V1. Financial data requires paid APIs and domain-specific threshold logic. Revisit when a data vendor and business requirements are defined.

---

### Q3.5 — Are there licensing or compliance constraints on data sources?
**Question:** Are there redistribution restrictions, licensing terms, or compliance requirements on any of the intended data sources?
**Why it blocks:** A legal/compliance gap that could block entire feature categories (particularly financial data) regardless of technical feasibility.
**Status:** DECIDED
**Answer:** NewsAPI free tier is non-commercial use only — acceptable for a prototype. Notifications will include only headline + URL (no raw article body redistribution). Commercial deployment requires a paid NewsAPI plan.

---

### Q3.6 — Is historical event data in scope?
**Question:** Does the system need to support querying past events, or is this real-time/forward-looking only?
**Why it blocks:** Determines storage requirements and whether a historical ingestion pipeline is needed.
**Status:** DEFERRED
**Answer:** Out of scope for V1. Real-time forward-only. Historical querying adds storage, indexing, and UI complexity not justified by the brief.

---

## Domain 4 — Notification Channels

### Q4.1 — How does email sending work?
**Question:** Does the system send email via an ESP (SendGrid, SES, Postmark), or does it relay through the user's own email provider?
**Why it blocks:** Determines whether email infrastructure (deliverability, SPF/DKIM, unsubscribe handling) needs to be built.
**Status:** DECIDED
**Answer:** SendGrid HTTP API, free tier (100 emails/day). System sends from a configured sender address. No SMTP relay, no user-side email integration.

---

### Q4.2 — What is in an email notification?
**Question:** What should an email notification contain? Subject line format, body structure, HTML vs. plain text, link back to the source event?
**Why it blocks:** Without content specification, the email template cannot be designed.
**Status:** DECIDED
**Answer:** Subject: `[Alert: {alert_name}] {event_title}`. Body (plain text): event title, first 200 characters of description, source URL, footer line: "You are receiving this because you created the alert '{alert_name}'." Plain text only — no HTML template.

---

### Q4.3 — How does the Slack integration work?
**Question:** Does each user connect their own Slack workspace via OAuth app install, or is there a single company-wide Slack the system posts to?
**Why it blocks:** These are completely different integration models. OAuth is a multi-step user flow; a global webhook is a single config value. The implementation effort differs by an order of magnitude.
**Status:** DECIDED
**Answer:** Per-user incoming webhook URL. The user pastes their Slack incoming webhook URL into their account settings. No OAuth app, no Slack API credentials required on the system side.

---

### Q4.4 — What is the Slack destination?
**Question:** If user-connected Slack, at what level does the notification land — workspace channel, specific channel, or DM? Who authorises the connection?
**Why it blocks:** Determines the OAuth scopes required and the UX of the Slack setup flow.
**Status:** DECIDED
**Answer:** Wherever the user's webhook URL routes — entirely user-controlled within Slack. The system stores and POSTs to the URL; it has no knowledge of or control over the destination channel.

---

### Q4.5 — What does "extensible channels" mean technically?
**Question:** Does "flexible enough to add more channels" mean a clean internal interface, a webhook abstraction, a public plugin API, or something else? Are there specific planned channels (SMS, PagerDuty, Teams)?
**Why it blocks:** The phrase could mean 2 hours of work (a clean interface) or 2 weeks of work (a public plugin system). Scope is completely undefined.
**Status:** DECIDED
**Answer:** An abstract `Notifier` base class with a single `send(user, alert, event)` method. `EmailNotifier` and `SlackNotifier` are the two concrete implementations. Adding a new channel means creating a new subclass and registering it. No plugin API, no dynamic loading.

---

### Q4.6 — Are there notification frequency limits or digests?
**Question:** Are there per-channel frequency limits (e.g. "at most one notification per hour") or digest modes (e.g. "daily summary")?
**Why it blocks:** Affects the notification dispatch model and whether a scheduling/aggregation layer is needed.
**Status:** DECIDED
**Answer:** Per-alert 1-hour cooldown. Once an alert fires for a user, that same alert cannot fire again for the same user within 60 minutes. Checked via `last_notified_at` on the alert record. No digest mode.

---

### Q4.7 — What happens on delivery failure?
**Question:** When a notification fails (email bounced, Slack token revoked), what should happen? Retry, alert the user, disable the channel?
**Why it blocks:** Determines error handling requirements and operational complexity of the notification pipeline.
**Status:** DECIDED
**Answer:** Log the failure with status `failed` in the notification log. Retry once after 60 seconds. If the retry also fails, mark final status as `failed` and take no further automated action. Visible in the admin view.

---

## Domain 5 — Admin View

### Q5.1 — What is an admin and how is admin status granted?
**Question:** Is "admin" a specific role assigned by another admin, a flag set at account creation, or something else? How is the first admin created?
**Why it blocks:** Cannot build the view without knowing who sees it or how they get access.
**Status:** DECIDED
**Answer:** `is_admin` boolean on the User model, default false. An `ADMIN_EMAIL` environment variable causes that email address to be promoted to admin on first login. Subsequent admins can be promoted via a CLI management command.

---

### Q5.2 — What does the admin view show?
**Question:** What information does the admin view display? User list, alert list, notification logs, system health metrics — all of the above, or a subset?
**Why it blocks:** The scope of the admin view is completely undefined. It could be a one-page log or a full control plane.
**Status:** DECIDED
**Answer:** A single page with three read-only sections: (1) Users table — email, created_at, alert count; (2) Alerts table — user email, alert name, keywords, channels, created_at; (3) Notification log — last 100 entries with user email, alert name, channel, status (sent/failed), and timestamp.

---

### Q5.3 — Can admins modify other users' alerts?
**Question:** Can admins create, modify, or delete other users' alerts, or is the admin view read-only?
**Why it blocks:** Read-only vs. write access changes the complexity of the admin UI and the permission model significantly.
**Status:** DECIDED
**Answer:** Read-only. Admins observe but cannot mutate user data.

---

### Q5.4 — Can admins configure the system?
**Question:** Can admins configure system-level settings — such as adding new data sources, defining event categories, or setting global rate limits?
**Why it blocks:** If yes, this is a significant configuration surface that must be designed separately from the user-facing alert UI.
**Status:** DECIDED
**Answer:** No. All system configuration (API keys, polling interval, email sender address) is managed via environment variables. No in-app configuration surface.

---

### Q5.5 — Is there an audit log requirement?
**Question:** Does the system need to record who changed what and when (audit trail)?
**Why it blocks:** Required for compliance in many enterprise contexts. Non-trivial to add after the fact.
**Status:** DEFERRED
**Answer:** Out of scope for V1. No compliance requirement has been identified. Add if a compliance or enterprise requirement is introduced later.

---

### Q5.6 — Does the admin view need delivery status?
**Question:** Does the admin view need to show notification delivery status and failures per user?
**Why it blocks:** Determines whether a notification delivery log must be persisted and surfaced in the UI.
**Status:** DECIDED
**Answer:** Yes. Delivery status is included in the notification log section of the admin view (Q5.2). Each log row records status: `sent` or `failed`.

---

## Domain 6 — Non-Functional Requirements

### Q6.1 — How many users are expected?
**Question:** What is the expected user count at launch and at 6 months? Tens, thousands, or millions?
**Why it blocks:** Determines infrastructure sizing, database choices, and whether a queue/worker architecture is needed from day one.
**Status:** DECIDED
**Answer:** Fewer than 100 users for this build. Single-server deployment is sufficient. No queue or horizontal scaling architecture needed.

---

### Q6.2 — How many alerts per user?
**Question:** What is the expected average and peak number of active alerts per user?
**Why it blocks:** Determines the matching workload, queue depth, and whether per-user quotas are needed.
**Status:** DECIDED
**Answer:** Maximum 10 per user (enforced by Q2.4 cap); roughly 1,000 active alerts system-wide at ceiling. A single polling job evaluating all alerts every 5 minutes is well within budget at this scale.

---

### Q6.3 — What is the delivery reliability SLA?
**Question:** Is notification delivery best-effort, or is there a guaranteed delivery requirement with retries, dead-letter queues, and SLA commitments?
**Why it blocks:** Determines the reliability architecture — a simple async call vs. a durable message queue with observability.
**Status:** DECIDED
**Answer:** Best-effort with one retry. No guaranteed delivery SLA. Failures are logged and visible in the admin view.

---

### Q6.4 — Are there compliance requirements?
**Question:** Are there data residency, privacy, or compliance requirements (GDPR, SOC 2, HIPAA)?
**Why it blocks:** Could require specific hosting regions, data handling procedures, and audit capabilities.
**Status:** DEFERRED
**Answer:** Out of scope for a prototype. No compliance requirement identified. Revisit if the system moves toward production commercial use.

---

### Q6.5 — What are the cost constraints?
**Question:** Is there a budget for third-party data feeds, an ESP, and compute? Are there cost ceilings per month?
**Why it blocks:** Could make entire feature categories non-viable (e.g. real-time financial data is expensive).
**Status:** DECIDED
**Answer:** Free tiers only throughout: NewsAPI free tier, SendGrid free tier (100 emails/day), Fly.io or Railway free tier for hosting and managed PostgreSQL. Zero external spend target.

---

### Q6.6 — What is the required uptime?
**Question:** What is the expected availability — 99%, 99.9%, higher?
**Why it blocks:** Determines whether HA, failover, and on-call runbooks are in scope for the initial build.
**Status:** DECIDED
**Answer:** Best-effort. Single instance, no HA, no SLA commitment. Acceptable for a prototype.

---

## Domain 7 — Delivery & Ops

### Q7.1 — Where is this deployed?
**Question:** Where does this system run — an existing cloud account, a greenfield environment, on-premises?
**Why it blocks:** Determines infrastructure tooling and whether existing services (auth, databases, observability) can be reused.
**Status:** DECIDED
**Answer:** Fly.io free tier (Railway as fallback). Single machine. PostgreSQL provided by the platform's managed add-on. Deployed from a Docker image.

---

### Q7.2 — Is there an existing platform this must integrate with?
**Question:** Is there an existing codebase, platform, or API gateway this must integrate with, or is it a standalone greenfield service?
**Why it blocks:** Could mean the tech stack, auth model, or deployment target are already decided.
**Status:** DECIDED
**Answer:** No. Greenfield standalone service. No existing codebase, API gateway, or auth system to integrate with.

---

### Q7.3 — What environments are required?
**Question:** What deployment environments are required (dev, staging, prod)? Who provisions and manages them?
**Why it blocks:** Determines the CI/CD pipeline complexity and environment parity requirements.
**Status:** DECIDED
**Answer:** Two environments only: local development and production. No staging. Docker Compose used locally with the same image as production to maintain parity.

---

### Q7.4 — Who operates this after launch?
**Question:** Who is responsible for operating this system after launch — the build team, a dedicated ops team, or shared on-call?
**Why it blocks:** Affects how much operational tooling (dashboards, runbooks, alerting on the alerting system) must be built as part of delivery.
**Status:** DECIDED
**Answer:** The builder/developer. No dedicated ops team. Operational tooling is limited to platform-level crash alerts and the admin view's notification log.

---

### Q7.5 — Is there a required tech stack?
**Question:** Are there technology preferences or requirements (programming language, framework, cloud provider, database)?
**Why it blocks:** Without this, any proposed architecture could conflict with existing team expertise or infrastructure constraints.
**Status:** DECIDED
**Answer:** Python 3.12, FastAPI (web framework), SQLAlchemy + Alembic (ORM and migrations), PostgreSQL (database), APScheduler (in-process background polling), Jinja2 (server-side HTML for admin view), Docker (containerisation).
