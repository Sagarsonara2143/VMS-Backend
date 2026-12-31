---
description: Verify the change, update documents and write the log entry
---

Finish the current task. Do not skip a step silently.

1. Review `git status` and `git diff`. Point out unrelated changes and leave them untouched.
2. Work through `docs/templates/change-update-checklist.md`.
3. Run `python manage.py check`, `ruff check .` and the relevant tests from `docs/testing/README.md`. Include the `postgres` tests when queries, tenant scope, constraints or transactions changed. Record the actual output. If a required test is missing, fails or cannot run, stop and report the task as not complete, with the reason.
4. Update the affected module, flow and contract documents.
5. Add an entry at the top of the entries in `docs/doc-update-log.md`, using its template.
6. Run `python scripts/check_docs.py` and fix every problem it reports.
7. Give the final report described in `AGENTS.md`. Share migration commands instead of running them. Do not commit unless asked.
