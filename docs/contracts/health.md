# Connection check

All JSON responses use the [shared response contract](responses.md). Success fields below are inside `data`.

React requests these public, same-origin endpoints in order with an Accept header of application/json. The development proxy targets Django on port 8000. No credentials, tenant selection or application tables are required.

| GET | HTTP 200 | Failure |
|---|---|---|
| `/health/live/` | `{"status":"ok"}` when Django responds | Stop and show retry on network or HTTP error. |
| `/health/ready/` | `{"status":"ok"}` after PostgreSQL returns 1 from `SELECT 1` | HTTP 503 if the database query fails. |

Both responses are uncached. Django supplies a fresh X-Request-ID header on each request. The readiness failure includes the same identifier in its JSON body.

```json
{"success":false,"message":"Service Unavailable","data":{"code":"service_unavailable","errors":{},"request_id":"example"}}
```

The client limits each request to six seconds, cancels on unmount and only retries on user action. The database connection timeout is three seconds. A successful probe confirms connectivity only. Authentication, schema compatibility and tenant isolation have separate checks.

## Local acceptance

1. With only Vite running, verify a connection error with a refresh button.
2. Start Django using isolated local settings and an unreachable local PostgreSQL port. Verify live returns 200, ready returns 503 and the UI offers retry with a reference. No database detail should appear.
3. Restart Django with a reachable development PostgreSQL database. Retry from the same page and confirm both requests succeed and the screen reads System online. No application schema or migration is necessary.
