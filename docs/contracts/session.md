# Development browser sessions

The local and test profiles expose the following same-origin endpoints under `/api/v1/auth/`. Production routes remain disabled until MFA policy, security audit, shared abuse controls and deployment verification are complete. Use the [company directory](tenants.md) to resolve active memberships. Authentication alone grants no company access.

| Method and route | Input | Success |
|---|---|---|
| GET csrf/ | None | 200 with csrf and a CSRF cookie |
| POST login/ | JSON email and password | 200 with access and HttpOnly refresh cookie, or 202 for [MFA](recovery.md) |
| POST refresh/ | Refresh cookie | 200 with new access and rotated cookie |
| GET me/ | Authorization header with Bearer access JWT | 200 with email only |
| POST logout/ | Refresh cookie | 204 with cookie deletion |

Before each POST fetch csrf/ and send its csrf value in X-CSRFToken. Completed login rotates CSRF state. See [password recovery and MFA](recovery.md). Preserve the original browser host in the proxy. Use only local synthetic credentials for HTTP development. The refresh cookie uses SameSite Strict and the auth path. Access tokens stay in memory. Vite routes the API on the same origin.

Access lasts up to five minutes and sessions expire eight hours after login. The server verifies issuer, audience, token type, signature, expiry, password state and session validity. PostgreSQL serializes refresh attempts. Reuse of a previously rotated, still signed refresh token revokes that session. Logout revokes the cookie's session. Missing or invalid cookies can be cleared safely. Expired rows need a retention policy before rollout.

Expect 400 for malformed fields, 401 for denied authentication, 403 for CSRF and 429 for login throttling. Errors contain code, message, errors and request_id. Local throttling uses 10 login requests per minute per direct peer, shared by clients behind the proxy. This is a development safeguard only. Local Simple JWT uses the environment-provided Django signing secret. Configure independent signing keys before production.

## Verification after schema approval

In an isolated PostgreSQL environment run the Django session tests, then sign in with a synthetic account, reload, check the displayed email, sign out and reload again. Test parallel refresh, stale cookies, expiry, account disabling and password changes. Never capture tokens in test evidence.
