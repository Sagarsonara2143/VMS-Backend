"""Check documentation links, module coverage and the AI entry file size.

Uses only the standard library, so it runs without the project dependencies.
"""

import re
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
MAX_ENTRY_BYTES = 12 * 1024
FENCE = re.compile(r"^(\s*)(```|~~~).*?^\s*\2[^\S\n]*$", re.MULTILINE | re.DOTALL)
INLINE_CODE = re.compile(r"`[^`\n]*`")
LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)\)")
HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*$", re.MULTILINE)
EXTERNAL = ("http://", "https://", "mailto:")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def markdown_files() -> list[Path]:
    folders = [ROOT / name for name in ("docs", "project_docs", ".claude")]
    return sorted([*ROOT.glob("*.md"), *(file for folder in folders for file in folder.rglob("*.md"))])


def anchors(path: Path) -> set[str]:
    """Build GitHub-style heading anchors, including suffixes for repeats."""
    found: set[str] = set()
    for heading in HEADING.findall(FENCE.sub("", read(path))):
        text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading).lower()
        base = re.sub(r"[^\w\- ]", "", text).strip().replace(" ", "-")
        slug, number = base, 1
        while slug in found:
            slug, number = f"{base}-{number}", number + 1
        found.add(slug)
    return found


def link_problems(path: Path) -> list[str]:
    problems = []
    name = path.relative_to(ROOT).as_posix()
    for target in LINK.findall(INLINE_CODE.sub("", FENCE.sub("", read(path)))):
        if target.startswith(EXTERNAL):
            continue
        location, _, anchor = target.partition("#")
        linked = (path.parent / unquote(location)).resolve() if location else path
        if not linked.is_relative_to(ROOT):
            # A sibling checkout may be absent, so only check it when present.
            sibling = ROOT.parent / linked.relative_to(ROOT.parent).parts[0] if (
                linked.is_relative_to(ROOT.parent)
            ) else None
            if sibling is None or not sibling.exists():
                continue
        if not linked.exists():
            problems.append(f"{name}: broken link {target}")
        elif anchor and linked.suffix == ".md" and anchor not in anchors(linked):
            problems.append(f"{name}: missing heading {target}")
    return problems


def coverage_problems() -> list[str]:
    """Require every Django app to be described by at least one module document."""
    modules = "\n".join(read(path) for path in (ROOT / "docs" / "modules").glob("*.md"))
    return [
        f"docs/modules: no document covers src/{app.name}/"
        for app in sorted((ROOT / "src").glob("*_app"))
        if f"src/{app.name}/" not in modules
    ]


def main() -> int:
    files = markdown_files()
    problems = [problem for path in files for problem in link_problems(path)]
    problems += coverage_problems()
    size = len(read(ROOT / "AGENTS.md").encode("utf-8"))
    if size > MAX_ENTRY_BYTES:
        problems.append(f"AGENTS.md: {size} bytes exceeds {MAX_ENTRY_BYTES}. Move detail to a linked document.")
    if problems:
        print("\n".join(problems))
        return 1
    print(f"Documentation check passed for {len(files)} files.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
