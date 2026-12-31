# Module: user

**Code:** `src/user_app/`

## Purpose

Owns the global account, login sessions, MFA, password recovery and the account setup link. It does not own company membership or tenant permissions.

## Models

| Model | Purpose | Important constraints |
|---|---|---|
| `User` | Global account with email login and UUID key. There is no username | Unique email, stored trimmed and lowercase, enforced by a check constraint |
| `LoginSession` | Revocable session holding the current refresh ID and a fixed deadline | Bearer tokens are never stored |
| `Authenticator` | One TOTP factor per user with one outstanding challenge | Secret encrypted with `VMS_MFA_KEY` |
| `RecoveryCode` | One-use recovery codes | Only digests are stored |
| `AccountInvitation` | Marks an account that may set its first password | One per user |

## Services

| Function | Purpose |
|---|---|
| `session.login`, `session.verify_factor` | Authenticate, then issue a session or an MFA challenge |
| `session.rotate`, `session.logout`, `session.current_user` | Rotate, revoke, and recheck the session on every request |
| `factor.begin`, `factor.consume` | Create and consume an MFA challenge |
| `recovery.request_reset`, `recovery.reset_password` | Password reset |
| `invitations.reserve_applicant`, `invitations.invite_or_get`, `invitations.accept` | Reserve an applicant account, send and consume the setup link |

## Endpoints

All are under `/api/v1/auth/`.

| Method and path | Access | Contract |
|---|---|---|
| GET `csrf/` | Public | [Session](../contracts/session.md) |
| POST `login/`, `refresh/`, `logout/` | Public with CSRF | [Session](../contracts/session.md) |
| GET `me/` | Signed in | [Session](../contracts/session.md) |
| POST `forgot-password/`, `reset-password/`, `mfa/verify/` | Public with CSRF, throttled | [Recovery](../contracts/recovery.md) |
| POST `accept-invitation/` | Public with CSRF, throttled | [Onboarding](../contracts/onboarding.md#provisioning-and-invitations) |

These routes are mounted only when `BROWSER_AUTH_ENABLED` is true. Production settings turn it off.

## Depends on

- `common.mail` for email and `common.responses` for the MFA unavailable error.
- `tenant_app` to check active membership before resending a setup link, and to report `can_manage_companies` in `me/`.
- `billing_app` to report `can_manage_billing` in `me/`.

## Watch out for

- `BrowserEndpoint` in `views/session.py` is the base class for every public endpoint. It enforces CSRF before login. Other apps reuse it.
- Reusing an old refresh token revokes the session. The revocation must commit before the request is denied.
- Failed MFA attempts must also commit, so do not wrap `consume` in a transaction that rolls back on denial.
- Password changes invalidate sessions through `password_stamp`.
- Forgot password returns the same response for known and unknown emails. Keep it that way.
- Never fall back to password-only login when MFA tools or the key are unavailable. Return 503.

## Tests

`src/user_app/tests/`. `test_session.py` needs PostgreSQL. The others do not.
