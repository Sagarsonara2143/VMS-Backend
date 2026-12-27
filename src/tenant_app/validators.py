"""Supported company time zones from the runtime's installed IANA database."""

from functools import lru_cache
from zoneinfo import available_timezones


@lru_cache(maxsize=1)
def company_timezones() -> tuple[str, ...]:
    """Exclude host-specific files that do not identify a portable time zone."""
    return tuple(sorted(available_timezones() - {"localtime", "posixrules"}))
