# VMS JSON response contract

Deploy the Django and React changes together. This is a breaking change for clients that read fields directly from the root. All current JSON endpoints, including health checks, use exactly three top-level keys. HTTP status and protocol headers still carry their normal meanings. HEAD requests and transport failures have no JSON body.

## Success

```json
{
  "success": true,
  "message": "Operation completed successfully.",
  "data": {}
}
```

Read resource fields and paginated collections from `data`. For example, a company list uses `data.count`, `data.next`, `data.previous` and `data.results`. The CSRF value is `data.csrf`. Creation and accepted requests retain 201 and 202. Logout, invitation acceptance, reset, role assignments, branch access changes and master deactivation now return HTTP 200 with an empty object in `data`. Previously these actions returned 204 without a body.

## Validation failure (HTTP 400)

```json
{
  "success": false,
  "message": "Request validation failed.",
  "data": {
    "code": "validation_error",
    "errors": {
      "email": ["Enter a valid email address."],
      "password": ["This field is required."]
    },
    "request_id": "example"
  }
}
```

Use `data.code` for program logic. The request ID matches X-Request-ID. Field errors can contain nested objects, arrays and `non_field_errors`. React shows validation details on forms and returns a public applicant to the first invalid step. Never display raw exception text or render error strings as HTML.

| HTTP | Typical code | Client behavior |
|---|---|---|
| 400 | validation_error or invalid_json | Correct the fields or payload |
| 401 | unauthorized | For a protected request, refresh once and retry. Return to sign-in if refresh is denied |
| 403 | forbidden | Respect CSRF or permission denial |
| 404 | not_found | Treat the resource as unavailable |
| 405, 406, 415 | method_not_allowed, not_acceptable, unsupported_media_type | Check the method, Accept and Content-Type |
| 409 | company_code_taken | Show `data.errors.code` under Company code and keep the registration draft |
| 409 | conflict | Review current state and unique identifiers |
| 429 | too_many_requests | Wait before retrying and respect Retry-After |
| 500, 503 | internal_server_error, service_unavailable or factor_unavailable | Show a safe error and retain the request reference |

## Session example

Completed login, MFA verification and refresh return the following structure. First enrollment also includes `data.recovery_codes`. A pending MFA challenge returns 202 without credentials.

```json
{
  "success": true,
  "message": "Operation completed successfully.",
  "data": {
    "access": "<access JWT>",
    "refresh": "<rotating refresh JWT>"
  }
}
```

See [session handling](session.md) for CSRF, the 15-minute access lifetime and the absolute seven-day refresh limit. Do not record authentication bodies in logs or analytics.

## Implementation and verification

Django wraps successful responses in `common.responses.ApiJSONRenderer`. Views return their data directly. The exception handler and Django fallbacks use the same failure builder. React validates the envelope and then the endpoint payload in `requestJson`. Check successful reads, empty writes, malformed input, unknown URLs, throttling, session expiry and unhandled exceptions. Verify database-backed rotation, replay revocation and tenant isolation separately on isolated PostgreSQL.
