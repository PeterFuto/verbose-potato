# API Contract

All JSON endpoints are prefixed `/api`. The admin view at `/admin` returns HTML and
is documented separately at the end.

**Authentication:** All `/api` endpoints except `register` and `login` require:
```
Authorization: Bearer <session_token>
```
Requests without a valid token receive `401 Unauthorized`.

**Content-Type:** `application/json` for all request and response bodies.

---

## Auth

### POST /api/auth/register

Create a new user account.

**Request body:**
```json
{
  "email": "user@example.com",
  "password": "minimum8chars"
}
```

**Responses:**

| Status | Body | Condition |
|--------|------|-----------|
| 201 | `{"id": "uuid", "email": "user@example.com", "created_at": "ISO8601"}` | Account created |
| 409 | `{"detail": "Email already registered"}` | Email already in use |
| 422 | Validation error object | Missing field or invalid email format |

---

### POST /api/auth/login

Exchange credentials for a session token.

**Request body:**
```json
{
  "email": "user@example.com",
  "password": "minimum8chars"
}
```

**Responses:**

| Status | Body | Condition |
|--------|------|-----------|
| 200 | `{"token": "uuid", "user": {"id": "uuid", "email": "...", "is_admin": false}}` | Credentials valid |
| 401 | `{"detail": "Invalid credentials"}` | Email not found or password wrong |

---

### POST /api/auth/logout

Invalidate the current session token.

**Request body:** none

**Responses:**

| Status | Body | Condition |
|--------|------|-----------|
| 204 | (empty) | Session deleted |
| 401 | `{"detail": "Not authenticated"}` | No valid token provided |

---

## Alerts

### GET /api/alerts

List the authenticated user's alerts.

**Responses:**

| Status | Body | Condition |
|--------|------|-----------|
| 200 | Array of alert objects (see below) | Always returns an array (empty if none) |
| 401 | `{"detail": "Not authenticated"}` | |

**Alert object:**
```json
{
  "id": "uuid",
  "name": "Earthquake alerts",
  "keywords": ["earthquake", "seismic", "tsunami"],
  "channels": ["email", "slack"],
  "last_notified_at": "ISO8601 or null",
  "created_at": "ISO8601"
}
```

---

### POST /api/alerts

Create a new alert for the authenticated user.

**Request body:**
```json
{
  "name": "Earthquake alerts",
  "keywords": ["earthquake", "seismic"],
  "channels": ["email"]
}
```

**Validation rules:**
- `name`: non-empty string, max 255 characters
- `keywords`: non-empty array, each entry a non-empty string, max 10 entries
- `channels`: non-empty array, values must be from `["email", "slack"]`
- If `channels` contains `"slack"`, user must have `slack_webhook_url` set (validated server-side)

**Responses:**

| Status | Body | Condition |
|--------|------|-----------|
| 201 | Alert object | Created successfully |
| 409 | `{"detail": "Alert limit reached. Maximum 10 active alerts per user."}` | User already has 10 alerts |
| 422 | Validation error object | Invalid request body |
| 400 | `{"detail": "Slack channel selected but no webhook URL configured. Update your settings first."}` | Slack chosen but no webhook URL |
| 401 | `{"detail": "Not authenticated"}` | |

---

### DELETE /api/alerts/{alert_id}

Delete an alert. Hard delete — not reversible.

**Responses:**

| Status | Body | Condition |
|--------|------|-----------|
| 204 | (empty) | Deleted successfully |
| 404 | `{"detail": "Alert not found"}` | Alert does not exist or belongs to another user |
| 401 | `{"detail": "Not authenticated"}` | |

---

## User Settings

### GET /api/settings

Return the authenticated user's current settings.

**Responses:**

| Status | Body | Condition |
|--------|------|-----------|
| 200 | Settings object (see below) | |
| 401 | `{"detail": "Not authenticated"}` | |

**Settings object:**
```json
{
  "email": "user@example.com",
  "slack_webhook_url": "https://hooks.slack.com/services/..." 
}
```
`slack_webhook_url` is `null` if not configured.

---

### PATCH /api/settings

Update the authenticated user's settings. Only `slack_webhook_url` is mutable
(email is the account identity and cannot be changed via this endpoint).

**Request body:**
```json
{
  "slack_webhook_url": "https://hooks.slack.com/services/T.../B.../..."
}
```
Send `null` to clear the webhook URL.

**Validation:** If provided, `slack_webhook_url` must be a valid URL starting with
`https://hooks.slack.com/`.

**Responses:**

| Status | Body | Condition |
|--------|------|-----------|
| 200 | Updated settings object | |
| 422 | Validation error object | Invalid URL format |
| 401 | `{"detail": "Not authenticated"}` | |

---

## Admin (HTML)

### GET /admin

Server-rendered HTML page. Requires an authenticated session belonging to a user
where `is_admin = true`.

**Response:** `200 text/html` — Jinja2-rendered page containing:

1. **Users table** — columns: Email, Created At, Alert Count
2. **Alerts table** — columns: User Email, Alert Name, Keywords, Channels, Created At
3. **Notification Log** — last 100 rows, columns: User Email, Alert Name, Channel,
   Status, Timestamp, Error Message (truncated to 100 chars if present)

**Error responses:**

| Status | Condition |
|--------|-----------|
| 302 → `/api/auth/login` | No valid session |
| 403 | Valid session but `is_admin = false` |

---

## Error Response Format

All JSON error responses follow FastAPI's default shape:
```json
{
  "detail": "Human-readable error message"
}
```

Validation errors (422) follow FastAPI's default shape:
```json
{
  "detail": [
    {
      "loc": ["body", "field_name"],
      "msg": "field required",
      "type": "value_error.missing"
    }
  ]
}
```

---

## Rate Limiting

No API-level rate limiting in V1. The 10-alert cap and 1-hour per-alert notification
cooldown provide indirect protection against notification flooding. External API
rate limiting (NewsAPI, SendGrid) is handled by staying within free-tier request budgets.
