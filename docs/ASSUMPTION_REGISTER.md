# Assumption Register

Assumptions that a developer might silently make when reading the brief. Each must
be either confirmed safe to act on, or held until a stakeholder answer resolves it.

Last updated: 2026-04-20

---

| # | Assumption | Safety Verdict | Rationale | Resolution |
|---|-----------|---------------|-----------|------------|
| A1 | Users authenticate with username and password | **SAFE** | Q1.6 explicitly chose email + password auth. No SSO or OAuth in scope. | DECIDED — Q1.6: email + password + bcrypt + opaque DB session tokens. No external IdP. |
| A2 | "Admin" means a single, flat super-admin role | **SAFE** | Q1.3 chose two roles only; Q1.4 eliminated multi-tenancy. No org hierarchy or RBAC required. | DECIDED — Q1.3 / Q1.4: boolean `is_admin` flag on user record. No RBAC, no org-level admin. |
| A3 | Event data comes from a third-party API (not scraped or owned) | **SAFE** | Q3.1 chose NewsAPI.org; Q3.5 confirmed licensing constraints and acceptable use. | DECIDED — Q3.1 / Q3.5: NewsAPI.org free tier. Non-commercial prototype use only. Notifications include headline + URL; no raw article body redistribution. |
| A4 | Email is sent via an ESP (e.g. SendGrid, SES) rather than SMTP relay | **SAFE** | Q4.1 chose SendGrid HTTP API on the free tier. No SMTP infrastructure required. | DECIDED — Q4.1: SendGrid HTTP API, 100 emails/day free tier. System sends from a configured `EMAIL_FROM` address. |
| A5 | Slack integration is per-user OAuth (user connects their own workspace) | **SAFE** | Assumption was in the wrong direction — Q4.3 chose a simpler model (webhook URL, not OAuth). The assumption is resolved, not confirmed. | DECIDED — Q4.3: per-user incoming webhook URL pasted into account settings. No OAuth app, no Slack API credentials on the system side. |
| A6 | "Extensible channels" means a clean internal interface, not a public plugin API | **SAFE** | Q4.5 confirmed the internal-interface interpretation. No plugin API required. | DECIDED — Q4.5: abstract `Notifier` base class with `send(user, alert, event)`. New channel = one subclass + one dict entry. See ADR-002. |
| A7 | "Important" = whatever high-severity flag the data source provides | **SAFE** | Q2.3 confirmed this approach: the news feed itself is the editorial filter; user keyword is the user filter. No additional severity layer built. | DECIDED — Q2.3: inclusion in the NewsAPI feed defines importance. User narrows by keyword. No severity scoring. |
| A8 | Notification deduplication is required | **SAFE** | Q2.7 confirmed deduplication is required. The `notifications_sent` table is the dedup mechanism. | DECIDED — Q2.7: `UNIQUE(alert_id, event_id, channel)` on `notifications_sent` prevents duplicate sends for the same (alert, event, channel) triple. |
| A9 | Every matching event triggers an immediate individual notification (no digests) | **SAFE** | Q4.6 confirmed immediate dispatch with a flood-prevention modification: a per-alert 1-hour cooldown. | DECIDED — Q4.6: immediate dispatch on match, subject to a per-alert 1-hour cooldown enforced via `alert.last_notified_at`. No digest mode. |
| A10 | The admin view is a web UI, not a CLI or internal API | **SAFE** | Q5.2 confirmed a server-rendered HTML page. Q5.4 confirmed env-var-only system config (no in-app admin config UI). | DECIDED — Q5.2: single Jinja2-rendered HTML page at `/admin` with three read-only sections: Users, Alerts, Notification Log (last 100 rows). |
| A11 | "Market movements" means publicly traded equities only | **SAFE** | Q3.4 deferred market data entirely; Q2.9 chose open-ended keyword matching with no hardcoded categories. The assumption is moot. | DEFERRED — Q3.4: financial data out of scope for V1. Open-ended keyword matching covers any event type users choose to monitor. |
| A12 | Historical event querying is out of scope — real-time only | **SAFE** | Q3.6 explicitly deferred historical querying. The assumption is confirmed correct. | DEFERRED — Q3.6: real-time forward-only for V1. Historical ingestion and querying deferred until a concrete requirement drives them onto scope. |
| A13 | Multi-tenancy is not required | **SAFE** | Q1.4 confirmed single-tenant design. All users in one shared namespace. No org concept. | DECIDED — Q1.4: single tenant. No org model, no data isolation between users. |
