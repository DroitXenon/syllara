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


def test_tree():
    from syllara.models import FileEntry
    from syllara.report import format_tree

    entries = [
        FileEntry("u1", "Outline.pdf", "70017 Ledgers", "Admin"),
        FileEntry("u2", "L1.pdf", "70017 Ledgers", "Lecture"),
        FileEntry("u3", "L2.pdf", "70017 Ledgers", "Lecture"),
        FileEntry("u4", "notes.pdf", "70028 RL", ""),
    ]
    assert format_tree(entries) == (
        "70017 Ledgers (3 files)\n"
        "├── Admin\n"
        "│   └── Outline.pdf\n"
        "└── Lecture\n"
        "    ├── L1.pdf\n"
        "    └── L2.pdf\n"
        "\n"
        "70028 RL (1 file)\n"
        "└── notes.pdf\n"
        "\n"
        "4 files, all downloaded."
    )


def test_tree_marks_pending_files():
    from syllara.models import FileEntry
    from syllara.report import format_tree

    entries = [FileEntry("u1", "L1.pdf", "70017 Ledgers", "Lecture"), FileEntry("u2", "L2.pdf", "70017 Ledgers", "Lecture")]
    assert format_tree(entries, {"u2": "not downloaded"}) == (
        "70017 Ledgers (2 files, 1 not downloaded)\n"
        "└── Lecture\n"
        "    ├── L1.pdf\n"
        "    └── L2.pdf  [not downloaded]\n"
        "\n"
        "2 files, 1 not downloaded yet. Run `scientia check` to download them."
    )
