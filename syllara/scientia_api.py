"""List files through Scientia's JSON API (Imperial DoC), the same calls its web app makes."""

from __future__ import annotations

from datetime import date

from playwright.sync_api import BrowserContext

from .browser import SessionExpired
from .models import FileEntry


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


def parse_past_papers(items: list[dict], base_url: str, course: str) -> list[FileEntry]:
    """Turn /api/past-papers items into FileEntries, newest year first."""
    papers = sorted(items, key=lambda i: str(i.get("year", "")), reverse=True)
    return [
        FileEntry(
            url=f"{base_url}/api/past-papers/{it['id']}/file",
            name=f"{_year_label(str(it.get('year', it['id'])))}.pdf",
            course=course,
            section="Past Papers",
        )
        for it in papers
    ]


def _get_json(ctx: BrowserContext, url: str):
    resp = ctx.request.get(url, timeout=60_000)
    if resp.status in (401, 403):
        raise SessionExpired(url)
    if not resp.ok:
        raise RuntimeError(f"GET {url} -> HTTP {resp.status}")
    return resp.json()


def module_title(ctx: BrowserContext, base_url: str, year: str, code: str) -> str:
    try:
        title = _get_json(ctx, f"{base_url}/api/{year}/modules/{code}").get("title")
    except SessionExpired:
        raise
    except Exception:
        title = None
    return f"{code} {title}" if title else code


def list_files(ctx: BrowserContext, base_url: str, year: str, codes: list[str]) -> list[FileEntry]:
    entries: list[FileEntry] = []
    for code in codes:
        course = module_title(ctx, base_url, year, code)
        items = _get_json(ctx, f"{base_url}/api/resources?year={year}&course={code}")
        entries.extend(parse_resources(items, base_url, course))
        papers = _get_json(ctx, f"{base_url}/api/past-papers?module_code={code}")
        entries.extend(parse_past_papers(papers, base_url, course))
    return entries
