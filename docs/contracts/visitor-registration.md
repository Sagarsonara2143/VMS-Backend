# Visitor registration and safety API v1

This is the backend contract for development Steps 8–9. It follows the approved requirements supplied in the conversation and the existing Django Phase 1 plan. No tenant privacy wording, emergency procedure or safety quiz is seeded. The [shared response contract](responses.md) and [gate capability contract](gate-security.md) apply.

## Configuration

Use Bearer authentication under `/api/v1/tenants/{tenant_id}/`. Configuration requires `organization.manage`. Lists use `page`, `count`, `results`, `next`, and `previous`, with 25 records per page. Versions are immutable; publish a new version to change content. PATCH on a policy/content detail changes only `enabled`. Disabling the newest applicable version does not reactivate an older one.

| Path | Methods | Input |
|---|---|---|
| `visit-purposes/`, `{id}/` | Master CRUD | `name`, `code`, optional `description`, `is_active` |
| `visitor-types/`, `{id}/` | Master CRUD | `name`, `code`, `is_active` |
| `privacy-notices/` | GET, POST | `version`, language-to-text `translations`, `consent_required`, `approved` |
| `registration-policies/` | GET, POST | `branch_id`, `visitor_type_id`, `notice_id`, `version`, `fields`, `upload_limits`, `host_required`, `induction_required`, `mobile_otp_required`, `approved`, `enabled` |
| `registration-policies/{id}/` | PATCH | `enabled` only |
| `induction-content/` | GET, POST | `branch_id`, `visitor_type_id`, `version`, `translations`, `duration_seconds`, `pass_mark`, `max_attempts`, `approved`, `enabled` |
| `induction-content/{id}/` | PATCH | `enabled` only |

Required registration fields are full name, visitor type through the selected policy, purpose, visit date, and a host when configured. `fields` enables `mobile`, `company`, `email`, `photograph`, `identity_document`, `vehicle`, or `carried_items` with `optional` or `required`. Unconfigured data is rejected. No identity-number or Aadhaar field is accepted. There is no mandatory Aadhaar requirement.

Upload defaults are development proposals: photographs 2 MiB, identity documents 5 MiB, other documents 10 MiB. Policies can set smaller limits, with a server ceiling of 10 MiB. Photographs accept PNG/JPEG; other documents also accept PDF. Size, declared MIME and signatures are checked server-side. Files have random private storage keys and restrictive filesystem permissions. Original filenames and storage paths are not returned. Public upload requires the applicable notice, language and consent. A selected company manager can download a file through `registration-uploads/{id}/`; guard and foreign-company downloads are denied and downloads are audited.

Mobile OTP is deliberately unavailable until a delivery and verification integration is configured. Setting `mobile_otp_required=true` returns a field error; the server never silently skips verification.

`REGISTRATION_REQUIRES_APPROVAL` is true in production settings. Only approved notices, policies and induction content then participate. Development proposals are not production approval. Existing browser/business production routes remain disabled by the repository's production route gate.

## Public registration

All public actions are POST with CSRF and a 60/minute IP throttle. Tokens and receipts remain in request bodies/in memory, not URLs or logs.

| Path under `/api/v1/public/` | Input and result |
|---|---|
| `registration/form/` | `{token}`; returns configured visitor types/policy IDs, translated notices and active purposes; bounded to 25 types and 100 purposes |
| `registration/host/` | `{token, email}`; exact active host lookup in the resolved branch; no browsable host directory |
| `registration/upload/` | Multipart: `token`, `request_key`, `policy_id`, `category`, `file`, `consent`, `language`; returns private upload ID/category |
| `registration/submit/` | Registration input below plus `token`; returns `{id, state, receipt, created}` or `{state: consent_refused, created: false}` |

Registration input is `request_key` (UUID retry key), `policy_id`, `purpose_id`, optional `host_id`, `full_name`, `visit_date`, `details` (enabled text fields), `language`, and `consent`. The server resolves tenant, branch, gate, visitor type and current policy. Required document categories must already be uploaded using the same gate, policy and request key. Past dates are rejected.

The visit and its consent evidence commit together, retaining the exact policy/notice, consent timestamp, language and assisting actor. Consent refusal creates no visitor record. Identical retries return the original visit and receipt; changed data under the same key returns 409. Concurrent identical requests create one visit. HTTP 200 means processing completed: inspect `created` and `state`.

POST `visits/` under the tenant prefix uses the same registration input plus `gate_id` and `mode` (`assisted` or `pre_registered`). Company managers, currently assigned guards, and hosts pre-registering against their own active employment record are authorized server-side. Membership alone does not authorize assisted intake. The assisting actor is taken from the authenticated session.

## Safety induction

Each content translation includes `video_url` (HTTPS), `acknowledgement` text and `questions`. Each question has `prompt`, `options`, and its server-only `answer` index. Default duration is 180 seconds, pass mark 80%, maximum attempts 3. Supply five questions and English/Hindi/Gujarati translations for the proposed development scenario; content and languages are configurable. No fabricated safety material is installed.

| Public POST under `/api/v1/public/` | Input and result |
|---|---|
| `induction/start/` | `{receipt, language}`; returns current content/version, questions without answer keys, saved progress and attempt allowance |
| `induction/progress/` | `{receipt, progress_id, seconds}`; monotonic progress cannot exceed elapsed server time or video duration |
| `induction/attempt/` | `{receipt, progress_id, request_key, answers, acknowledged}`; evaluates score and acknowledgement on the server |

Authenticated assistance uses the same three paths under the tenant prefix. Current gate assignment/branch access or company management is required; actual assisting actor evidence is retained. Self-service attempts do not inherit a previous assisting actor. Replaying an identical attempt key does not consume another attempt; changing answers under the same key returns 409.

Required video completion is 100%. Incomplete video blocks the quiz. Exhausted attempts block further attempts. Passing requires the score threshold and explicit acknowledgement. Passing moves the visit to `pending_approval`; it never grants gate entry. A new current content version invalidates prior completion. The reusable `require_current_completion(visit)` must be called by future approval/entry transitions within their locked transaction. Those transitions do not yet exist.

Receipts are scoped to a stored digest. Every operation rechecks active paid company access, gate/branch validity and current content. Responses reveal no visitor profile. Elapsed-time validation is a playback integrity check, not proof of human attention.

## Errors, rollout and remaining work

Expect 400 for invalid fields, 401 for missing login on tenant routes, 403 for denied permissions/CSRF, 404 for foreign/unavailable records or invalid capabilities, 409 for changed configuration/retry conflicts, 429 for throttling, and 503 when isolation is unavailable. Errors use the shared envelope.

Review generated schema/RLS migrations and [runtime grants](../../scripts/database/grants/registration_induction.sql) before any application deployment. No application database migration has been applied. API journey, validation, authorization, concurrency and PostgreSQL isolation tests are permanent in `src/visitor_app/tests/`.

Pending: React configuration/intake/induction screens and browser acceptance, mobile OTP provider, production video hosting and legal/safety approval, malware scanning/storage encryption integration, pending-upload cleanup/retention, monthly visit/storage entitlement enforcement, and wiring induction guards into Steps 10–12. These gaps keep Steps 8–9 and the full Phase 1 plan open.
