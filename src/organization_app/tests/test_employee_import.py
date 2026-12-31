"""Bounded CSV parsing, import HTTP contract and denial behavior."""

import csv
from io import StringIO
from unittest.mock import patch
from uuid import uuid4

from django.core.cache import cache
from django.test import SimpleTestCase
from rest_framework.test import APIClient

from src.role_app.exception import RoleAccessDenied
from src.user_app.models import User
from ..constants import EMPLOYEE_IMPORT_COLUMNS, EMPLOYEE_IMPORT_MAX_ROWS
from ..serializers.employee_import import EmployeeImportSerializer


def csv_file(rows: list[list[str]], header=EMPLOYEE_IMPORT_COLUMNS, delimiter=",") -> str:
    output = StringIO(newline="")
    writer = csv.writer(output, delimiter=delimiter)
    writer.writerow(header)
    writer.writerows(rows)
    return output.getvalue()


class EmployeeImportTests(SimpleTestCase):
    def setUp(self) -> None:
        cache.clear()
        self.addCleanup(cache.clear)
        self.client = APIClient()
        self.user = User(email="fixture@example.org")
        self.client.force_authenticate(self.user)
        self.tenant = uuid4()
        self.url = f"/api/v1/tenants/{self.tenant}/employees/import/"
        self.row = ["Fixture, Employee", "EMP-1", "HQ", "OPS", "HOST", "fixture@example.org", "1234567", "true", "active", "true"]

    def test_bom_quotes_and_blank_lines_preserve_row_numbers(self) -> None:
        data = "\ufeff" + csv_file([[], self.row])
        form = EmployeeImportSerializer(data={"csv": data})
        self.assertTrue(form.is_valid(), form.errors)
        row = form.validated_data["csv"][0]
        self.assertEqual(row.number, 3)
        self.assertEqual(row.fields["name"], "Fixture, Employee")

    def test_malformed_headers_and_empty_files_are_rejected(self) -> None:
        for data in ("", csv_file([]), csv_file([self.row], header=["code"] * 10),
                     csv_file([self.row[:-1]]), csv_file([self.row], header=[*EMPLOYEE_IMPORT_COLUMNS, "tenant_id"]),
                     csv_file([]) + '"unterminated'):
            with self.subTest(data_length=len(data)):
                form = EmployeeImportSerializer(data={"csv": data})
                self.assertFalse(form.is_valid())

    def test_row_and_byte_limits(self) -> None:
        for data in (csv_file([self.row] * (EMPLOYEE_IMPORT_MAX_ROWS + 1)), "é" * (256 * 1024)):
            form = EmployeeImportSerializer(data={"csv": data})
            self.assertFalse(form.is_valid())
        form = EmployeeImportSerializer(data={"csv": csv_file([self.row] * EMPLOYEE_IMPORT_MAX_ROWS)})
        self.assertTrue(form.is_valid(), form.errors)

    def test_excel_delimiters_and_readable_column_names(self) -> None:
        header = ["Full Name", "Employee Code", "Branch-Code", "Department Code", "Designation Code",
                  "Work Email", "Mobile Number", "Visitor Host", "Employment Status", "Active"]
        for delimiter in (",", ";", "\t"):
            with self.subTest(delimiter=delimiter):
                form = EmployeeImportSerializer(data={"csv": csv_file([self.row], header=header, delimiter=delimiter)})
                self.assertTrue(form.is_valid(), form.errors)
                self.assertEqual(form.validated_data["csv"][0].fields["code"], "EMP-1")
                self.assertEqual(form.validated_data["csv"][0].fields["name"], "Fixture, Employee")

    def test_excel_separator_declaration_and_leading_blank_records(self) -> None:
        for delimiter in (",", ";", "\t"):
            data = "\ufeffsep=" + delimiter + "\r\n\r\n" + csv_file([self.row], delimiter=delimiter)
            form = EmployeeImportSerializer(data={"csv": data})
            self.assertTrue(form.is_valid(), form.errors)
            self.assertEqual(form.validated_data["csv"][0].number, 4)

    def test_header_errors_identify_missing_and_duplicate_columns_without_echoing_cells(self) -> None:
        header = list(EMPLOYEE_IMPORT_COLUMNS)
        header[4] = "private@example.org"
        form = EmployeeImportSerializer(data={"csv": csv_file([self.row], header=header)})
        self.assertFalse(form.is_valid())
        self.assertIn("Missing columns: designation_code", str(form.errors))
        self.assertIn("Unrecognized column positions: 5", str(form.errors))
        self.assertNotIn("private@example.org", str(form.errors))
        header[4] = "designation_code"
        header[0] = "Employee Code"
        form = EmployeeImportSerializer(data={"csv": csv_file([self.row], header=header)})
        self.assertFalse(form.is_valid())
        self.assertIn("Repeated columns: code", str(form.errors))

    def test_bad_cell_count_reports_source_row_and_expected_columns(self) -> None:
        form = EmployeeImportSerializer(data={"csv": csv_file([[], self.row[:-1]])})
        self.assertFalse(form.is_valid())
        self.assertIn("CSV row 3 has 9 cells; expected 10", str(form.errors))

    def test_separator_declaration_does_not_accept_unsupported_formats(self) -> None:
        form = EmployeeImportSerializer(data={"csv": "sep=|\r\n" + csv_file([self.row])})
        self.assertFalse(form.is_valid())

    def test_anonymous_and_permission_denials(self) -> None:
        self.assertEqual(APIClient().post(self.url, {"csv": csv_file([self.row])}, format="json").status_code, 401)
        with patch("src.organization_app.services.masters.import_employees", side_effect=RoleAccessDenied):
            response = self.client.post(self.url, {"csv": csv_file([self.row])}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_invalid_payload_never_invokes_import(self) -> None:
        with patch("src.organization_app.services.masters.import_employees") as run:
            for body in ({"csv": "bad"}, {"csv": csv_file([self.row]), "tenant_id": str(uuid4())}):
                self.assertEqual(self.client.post(self.url, body, format="json").status_code, 400)
        run.assert_not_called()

    def test_result_and_actor_contract(self) -> None:
        result = {"total": 1, "created": 0, "rejected": 1, "errors": [{"row": 2, "errors": {"code": ["Already in use."]}}]}
        with patch("src.organization_app.services.masters.import_employees", return_value=result) as run:
            response = self.client.post(self.url, {"csv": csv_file([self.row])}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"], result)
        self.assertEqual(run.call_args.args[0].user_id, self.user.pk)
        self.assertEqual(run.call_args.args[0].tenant_id, self.tenant)
        self.assertIn("no-store", response["Cache-Control"])

    def test_import_is_throttled_per_actor(self) -> None:
        result = {"total": 1, "created": 1, "rejected": 0, "errors": []}
        with patch("src.organization_app.services.masters.import_employees", return_value=result) as run:
            for _ in range(10):
                self.assertEqual(self.client.post(self.url, {"csv": csv_file([self.row])}, format="json").status_code, 200)
            response = self.client.post(self.url, {"csv": csv_file([self.row])}, format="json")
        self.assertEqual(response.status_code, 429)
        self.assertEqual(run.call_count, 10)
        self.assertIn("Retry-After", response)
