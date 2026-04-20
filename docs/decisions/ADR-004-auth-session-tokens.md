# ADR-004 — Auth System: Opaque Session Tokens vs. JWTs

**Date:** 2026-04-20
**Status:** Accepted
**Decided in:** DECISION_LOG.md row 6 (Q1.6)

---

## Context

The system requires authentication for all API endpoints except registration and
login. Two standard approaches were evaluated:

**Option A — Opaque session tokens (UUIDs in DB)**
A random UUID is generated at login, stored in a `sessions` table with an expiry
timestamp, and returned to the client as a Bearer token. Every authenticated
request performs a DB lookup on that token.

**Option B — Stateless JWTs**
A signed JWT is generated at login and returned to the client. Every authenticated
request verifies the JWT signature locally — no DB lookup required. Revocation
requires either a denylist (which reintroduces DB lookups) or short expiry windows.

A third option — delegating to an external IdP (Auth0, Google OAuth, Okta) — was
also considered.

---

## Decision

**Option A: Opaque UUID session tokens stored in the `sessions` table.**

```python
# On login — pseudocode
token = str(uuid.uuid4())
session = Session(user_id=user.id, token=token, expires_at=now() + timedelta(days=30))
db.add(session)
# Return token to client as Bearer

# On each request
session = db.query(Session).filter(
    Session.token == bearer_token,
    Session.expires_at > now()
).first()
```

Session lifetime: 30 days. Logout hard-deletes the session row.

**First-admin bootstrap:** An `ADMIN_EMAIL` environment variable is checked at login
time. If the authenticating user's email matches `ADMIN_EMAIL` and `is_admin` is
not yet true, `is_admin` is set to `true` before returning. Subsequent admins are
promoted via a CLI management command.

---

## Rationale

**Immediate revocation.** Deleting a session row at logout or when an account is
compromised takes effect on the next request. JWTs cannot be revoked without
maintaining a denylist — which is operationally equivalent to the DB lookup but
more complex to implement correctly.

**Scale fit.** This system targets fewer than 100 users. A DB lookup on every
authenticated request (one indexed query on `sessions.token`) is a constant-time
O(1) operation. There is no scale argument for stateless tokens at this user count.

**No added complexity.** JWTs require careful handling of algorithm selection
(`alg: none` vulnerability, RS256 vs HS256), key rotation, and expiry vs. clock-
skew handling. For a prototype with a single developer/operator, this complexity
adds risk with no corresponding benefit.

**No external IdP dependency.** Auth0, Okta, and Google OAuth add external service
availability as a dependency, require client registrations, and impose setup overhead
that is not justified for a self-hosted prototype with email+password signup.

---

## Alternatives Rejected

| Alternative | Reason rejected |
|-------------|----------------|
| Stateless JWTs | Cannot revoke without a denylist; denylist reintroduces the same DB lookup; JWT complexity (algorithm handling, key rotation) adds risk at no benefit |
| Short-lived JWTs + refresh tokens | Two-token flow adds client-side complexity and a refresh endpoint; still cannot revoke access tokens immediately without a denylist |
| Auth0 / Okta / Google OAuth | External dependency; requires app registration; over-engineered for a self-hosted prototype with <100 users |
| Invite-only or admin-provisioned accounts | No requirement for controlled access; self-serve signup is the correct model for a consumer product |

---

## Consequences

- Every authenticated API request executes one indexed DB read (`sessions.token`
  unique index). At prototype scale this is negligible. At high concurrency it
  would become a bottleneck and could be mitigated with a Redis session cache.
- The `sessions` table must be periodically cleaned of expired rows. A cleanup
  job (or a scheduled Alembic migration) should delete rows where
  `expires_at < now()`. For V1, expired sessions are simply non-functional;
  they do not need to be cleaned eagerly.
- The first-admin bootstrap via `ADMIN_EMAIL` creates a one-time promotion on
  login. It does not re-check or demote. If `ADMIN_EMAIL` changes after the
  first admin is promoted, the original admin retains `is_admin = true` until
  manually revoked.
- Password reset is explicitly out of scope for V1. A user who forgets their
  password must contact the operator for a manual reset.
