"""Django command-line entry point."""

import os
import sys


def main() -> None:
    """Use local settings unless the environment selects another profile."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
