"""Parse a bounded CSV completely before any employee changes are attempted."""

import csv
from dataclasses import dataclass
from io import StringIO

from rest_framework import serializers

from common.serializers import StrictInput
from ..constants import EMPLOYEE_IMPORT_COLUMNS, EMPLOYEE_IMPORT_MAX_BYTES, EMPLOYEE_IMPORT_MAX_ROWS


@dataclass(frozen=True)
class EmployeeImportRow:
    number: int
    fields: dict[str, str]


class EmployeeImportSerializer(StrictInput):
    csv = serializers.CharField(trim_whitespace=False, max_length=EMPLOYEE_IMPORT_MAX_BYTES)

    def validate_csv(self, value: str) -> list[EmployeeImportRow]:
        if len(value.encode("utf-8")) > EMPLOYEE_IMPORT_MAX_BYTES:
            raise serializers.ValidationError("Use a UTF-8 CSV file no larger than 256 KiB.")
        reader = csv.reader(StringIO(value.lstrip("\ufeff"), newline=""), strict=True)
        try:
            header = [column.strip() for column in next(reader, [])]
            if len(header) != len(EMPLOYEE_IMPORT_COLUMNS) or set(header) != set(EMPLOYEE_IMPORT_COLUMNS):
                raise serializers.ValidationError("Use the employee template columns exactly once each.")
            rows = []
            for number, cells in enumerate(reader, start=2):
                if not cells:
                    continue
                if len(cells) != len(header):
                    raise serializers.ValidationError("Every CSV row must contain all template columns.")
                rows.append(EmployeeImportRow(number, dict(zip(header, (cell.strip() for cell in cells)))))
                if len(rows) > EMPLOYEE_IMPORT_MAX_ROWS:
                    raise serializers.ValidationError(f"Import at most {EMPLOYEE_IMPORT_MAX_ROWS} employees per file.")
        except csv.Error:
            raise serializers.ValidationError("The CSV could not be read. Check quoting and delimiters.") from None
        if not rows:
            raise serializers.ValidationError("Add at least one employee below the template header.")
        return rows
