"""Plain-text summary of a check run, for the terminal."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from .models import Downloaded, FileEntry


def format_report(items: list[Downloaded], failures: int, root: Path) -> str:
    lines: list[str] = []
    if not items:
        lines.append("No new files.")
    else:
        n = len(items)
        lines.append(f"{n} new file{'s' if n != 1 else ''}:")
        by_course: dict[str, list[Downloaded]] = defaultdict(list)
        for d in items:
            by_course[d.entry.course].append(d)
        for course in sorted(by_course):
            lines.append(f"\n  {course}")
            for d in by_course[course]:
                where = f"{d.entry.section} / " if d.entry.section else ""
                tag = "  (updated)" if d.updated else ""
                lines.append(f"    {where}{d.path.name}{tag}")
        lines.append(f"\nSaved to {root}")
    if failures:
        lines.append(f"\n{failures} file{'s' if failures != 1 else ''} failed to download; "
                     "see ~/.syllara/logs/syllara.log. They will be retried next time.")
    return "\n".join(lines)


def format_tree(entries: list[FileEntry]) -> str:
    """Module -> category -> file tree, in the order Scientia lists them."""
    tree: dict[str, dict[str, list[str]]] = {}
    for e in entries:
        tree.setdefault(e.course, {}).setdefault(e.section, []).append(e.name)

    lines: list[str] = []
    for course, sections in tree.items():
        count = sum(len(names) for names in sections.values())
        lines.append(f"{course} ({count} file{'s' if count != 1 else ''})")
        for i, (section, names) in enumerate(sections.items()):
            last_section = i == len(sections) - 1
            if section:
                lines.append(f"{'└── ' if last_section else '├── '}{section}")
                indent = "    " if last_section else "│   "
            else:
                indent = ""
            for j, name in enumerate(names):
                lines.append(f"{indent}{'└── ' if j == len(names) - 1 else '├── '}{name}")
        lines.append("")
    n = len(entries)
    lines.append(f"{n} file{'s' if n != 1 else ''}")
    return "\n".join(lines)
