# Flow: sign-in and session

**Goal:** give a verified account a revocable session, without granting company access.

**Actors:** user, React client, `user_app`.

**Contracts:** [session](../contracts/session.md), [recovery and MFA](../contracts/recovery.md).

## Steps

1. The client gets a CSRF token from GET `auth/csrf/`.
2. POST `auth/login/` calls `session.login`, which authenticates and locks the user row.
3. If MFA is required, the response is 202 with a challenge and no session. POST `auth/mfa/verify/` consumes it. First enrollment also returns recovery codes once.
4. A `LoginSession` is created. The response holds the access and refresh tokens, and the refresh token is also set as an HttpOnly cookie.
5. Each protected request passes through `SessionAuthentication`, which rechecks the session, account state and password stamp.
6. POST `auth/refresh/` rotates the token under a row lock. The seven-day deadline does not move.
7. POST `auth/logout/` revokes the session and clears the cookie. Repeating it is safe.
8. The client then selects a company. See [tenant request authorization](tenant-request-authorization.md).

## Failure cases

| Case | Result |
|---|---|
| Wrong password, unknown or inactive account | Same 401 |
| Missing CSRF token | 403 |
| Old refresh token reused | Session revoked, then 401 |
| Password changed | Existing sessions stop working |
| Five wrong MFA codes | Challenge cleared, login required again |
| MFA key or library missing | 503, never password-only access |

## Rules to preserve

- No token in URLs, logs or browser storage.
- Signing in never grants tenant access.
- Replay revocation and failed MFA attempts commit even though the request is denied.
