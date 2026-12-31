"""Mark database tests so the rest can run without PostgreSQL."""

import pytest
from django.test import TransactionTestCase


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Django's TestCase and TransactionTestCase use the database. SimpleTestCase cannot."""
    for item in items:
        owner = getattr(item, "cls", None)
        uses_database = owner is not None and issubclass(owner, TransactionTestCase)
        if uses_database or item.get_closest_marker("django_db"):
            item.add_marker("postgres")
