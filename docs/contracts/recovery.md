# Development account recovery and MFA

All JSON responses use the [shared response contract](responses.md). Success fields below are inside `data`.

Use the [browser session contract](session.md) for CSRF and cookies. Every endpoint below requires POST with JSON under `/api/v1/auth/`. Production authentication remains disabled.

| Route | Request | Result |
|---|---|---|
| forgot-password/ | email | 202 with accepted=true for any syntactically valid email. Eligible users receive a link. |
| reset-password/ | uid, token, new_password | 200 with empty data after validation and revocation. Invalid proof or rejected password returns 400. |
| login/ | email, password, optional enroll=true | 202 with challenge when MFA is needed. Initial enrollment also returns setup_key. No session is issued at this stage. |
| mfa/verify/ | challenge, code | 200 with access, refresh and an HttpOnly refresh cookie. First enrollment also returns recovery_codes once. Invalid or consumed proof returns 401. |

Pending [administrator invitations](onboarding.md) use a separate one-use setup proof. Forgot password resends a setup link while their password is unusable.

## Local prerequisites

- The user, authenticator, recovery code and session schema must be reviewed and migrated before testing login or reset. Task 4 adds two tables and LoginSession.mfa_verified. Existing local authentication also uses this schema.
- Password reset and invitation emails include an HTML action button and the complete fallback link in HTML and plain text. Choose [Gmail SMTP, private console preview or a local mail catcher](../local-mail.md). Use synthetic accounts and only authorized recipient addresses. If SMTP is unavailable the response stays generic and the server logs a delivery warning. Delivery is synchronous and can expose timing differences. Use a reliable asynchronous mail service before rollout.
- VMS_FRONTEND_ORIGIN accepts http://localhost:5173 or http://127.0.0.1:5173. Use the same origin as the Vite app. The link carries the proof in a fragment which the page removes immediately. Open the link in a new page. Password changes invalidate the 30-minute proof, outstanding challenges and existing sessions. They preserve enrolled MFA.
- PyOTP and cryptography are declared in requirements.txt. Supply VMS_MFA_KEY as a dedicated Fernet key generated with Fernet.generate_key(). Keep it in protected local configuration and preserve it across restarts. Losing this key can lock out enrolled users. Never send real keys, links or codes to logs, tickets or chat.
- VMS_REQUIRE_STAFF_MFA defaults to false. Enabling it requires first-time enrollment for Django staff and superusers and rejects their password-only sessions. Enrollment is also available through the first-time setup checkbox. Tenant and provider MFA enforcement remain separate from the current [role permissions](roles.md).
- Enter the setup key in a time-based authenticator. Use the current six-digit code. The challenge lasts five minutes and permits five failed verifications. Each login replaces the previous challenge. A time step is accepted once. Enrollment revokes earlier sessions. Store the eight one-use recovery codes privately. The service stores only their digests.
- Recovery requests and resets share a five-per-minute local throttle. Verification allows ten attempts per minute per direct peer. HTTP 429 indicates throttling. Missing MFA dependencies or invalid key configuration returns 503 when MFA is needed. No password-only fallback is allowed for an enrolled account.

## Remaining verification

Use isolated PostgreSQL and a synthetic mailbox to verify reset expiry, repeated reset, simultaneous submissions, revoked sessions, staff enforcement, encrypted enrollment, replay rejection, recovery-code reuse, throttling and browser recovery after reload. Real deployment needs an approved key rotation and factor recovery procedure, trusted enrollment policy, audit and shared abuse controls.

For [public company applicants](onboarding.md), a reserved identity alone cannot receive a setup link through Forgot password. Resends require an outstanding invitation and an active company membership under directory RLS.
