"""Limits and columns for the employee CSV import contract."""

EMPLOYEE_IMPORT_MAX_ROWS = 100
EMPLOYEE_IMPORT_MAX_BYTES = 256 * 1024
EMPLOYEE_IMPORT_COLUMNS = (
    "name", "code", "branch_code", "department_code", "designation_code",
    "email", "mobile", "is_host", "status", "is_active",
)
