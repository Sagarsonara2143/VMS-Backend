# Module: visitor registration, privacy and induction

**Code:** `src/visitor_app/`, `src/privacy_app/`, `src/induction_app/`.

## Purpose and dependencies

Tenant-configured visitor intake and versioned safety evidence build on existing organization masters, current role grants, paid company membership and gate capabilities. The backend remains Django. The absent NodeJS/v1.1 reference files were replaced by the existing Django plan and the user's detailed development requirements with explicit approval.

## Models

| Owner | Models and responsibility |
|---|---|
| Privacy | `PrivacyNotice`: immutable version, translated notice, consent requirement, approval state and creator evidence |
| Visitors | `VisitorType`, `RegistrationPolicy`, `Visit`, `ConsentEvidence`, private `RegistrationUpload`, append-only `RegistrationEvent` |
| Induction | `InductionContent`, `InductionProgress`, append-only `InductionAttempt` |

Policies bind a branch/type to a notice and configured fields. Visits retain their exact policy, purpose, host, gate, consent and assisting actor. Only allowed optional details are accepted; identity numbers are excluded. Uploads use private random keys. No file-serving media route exists.

## Services and endpoints

`visitor_app.services.registration` owns configuration publication, current-version selection, scoped intake, consent, retry identity and receipt scope. `uploads` owns bounded private storage and authenticated downloads. `induction_app.services.induction` owns content, video timing, server-assessed quizzes and the transition prerequisite `require_current_completion`.

See the [HTTP contract](../contracts/visitor-registration.md) and [OpenAPI extension](../contracts/phase1-registration-v1.openapi.json). Views validate strict serializers and call services. No provider network calls occur inside transactions.

## Isolation and transactions

All new tables use enabled and forced RLS. Ordinary operations also filter `tenant_id`; composite foreign keys constrain related tenant IDs. Administrative writes use `authorized`/`master_scope` and the existing company advisory lock. Public intake first validates a signed current gate reference, resolves its tenant/branch/gate server-side, verifies paid access, and opens a transaction-local scope. Induction uses a stored receipt digest, rechecks eligibility and serializes mutations. Scope ends with the transaction.

Guard actions require a current explicit gate assignment, active branch access and `security.gate`. Host pre-registration resolves the host from an active employment email matching the authenticated member. Uploaded documents require company management to download. Audit rows retain identifiers/action/timing, not names, notice text, tokens, answers or filenames.

Registration and consent commit together. Same-key retries return one visit, including concurrent requests. Attempt keys prevent retries consuming extra quiz attempts. Audit failures roll back database writes; failed upload transactions remove the newly saved file. Missing RLS fails closed.

## Production state and remaining work

Only approved configuration participates when production approval enforcement is enabled. No legal/safety content is seeded, and existing production route gating remains in place. Mobile OTP is rejected until its provider is implemented. React screens, actual browser/video integration, production storage/cleanup, visit/storage entitlement enforcement and approval/entry consumers remain pending. The Phase 1 steps therefore remain open.

## Tests

`src/visitor_app/tests/test_validation.py` covers strict bounded inputs. `test_registration.py` exercises the full registration-to-induction API journey, configuration scope, consent refusal, rollback, private uploads, host/guard access, stale content, retries and concurrent registration on PostgreSQL. Gate capability tests are in `src/gate_app/tests/test_security.py`. These do not replace browser acceptance or verification under the narrower deployment runtime grants.
