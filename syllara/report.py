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


def format_tree(entries: list[FileEntry], pending: dict[str, str] | None = None) -> str:
    """Module -> category -> file tree, in the order Scientia lists them.

    `pending` maps a file URL to a marker (e.g. "not downloaded") shown after its name.
    """
    pending = pending or {}
    tree: dict[str, dict[str, list[FileEntry]]] = {}
    for e in entries:
        tree.setdefault(e.course, {}).setdefault(e.section, []).append(e)

    lines: list[str] = []
    for course, sections in tree.items():
        count = sum(len(files) for files in sections.values())
        waiting = sum(f.url in pending for files in sections.values() for f in files)
        extra = f", {waiting} not downloaded" if waiting else ""
        lines.append(f"{course} ({count} file{'s' if count != 1 else ''}{extra})")
        for i, (section, files) in enumerate(sections.items()):
            last_section = i == len(sections) - 1
            if section:
                lines.append(f"{'└── ' if last_section else '├── '}{section}")
                indent = "    " if last_section else "│   "
            else:
                indent = ""
            for j, f in enumerate(files):
                mark = f"  [{pending[f.url]}]" if f.url in pending else ""
                lines.append(f"{indent}{'└── ' if j == len(files) - 1 else '├── '}{f.name}{mark}")
        lines.append("")
    n, waiting = len(entries), sum(e.url in pending for e in entries)
    total = f"{n} file{'s' if n != 1 else ''}"
    if waiting:
        total += f", {waiting} not downloaded yet. Run `scientia check` to download them."
    else:
        total += ", all downloaded."
    return "\n".join(lines + [total])
