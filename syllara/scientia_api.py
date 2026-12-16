"""List files through Scientia's JSON API (Imperial DoC), the same calls its web app makes."""

from __future__ import annotations

from datetime import date, datetime, timezone

from playwright.sync_api import BrowserContext

from .browser import SessionExpired
from .models import FileEntry
from .organizer import sanitize


def academic_year(today: date | None = None) -> str:
    """Scientia's year code: "2627" for Sep 2026 – Aug 2027."""
    today = today or date.today()
    start = today.year if today.month >= 9 else today.year - 1
    return f"{start % 100:02d}{(start + 1) % 100:02d}"


def parse_resources(items: list[dict], base_url: str, course: str) -> list[FileEntry]:
    """Turn /api/resources items into FileEntries. Links (e.g. Panopto) are skipped."""
    files = []
    for it in sorted(items, key=lambda i: (i.get("category") or "", i.get("index") or 0)):
        if it.get("type") != "file":
            continue
        files.append(FileEntry(
            url=f"{base_url}/api/resources/{it['id']}/file",
            name=it.get("title") or f"resource-{it['id']}",
            course=course,
            section=it.get("category") or "",
            # The storage path gets a fresh random prefix on every re-upload.
            remote_version=it.get("path") or "",
        ))
    return files


def _year_label(code: str) -> str:
    """"2425" -> "2024-25"."""
    if len(code) == 4 and code.isdigit():
        return f"20{code[:2]}-{code[2:]}"
    return code


def parse_past_papers(papers: list[dict], feedback: list[dict], base_url: str, course: str) -> list[FileEntry]:
    """Past papers and examiners' feedback, newest year first, each feedback after its paper."""
    rows = [(str(p.get("year", "")), 0, FileEntry(
        url=f"{base_url}/api/past-papers/{p['id']}/file",
        name=f"{_year_label(str(p.get('year', p['id'])))}.pdf",
        course=course, section="Past Papers")) for p in papers]
    rows += [(str(f.get("year", "")), 1, FileEntry(
        url=f"{base_url}/api/exams/{f['exam_id']}/feedback/single-file",
        name=f"{_year_label(str(f.get('year', f['exam_id'])))} feedback.pdf",
        course=course, section="Past Papers")) for f in feedback]
    rows.sort(key=lambda r: (r[0], -r[1]), reverse=True)
    return [entry for _, _, entry in rows]


def _visible(when: str | None, now: datetime) -> bool:
    if not when:
        return True
    try:
        return datetime.fromisoformat(when) <= now
    except ValueError:
        return True


def parse_exercises(items: list[dict], base_url: str, course: str, now: datetime | None = None) -> list[FileEntry]:
    """Exercise specs, supplementary files, model answers, your submissions and marker feedback.

    Each exercise gets its own folder: Exercises/<number> <title>/.
    """
    now = now or datetime.now(timezone.utc)
    files: list[FileEntry] = []
    for e in sorted(items, key=lambda i: i.get("number") or 0):
        n = e["number"]
        title = sanitize(str(e.get("title") or "").replace("/", "-"))
        section = f"Exercises/{n:02d} {title}".rstrip()
        api = f"{base_url}/api/{e['year']}/{e['module_code']}/exercises/{n}"

        def add(url: str, name: str, version) -> None:
            files.append(FileEntry(url=url, name=name, course=course, section=section,
                                   remote_version=str(version or "")))

        if e.get("spec"):
            add(f"{api}/spec", "Spec", e["spec"])
        if e.get("supplementary_file"):
            add(f"{api}/supplementary", "Supplementary", e["supplementary_file"])
        if e.get("model_answer") and _visible(e.get("model_answer_visible_on"), now):
            add(f"{api}/model-answer", "Model answer", e["model_answer"])
        for sub in e.get("submissions") or []:
            add(f"{api}/submissions/{sub['id']}/file",
                f"My submission - {sub.get('target_submission_file_name') or sub['id']}", sub.get("timestamp"))
        if fb := e.get("feedback"):
            add(f"{base_url}/api/distributions/{fb['distribution_id']}/feedback/{fb['id']}/file",
                "Feedback", fb.get("timestamp"))
    return files


def _get_json(ctx: BrowserContext, url: str):
    resp = ctx.request.get(url, timeout=60_000)
    if resp.status in (401, 403):
        raise SessionExpired(url)
    if not resp.ok:
        raise RuntimeError(f"GET {url} -> HTTP {resp.status}")
    return resp.json()


def list_files(ctx: BrowserContext, base_url: str, year: str, codes: list[str]) -> list[FileEntry]:
    """Every file on every tab of each module: Materials, Exercises and Past papers."""
    entries: list[FileEntry] = []
    for code in codes:
        try:
            module = _get_json(ctx, f"{base_url}/api/{year}/modules/{code}")
        except SessionExpired:
            raise
        except Exception:
            module = {}
        course = f"{code} {module['title']}" if module.get("title") else code
        registry = module.get("registry_code") or f"COMP{code}"

        items = _get_json(ctx, f"{base_url}/api/resources?year={year}&course={code}")
        entries.extend(parse_resources(items, base_url, course))
        exercises = _get_json(ctx, f"{base_url}/api/me/{year}/exercises?module_code={code}")
        entries.extend(parse_exercises(exercises, base_url, course))
        papers = _get_json(ctx, f"{base_url}/api/past-papers?module_code={code}")
        feedback = _get_json(ctx, f"{base_url}/api/feedback?registry_code={registry}")
        entries.extend(parse_past_papers(papers, feedback, base_url, course))
    return entries
