from pathlib import Path

from syllara.models import Downloaded, FileEntry
from syllara.report import format_report


def dl(course, section, name, updated=False):
    return Downloaded(FileEntry(url=name, name=name, course=course, section=section),
                      Path("/C") / course / section / name, "h", 1, updated)


def test_report_groups_by_module():
    out = format_report([dl("70028 RL", "Lecture 8", "L8.pdf"), dl("70017 Ledgers", "Lecture", "L5.pdf", True)],
                        0, Path("/C"))
    assert out == (
        "2 new files:\n\n  70017 Ledgers\n    Lecture / L5.pdf  (updated)\n\n"
        "  70028 RL\n    Lecture 8 / L8.pdf\n\nSaved to /C"
    )


def test_report_nothing_new_with_failure():
    out = format_report([], 1, Path("/C"))
    assert out.startswith("No new files.\n\n1 file failed to download")
