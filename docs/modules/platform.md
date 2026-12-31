# Module: platform

**Code:** `common/`, `config/`, `templates/`

## Purpose

Shared HTTP behavior, settings, email and health checks. Contains no business rules and must not depend on feature apps.

## Shared code

| Code | Purpose |
|---|---|
| `common.responses.ApiJSONRenderer` | Wraps successful payloads in the [response contract](../contracts/responses.md) |
| `common.responses.failure` | Builds the failure body |
| `common.exceptions.handler` | Normalizes DRF and Django errors |
| `common.middleware.correlation.request_id` | Adds `request.request_id` and the `X-Request-ID` header |
| `common.serializers.StrictInput` | Rejects unknown input fields |
| `common.mail.send_notification` | Sends one text and HTML email and returns whether it was accepted |
| `config.health` | Liveness and readiness, see the [health contract](../contracts/health.md) |

## Settings

| Module | Use |
|---|---|
| `config.settings.local` | Default for `manage.py`. Reads `.env`, and shell variables win |
| `config.settings.test` | Tests. Uses process variables only, with Stripe and billing off and in-memory email |
| `config.settings.production` | Default for ASGI and WSGI. Requires explicit hosts and HTTPS |

`base.settings_for` builds all three. Mail and payment settings are in `mail.py` and `payments.py`. Startup fails on missing or unsafe values. Throttle rates are in `base.py`.

Production currently exposes only the health endpoints, because `BROWSER_AUTH_ENABLED` is off there.

## How errors reach the client

1. A service raises an exception from the app's `exception.py`.
2. The endpoint base class (`DirectoryView`, `RoleEndpoint`, `MasterEndpoint`, `BillingEndpoint` or `BrowserEndpoint`) maps it to a status in `handle_exception`.
3. `api_exception_handler` builds the safe body.

Reuse the closest base class when adding an endpoint.

## Watch out for

- Keep successful payloads unwrapped in views. Wrapping them by hand nests the envelope twice.
- `failure` is built by hand only for a custom `code`, such as `company_code_taken`.
- `send_notification` returns `False` on failure instead of raising. Check it when delivery matters.
- A new environment variable needs validation at startup and an entry in `.env.example`.

## Tests

`config/test_health.py`, `config/test_mail.py`, `config/test_local_env.py`. No database needed.
