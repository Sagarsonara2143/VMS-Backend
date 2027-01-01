# Flow: visitor registration and induction

**Actors:** company administrator, visitor, assigned guard, own host, registration services and PostgreSQL.

**Contracts:** [gate security](../contracts/gate-security.md), [registration and safety](../contracts/visitor-registration.md).

1. A company manager creates visitor types, purposes, versioned translated notices, branch/type policies and safety content. Development proposals remain unapproved by default.
2. An authorized manager rotates a gate registration reference. The previous reference immediately stops resolving.
3. The visitor presents the reference in a CSRF-protected POST. The backend resolves active paid company, branch and gate, then returns applicable configuration without a host directory.
4. The visitor selects a configured type/purpose and an applicable host through exact email lookup. Enabled optional fields and required private files are checked server-side.
5. Consent refusal creates no visitor record. Accepted/applicable consent and the visit commit together with immutable notice/policy references and assisting actor evidence.
6. The same request key returns the same visit on retry. A changed payload conflicts. Two concurrent identical submissions produce one visit.
7. Required induction starts against the latest applicable safety content in a selected language. Answer keys remain server-side. Progress resumes and cannot exceed elapsed video time.
8. A complete video permits a quiz attempt. The server checks answer count, score, acknowledgement and remaining attempts. An identical attempt-key retry returns the original result.
9. Passing records the content version, score, number and timestamp, then moves the visit to pending approval. A new current content version invalidates old completion for future transitions.
10. Future approval and gate-entry services must call `require_current_completion` in their locked transition. They are still pending and no pass/entry is granted by registration alone.

Assisted intake and safety actions use authenticated tenant routes. The server verifies current guard assignment/branch access or company management. Host pre-registration is restricted to the host's own active employment record. Actual authenticated assistance is recorded; self-service does not reuse a past assisting actor.

Expired paid access, inactive/reassigned gates, stale policies, missing consent, forged receipts and obsolete content stop the applicable operation. Missing isolation returns 503. Each public request uses a bounded throttle and CSRF.

React screens, browser acceptance, approved content, production uploads/cleanup, OTP and Steps 10–12 integration remain open.
