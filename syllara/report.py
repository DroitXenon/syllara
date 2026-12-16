"""Plain-text summary of a check run, for the terminal."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from .models import Downloaded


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
