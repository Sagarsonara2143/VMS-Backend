# Global account identity

Use one UUID account per email across VMS. Store the trimmed, lowercase address and use it as the Django login identifier. Preserve password whitespace. A unique email column and a canonical-format check protect direct database writes once the schema is applied.

Membership is separate and unique per user, including inactive memberships. Platform super admins manage companies without joining them. Signing in alone grants no access to a tenant, branch or visitor. The [company directory](../contracts/tenants.md) resolves active memberships separately. Every subsequent tenant operation must check membership again. The sign-in screen must not request a company code.

Before any schema change, establish whether the original username model has been deployed. If it has, review missing addresses and collisions after normalization, preserve UUIDs and plan a compatible transition before removing username. Never automatically merge identities. Verify uniqueness under concurrent inserts and rejected noncanonical writes on isolated PostgreSQL after migration approval.

The [development session API](../contracts/session.md) authenticates the global identity. It exposes no tenant data.

[Company onboarding](../contracts/onboarding.md) reserves one pending company per administrator email and invites the administrator after verified payment. Tenant administrators do not choose another user’s password.

Public company registration verifies the initial administrator email before reserving a global identity. A new account has an unusable password. Setup mail waits for activation and invitation resends require active membership. Existing credentials and tenant permissions stay unchanged.
