# Development browser sessions

All JSON responses use the [shared response contract](responses.md). Success fields below are inside `data`.

The local and test profiles expose the following same-origin endpoints under `/api/v1/auth/`. Production routes remain disabled until MFA policy, security audit, shared abuse controls and deployment verification are complete. Use the [company directory](tenants.md) to resolve active memberships. Authentication alone grants no company access.

| Method and route | Input | Success |
|---|---|---|
| GET csrf/ | None | 200 with csrf and a CSRF cookie |
| POST login/ | JSON email and password | 200 with access, refresh and an HttpOnly refresh cookie, or 202 for [MFA](recovery.md) |
| POST refresh/ | Refresh cookie or JSON refresh | 200 with a new pair and rotated cookie |
| GET me/ | Authorization header with Bearer access JWT | 200 with email and boolean flags can_manage_companies and can_manage_billing. This controls the landing screen. Each provider request rechecks access. |
| POST logout/ | Refresh cookie or JSON refresh | 200 with empty data and cookie deletion |

Before each POST fetch csrf/ and send its csrf value in X-CSRFToken. Completed login rotates CSRF state. See [password recovery and MFA](recovery.md). Preserve the original browser host in the proxy. Use only local synthetic credentials for HTTP development. The refresh cookie uses SameSite Strict and the auth path. Access tokens stay in memory. Vite routes the API on the same origin.

Access lasts up to 15 minutes. New sessions expire seven days after login. Rotation never extends the original deadline and access is capped at that deadline. Existing sessions retain their original expiry. The server verifies issuer, audience, token type, signature, expiry, password state and session validity. PostgreSQL serializes refresh attempts. Reuse of a previously rotated, still signed refresh token revokes that session. Logout revokes the supplied session. Missing or invalid cookies can be cleared safely. Expired rows need a retention policy before rollout.

Expect 400 for malformed fields, 401 for denied authentication, 403 for CSRF and 429 for login throttling. Read the message at the root and code, errors and request_id under data. Local throttling uses 10 login requests per minute per direct peer, shared by clients behind the proxy. This is a development safeguard only. Local Simple JWT uses the environment-provided Django signing secret. Configure independent signing keys before production.

## Rotation and storage

The browser sends an empty JSON object with the refresh cookie on refresh and logout. A client may supply the current token as the JSON field `refresh` with the same CSRF protections. Conflicting cookie and body credentials return 401. Replace both credentials after a successful rotation. Returning refresh in JSON makes that copy accessible to page scripts even though the cookie is HttpOnly. The React client discards the JSON refresh value and keeps access only in memory. Never persist either token in browser storage.

React restores the session on reload and rotates on the next protected request after access expiry. Requests in one tab share an in-flight rotation. The client rechecks account ownership before retrying. A protected write can retry once on a structured unauthorized response from authentication. Network failures, timeouts, conflicts and permission denials never trigger an automatic write retry. Failed refresh authentication clears signed-in state.

## Verification after schema approval

In an isolated PostgreSQL environment run the Django session tests, then sign in with a synthetic account, reload, check the displayed email, sign out and reload again. Test parallel refresh, stale cookies, expiry, account disabling and password changes. Never capture tokens in test evidence.


## Current local verification evidence

The [foundation verification](../foundation-verification.md) passed the seven
session integration scenarios using synthetic accounts in connection-local
PostgreSQL tables, including refresh replay revocation, logout, password reset
and MFA recovery. Test mail is in memory. Browser reload/account switching and
production enablement remain separate acceptance work.
