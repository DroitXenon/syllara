"""macOS Notification Center alerts."""

from __future__ import annotations

import logging
import shutil
import subprocess
from collections import Counter
from pathlib import Path

from .models import Downloaded

log = logging.getLogger(__name__)


def summary(items: list[Downloaded]) -> tuple[str, str]:
    """Return (title, message), e.g. ("Scientia: 3 new files", "70017 x2, 70028 x1: Lecture_5.pdf, ...")."""
    n = len(items)
    title = f"Scientia: {n} new file{'s' if n != 1 else ''}"
    per_course = Counter(d.entry.course.split(" ", 1)[0] for d in items)
    courses = ", ".join(f"{c} x{k}" if k > 1 else c for c, k in per_course.items())
    names = ", ".join(d.path.name for d in items[:3]) + (", ..." if n > 3 else "")
    return title, f"{courses}: {names}"


def send(title: str, message: str, open_path: Path | None = None) -> None:
    """Show a notification. With terminal-notifier installed, clicking it opens `open_path`."""
    if notifier := shutil.which("terminal-notifier"):
        cmd = [notifier, "-title", title, "-message", message, "-group", "syllara"]
        if open_path:
            cmd += ["-open", open_path.as_uri()]
    else:
        script = "display notification (item 1 of argv) with title (item 2 of argv)"
        cmd = ["osascript", "-e", f"on run argv\n{script}\nend run", message, title]
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=10)
    except (subprocess.SubprocessError, OSError) as e:
        log.warning("Notification failed: %s", e)
