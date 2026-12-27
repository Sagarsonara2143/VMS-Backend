"""Read single-line configuration for local development without shell evaluation."""

from pathlib import Path


def read_local_env(path: Path) -> dict[str, str]:
    """Preserve literal punctuation and strip optional matching outer quotes."""
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        return {}

    values = {}
    for number, line in enumerate(lines, start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.removeprefix("export ").partition("=")
        key = key.strip()
        if not separator or not key.isidentifier():
            raise ValueError(f"Invalid local environment entry on line {number}")
        value = value.strip()
        if value.startswith(("'", '"')):
            if len(value) < 2 or value[-1] != value[0]:
                raise ValueError(f"Invalid local environment quotes on line {number}")
            value = value[1:-1]
        values[key] = value
    return values
