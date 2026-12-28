"""Bounded platform plan queries."""

from ..constants import PAGE_SIZE
from ..models import Plan


def plans(page: int) -> tuple[list[Plan], bool]:
    offset = (page - 1) * PAGE_SIZE
    rows = list(Plan.objects.order_by("-created_at", "id")[offset:offset + PAGE_SIZE + 1])
    return rows[:PAGE_SIZE], len(rows) > PAGE_SIZE
