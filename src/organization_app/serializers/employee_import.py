"""Parse a bounded CSV completely before any employee changes are attempted."""

import csv
import re
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from io import StringIO

from rest_framework import serializers

from common.serializers import StrictInput
from ..constants import (
    EMPLOYEE_IMPORT_COLUMNS, EMPLOYEE_IMPORT_HEADER_ALIASES,
    EMPLOYEE_IMPORT_MAX_BYTES, EMPLOYEE_IMPORT_MAX_ROWS,
)


@dataclass(frozen=True)
class EmployeeImportRow:
    number: int
    fields: dict[str, str]


def _normalize_header(column: str) -> str:
    key = re.sub(r"[\s_-]+", "_", column.strip().casefold())
    return EMPLOYEE_IMPORT_HEADER_ALIASES.get(key, key)


def _csv_header(value: str) -> tuple[list[str], int, Iterator[list[str]]]:
    """Choose a supported separator using only the recognized header fields."""
    text = value.lstrip("\ufeff")
    first_line, separator, remainder = text.partition("\n")
    declaration = re.fullmatch(r"sep=(.)", first_line.strip(" \r"), flags=re.IGNORECASE)
    delimiters = [",", ";", "\t"]
    first_row = 1
    if declaration:
        if declaration[1] not in delimiters:
            raise serializers.ValidationError("Use comma, semicolon or tab-separated CSV.")
        delimiters = [declaration[1]]
        text = remainder if separator else ""
        first_row = 2
    candidates = []
    for delimiter in delimiters:
        reader = csv.reader(StringIO(text, newline=""), delimiter=delimiter, strict=True)
        try:
            for number, cells in enumerate(reader, start=first_row):
                if not any(cell.strip() for cell in cells):
                    continue
                header = [_normalize_header(cell) for cell in cells]
                score = sum(column in EMPLOYEE_IMPORT_COLUMNS for column in header)
                candidates.append((score, header, number, reader))
                break
        except csv.Error:
            continue
    if not candidates:
        raise serializers.ValidationError("Add the template header and at least one employee. Check CSV quoting.")
    _, header, number, reader = max(candidates, key=lambda candidate: candidate[0])
    counts = Counter(header)
    missing = [column for column in EMPLOYEE_IMPORT_COLUMNS if column not in counts]
    duplicates = [column for column in EMPLOYEE_IMPORT_COLUMNS if counts[column] > 1]
    unknown = [str(position) for position, column in enumerate(header, start=1) if column not in EMPLOYEE_IMPORT_COLUMNS]
    problems = []
    if missing:
        problems.append("Missing columns: " + ", ".join(missing) + ".")
    if duplicates:
        problems.append("Repeated columns: " + ", ".join(duplicates) + ".")
    if unknown:
        # Never echo arbitrary cells: a headerless file may start with PII.
        positions = ", ".join(unknown[:10])
        if len(unknown) > 10:
            positions += f" (and {len(unknown) - 10} more)"
        problems.append("Unrecognized column positions: " + positions + ".")
    if problems:
        raise serializers.ValidationError(" ".join(problems) + " Use the downloadable CSV template.")
    return header, number, reader


class EmployeeImportSerializer(StrictInput):
    csv = serializers.CharField(trim_whitespace=False, max_length=EMPLOYEE_IMPORT_MAX_BYTES)

    def validate_csv(self, value: str) -> list[EmployeeImportRow]:
        if len(value.encode("utf-8")) > EMPLOYEE_IMPORT_MAX_BYTES:
            raise serializers.ValidationError("Use a UTF-8 CSV file no larger than 256 KiB.")
        header, header_number, reader = _csv_header(value)
        try:
            rows = []
            for number, cells in enumerate(reader, start=header_number + 1):
                if not any(cell.strip() for cell in cells):
                    continue
                if len(cells) != len(header):
                    raise serializers.ValidationError(f"CSV row {number} has {len(cells)} cells; expected {len(header)}.")
                rows.append(EmployeeImportRow(number, dict(zip(header, (cell.strip() for cell in cells), strict=True))))
                if len(rows) > EMPLOYEE_IMPORT_MAX_ROWS:
                    raise serializers.ValidationError(f"Import at most {EMPLOYEE_IMPORT_MAX_ROWS} employees per file.")
        except csv.Error:
            raise serializers.ValidationError("The CSV could not be read. Check quoting and delimiters.") from None
        if not rows:
            raise serializers.ValidationError("Add at least one employee below the template header.")
        return rows
