"""Limits and columns for the employee CSV import contract."""

EMPLOYEE_IMPORT_MAX_ROWS = 100
EMPLOYEE_IMPORT_MAX_BYTES = 256 * 1024
EMPLOYEE_IMPORT_COLUMNS = (
    "name", "code", "branch_code", "department_code", "designation_code",
    "email", "mobile", "is_host", "status", "is_active",
)
EMPLOYEE_IMPORT_HEADER_ALIASES = {
    "employee_name": "name", "full_name": "name", "fullname": "name",
    "employee_code": "code", "work_email": "email",
    "mobile_number": "mobile", "phone_number": "mobile",
    "visitor_host": "is_host", "host": "is_host",
    "employment_status": "status", "active": "is_active",
}
