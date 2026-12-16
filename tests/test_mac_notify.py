from pathlib import Path

from syllara.mac_notify import summary
from syllara.models import Downloaded, FileEntry


def dl(course, name):
    return Downloaded(FileEntry(url=name, name=name, course=course), Path("/S") / name, "h", 1, False)


def test_summary_counts_per_module_and_truncates_names():
    items = [dl("70017 Ledgers", "a.pdf"), dl("70017 Ledgers", "b.pdf"), dl("70028 RL", "c.pdf"), dl("70028 RL", "d.pdf")]
    assert summary(items) == ("Scientia: 4 new files", "70017 x2, 70028 x2: a.pdf, b.pdf, c.pdf, ...")


def test_summary_single():
    assert summary([dl("70028 RL", "c.pdf")]) == ("Scientia: 1 new file", "70028: c.pdf")
