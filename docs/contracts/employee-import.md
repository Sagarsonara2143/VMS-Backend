# Employee CSV import

This implements the create-only import agreed in the Phase 1 follow-up: duplicate
employee codes are errors, never an instruction to update an existing employee.
Use the shared tenant **Employees and hosts → Import CSV** dialog to download the
template, select a file and review the server's results. Fields remain one per row.

## Template

```csv
name,code,branch_code,department_code,designation_code,email,mobile,is_host,status,is_active
Fixture Employee,EMP-001,HQ,OPS,HOST,fixture@example.org,5550100,true,active,true
```

Replace the example values with permitted records. The downloaded template contains
the header only. Save Excel files as **CSV UTF-8**; direct XLSX imports are not
implemented. Preserve codes and mobile numbers as text when editing spreadsheets.

All ten columns must appear exactly once, in any order. Matching ignores case and
treats spaces, underscores and hyphens equivalently: `Branch Code` and
`branch-code` both map to `branch_code`. Readable aliases include Full Name/Employee
Name → name, Employee Code → code, Work Email → email, Mobile Number/Phone Number →
mobile, Visitor Host/Host → is_host, Employment Status → status and Active →
is_active. Aliases resolving to the same field are rejected as duplicate columns.
Unknown fields, including tenant IDs, are still rejected.

Comma, semicolon and tab delimiters, Excel `sep=` declarations, UTF-8 BOM, quoted
cells and CRLF line endings are supported. Surrounding cell whitespace is trimmed.
Blank records are ignored. Limits are **100 nonblank data rows** and **256 KiB of
UTF-8 CSV text** per request.

- `name`, `code`, `email` and `mobile` follow the existing employee serializer.
- Branch, department and designation codes are matched case-insensitively within
  the authenticated actor's permitted active directory records. The department
  must belong to the selected branch. Internal IDs are not needed in the CSV.
- `is_host` and `is_active` accept the existing boolean serializer values; the
  template guidance recommends `true` and `false`.
- `status` is `active`, `leave` or `resigned`, matched case-insensitively during import. For example, `ACTIVE` is stored as `active`.
- Employee codes are unique per company, ignoring case, including inactive
  employees. Every occurrence of a repeated employee code within the file is
  rejected. No duplicate row wins by appearing first.

## HTTP contract

`POST /api/v1/tenants/{tenant_id}/employees/import/`

Use the existing Bearer/session contract and JSON body:

```json
{"csv":"name,code,branch_code,department_code,designation_code,email,mobile,is_host,status,is_active\r\n..."}
```

The body accepts only `csv`. There is no client-supplied actor, tenant field,
overwrite flag or arbitrary model mapping. A structurally valid file returns
HTTP 200 using the shared response envelope, with these fields inside `data`:

```json
{
  "total": 2,
  "created": 1,
  "rejected": 1,
  "errors": [{"row": 3, "errors": {"code": ["This employee code is already in use."]}}]
}
```

`created + rejected = total`. Each rejected record has one error entry with field
names and message arrays. Row numbers count CSV records, including blank records
and an optional Excel separator declaration. The header is normally row 1; with a
`sep=` declaration it is normally row 2. Quoted multiline cells remain a single
record. Source
names, emails, mobile numbers and entire CSV records are not returned in errors.

Malformed headers, extra columns, incorrect cell counts, unreadable CSV, empty
files and limit violations return HTTP 400 before any writes. Header errors name
missing/repeated canonical fields and unrecognized column positions without
echoing arbitrary CSV cells. Incorrect cell counts identify the source row and
expected column count. Expected field,
reference, duplicate and capacity failures are reported per row. A file with all
rows rejected still returns HTTP 200 and `created: 0`.

## Access, transactions and audit

Import requires the same active company membership and `organization.manage` or
`organization.branch` permission as employee maintenance. Branch operators can
import only into their assigned active branches. Every related record is scoped
on the backend. Importing an employee or setting `is_host` never creates an account,
membership or permission grant.

The existing tenant write lock serializes the batch with normal master/role
changes. A savepoint isolates each expected row failure; valid records commit
together when the request finishes. Validation, active-employee limits and audit
writes reuse the ordinary employee creation path. Unexpected exceptions before
commit roll back the batch. Existing employee records are never updated.

The source CSV is not persisted. Each created employee receives its normal master
audit event under the import request ID. Rejected rows have no employee or master
audit insert. The result summary is returned to the caller, not stored as a job.

Other responses follow the existing contract: 401 unauthenticated, 403 missing
permissions, 404 inaccessible company and 503 unavailable isolation. Imports are
limited to **10 requests per hour per authenticated actor**, with HTTP 429 and
Retry-After. This uses the existing development throttle cache.

## Client behavior and verification

The shared `FileUploader` provides drag-and-drop, keyboard-accessible browse,
selected-file name/size, replace/remove controls and inline validation. The same
component supports multiple attachments with configured file types, counts and
sizes. Selection alone does not upload or persist a file; the UI says Selected
until import is explicitly submitted. CSV header errors appear beside the selected
file. Required columns are available in an expandable help panel.
The dialog also fetches the first 25 active branches, departments and designations
in the actor's scope and displays their actual codes. Setup links open the relevant
directory; unavailable or inactive records still cannot be imported. Invalid
selections block submission while leaving browse/remove available. Server parsing
and permission checks remain authoritative.

The existing shared JSON client supports a per-request deadline; employee import
uses 60 seconds, while other requests keep their existing six-second default.
Imports are not automatically retried after network failures or timeouts. If the
outcome is uncertain, refresh employees before retrying. Reuploading an already
created code reports a duplicate and does not overwrite it. After a partial result,
correct and upload only rejected rows. The result footer has an enabled
**Import corrected CSV** action (or **Import another CSV** after full success).
It returns to a fresh file selection rather than silently resubmitting the previous
file. **Done** closes the result. Before a file is selected, a message explains why
the import submit action is disabled.

When no rows are created because directory references are unavailable, first create
or activate a branch, create a department inside it, and create a designation (or
ask an administrator for the required branch access). Copy those records' codes
into the CSV, then select the corrected file. The UI does not automatically create
missing master records or bypass permissions.

Twelve database-free API/parser tests passed. Seven PostgreSQL import checks
passed using temporary fixtures: partial success, duplicate preservation, scoped
references, capacity, permissions, unexpected-failure rollback and an HTTP round
trip with Excel-style semicolon CSV. The complete selected backend suite passed
71 database-free tests; the temporary PostgreSQL suite passed 20 checks. Frontend
type-check, lint, 77 tests and build passed. Browser file-selection, download and
drag-and-drop acceptance remain pending.

No package or schema changes are required. Gate QR, guard assignments and remaining
visitor masters are separate step 7 deliverables; this import does not close that
whole roadmap step.
