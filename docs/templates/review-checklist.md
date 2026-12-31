# Review checklist

**Access**
- Is every endpoint authenticated, or deliberately public with a throttle and CSRF check?
- Does tenant work go through `authorized(...)` before the first query?
- Are IDs from the body and URL resolved through a scoped query?
- Can an actor grant themselves or others more than they hold?
- Do error differences reveal whether an account, company or record exists?

**Data integrity**
- Do related writes and audit events commit together?
- Are locks taken in a consistent order, with no network call while they are held?
- Is a repeated request, webhook or double click harmless?
- Does the database enforce the rule, or only the application?
- Can a lazy queryset escape the transaction that holds its scope?

**Payments**
- Is access granted only from verified Stripe state, never from a redirect or client value?
- Do amount, currency, interval and order match the stored plan?

**Schema**
- Is the change in a new migration, with a dependency order that works?
- Does each new tenant table have RLS enabled and forced, policies and runtime grants?
- Will the migration lock a large table or break the running version?

**Structure**
- Are responsibilities in the right layer, with no duplicate helper?
- Are imports between apps limited to services, selectors, enums and exceptions?

**API and evidence**
- Does the response follow the shared contract, and is the contract document current?
- Do tests cover denial and other-tenant access, not only success?
