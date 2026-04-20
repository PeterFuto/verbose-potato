# ADR-002 — Notifier Interface for Channel Extensibility

**Date:** 2026-04-20
**Status:** Accepted
**Decided in:** DECISION_LOG.md row 26 (Q4.5)

---

## Context

The brief states the system must support email and Slack notifications and be
"flexible enough to add more channels later." This requires a design decision on
how channels are implemented and how new ones are added.

Three interpretations of "flexible" were considered:

1. **Clean internal interface** — an abstract base class; new channels are new subclasses.
   Adding a channel requires no changes to existing code. 2–4 hours of work.
2. **Webhook abstraction layer** — a generic "send to URL with payload" abstraction;
   channels are configured as webhook destinations. No code change to add a channel.
   1–2 days of work.
3. **Public plugin API** — channels are dynamically loaded plugins with a registry.
   External developers can add channels. 1–2 weeks of work.

---

## Decision

**Option 1: Abstract `Notifier` base class.**

```python
class Notifier(ABC):
    @abstractmethod
    def send(self, user: User, alert: Alert, event: Event) -> bool:
        """Send a notification. Returns True on success, False on failure."""
        ...

class EmailNotifier(Notifier):
    def send(self, user, alert, event) -> bool:
        # calls SendGrid API
        ...

class SlackNotifier(Notifier):
    def send(self, user, alert, event) -> bool:
        # HTTP POST to user.slack_webhook_url
        ...
```

Channel lookup at dispatch time:
```python
NOTIFIERS: dict[str, Notifier] = {
    "email": EmailNotifier(),
    "slack": SlackNotifier(),
}
```

Adding a new channel: implement `Notifier`, add an entry to `NOTIFIERS`. No other
changes required.

---

## Rationale

The brief does not name any specific future channels beyond email and Slack. It does
not ask for external extensibility or a plugin system. "Flexible enough to add more
channels later" is interpreted as: the internal design should not require refactoring
existing code when a third channel is added.

Option 1 satisfies that requirement fully. The `NOTIFIERS` dict acts as an explicit
registry — the cost of adding a channel is one class and one dict entry.

Options 2 and 3 solve problems that do not exist in the brief. A webhook abstraction
would be appropriate if non-developers needed to configure channels at runtime.
A plugin API would be appropriate if third parties needed to publish channels.
Neither scenario is stated.

---

## Alternatives Rejected

| Alternative | Reason rejected |
|-------------|----------------|
| Webhook abstraction layer | Solves a runtime configuration problem not stated in the brief; adds configuration UI complexity |
| Public plugin API | External extensibility not required; adds a registry, versioning, and security surface |
| Inline if/else per channel | Not extensible at all — every new channel requires touching dispatch logic |

---

## Consequences

- All channel dispatch logic is co-located in one file (`notifiers.py`).
- The `channels` TEXT[] on the `alerts` table must be kept in sync with the keys
  in the `NOTIFIERS` dict. A new channel that is added to `NOTIFIERS` but not
  validated in the API layer would silently be ignored (or error). Validation
  at the API layer must use the `NOTIFIERS` dict as the source of valid values.
- This design does not support per-channel configuration at the alert level
  (e.g. "send to this specific Slack channel for this alert"). All channel config
  lives on the user. If per-alert channel config is needed later, the `alerts`
  schema will need to change.
