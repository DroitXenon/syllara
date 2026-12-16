from datetime import date

from datetime import datetime, timezone

from syllara.scientia_api import academic_year, parse_exercises, parse_past_papers, parse_resources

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


def test_parse_past_papers_with_feedback_newest_first():
    papers = [{"id": 121, "module_code": "70017", "year": "2021"}, {"id": 42, "module_code": "70017", "year": "2425"}]
    feedback = [{"year": "2425", "registry_code": "COMP70017", "exam_id": 7}]
    files = parse_past_papers(papers, feedback, "https://s", "70017 Ledgers")
    assert [(f.section, f.name, f.url) for f in files] == [
        ("Past Papers", "2024-25.pdf", "https://s/api/past-papers/42/file"),
        ("Past Papers", "2024-25 feedback.pdf", "https://s/api/exams/7/feedback/single-file"),
        ("Past Papers", "2020-21.pdf", "https://s/api/past-papers/121/file"),
    ]


def test_parse_exercises_all_file_kinds():
    now = datetime(2026, 12, 16, tzinfo=timezone.utc)
    items = [
        {"id": 2, "year": "2627", "module_code": "70028", "number": 2, "title": "GPU / Papers",
         "spec": "t1", "supplementary_file": None, "model_answer": "m",
         "model_answer_visible_on": "2027-01-01T00:00:00+00:00", "submissions": [], "feedback": None},
        {"id": 1, "year": "2627", "module_code": "70028", "number": 1, "title": "MDPs",
         "spec": "t0", "supplementary_file": "s", "model_answer": "m", "model_answer_visible_on": None,
         "submissions": [{"id": 9, "target_submission_file_name": "submission.zip", "timestamp": "ts"}],
         "feedback": {"distribution_id": 5, "id": 6, "timestamp": "fts"}},
    ]
    files = parse_exercises(items, "https://s", "70028 RL", now)
    api = "https://s/api/2627/70028/exercises"
    assert [(f.section, f.name, f.url) for f in files] == [
        ("Exercises/01 MDPs", "Spec", f"{api}/1/spec"),
        ("Exercises/01 MDPs", "Supplementary", f"{api}/1/supplementary"),
        ("Exercises/01 MDPs", "Model answer", f"{api}/1/model-answer"),
        ("Exercises/01 MDPs", "My submission - submission.zip", f"{api}/1/submissions/9/file"),
        ("Exercises/01 MDPs", "Feedback", "https://s/api/distributions/5/feedback/6/file"),
        ("Exercises/02 GPU - Papers", "Spec", f"{api}/2/spec"),  # model answer not visible yet
    ]
