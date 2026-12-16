from datetime import date

from syllara.scientia_api import academic_year, parse_past_papers, parse_resources

ITEMS = [
    {"id": 3, "title": "Panopto", "category": "Lecture", "type": "link", "path": "https://panopto/x", "index": 0},
    {"id": 1, "title": "Lecture_1.pdf", "category": "Lecture", "type": "file", "path": "2627/70017/Lecture/aaLecture_1.pdf", "index": 1},
    {"id": 2, "title": "Module_Outline.pdf", "category": "Admin", "type": "file", "path": "2627/70017/Admin/bbModule_Outline.pdf", "index": 0},
]


def test_academic_year():
    assert academic_year(date(2026, 11, 16)) == "2627"
    assert academic_year(date(2027, 3, 1)) == "2627"
    assert academic_year(date(2027, 9, 1)) == "2728"
    assert academic_year(date(2099, 10, 1)) == "9900"


def test_parse_resources_files_only_with_sections_and_versions():
    files = parse_resources(ITEMS, "https://scientia.doc.ic.ac.uk", "70017 Ledgers")
    assert [(f.section, f.name, f.url, f.remote_version) for f in files] == [
        ("Admin", "Module_Outline.pdf", "https://scientia.doc.ic.ac.uk/api/resources/2/file", "2627/70017/Admin/bbModule_Outline.pdf"),
        ("Lecture", "Lecture_1.pdf", "https://scientia.doc.ic.ac.uk/api/resources/1/file", "2627/70017/Lecture/aaLecture_1.pdf"),
    ]
    assert {f.course for f in files} == {"70017 Ledgers"}


def test_parse_past_papers_newest_first_with_year_names():
    items = [{"id": 121, "module_code": "70017", "year": "2021"}, {"id": 42, "module_code": "70017", "year": "2425"}]
    files = parse_past_papers(items, "https://s", "70017 Ledgers")
    assert [(f.section, f.name, f.url) for f in files] == [
        ("Past Papers", "2024-25.pdf", "https://s/api/past-papers/42/file"),
        ("Past Papers", "2020-21.pdf", "https://s/api/past-papers/121/file"),
    ]
