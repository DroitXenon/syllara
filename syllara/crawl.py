"""Walk Scientia in a logged-in browser context and list file entries."""

from __future__ import annotations

import logging
from urllib.parse import urljoin

from playwright.sync_api import BrowserContext, Page

from . import scientia_api
from .browser import SessionExpired, on_login_page, open_portal
from .config import Config
from .models import FileEntry
from .scraper import find_courses, find_files

log = logging.getLogger(__name__)


def _load(page: Page, url: str, base_url: str) -> str:
    page.goto(url, wait_until="networkidle")
    if on_login_page(page, base_url):
        raise SessionExpired(page.url)
    return page.content()


def list_courses(ctx: BrowserContext, conf: Config) -> dict[str, str]:
    page = open_portal(ctx, conf.base_url)
    sc = conf.scraper
    on_portal = sc.courses_url in ("", conf.base_url)
    html = page.content() if on_portal else _load(page, sc.courses_url, conf.base_url)
    return find_courses(html, page.url, sc.course_pattern, conf.courses or None)


def list_files(ctx: BrowserContext, conf: Config) -> list[FileEntry]:
    if conf.source == "api":
        if not conf.courses:
            raise SystemExit("Set [scientia].courses to your module codes, e.g. [\"70017\"].")
        open_portal(ctx, conf.base_url)  # raises SessionExpired if logged out
        year = conf.year or scientia_api.academic_year()
        return scientia_api.list_files(ctx, conf.base_url, year, conf.courses)

    courses = list_courses(ctx, conf)
    if not courses:
        log.warning("No courses matched; check [scraper].course_pattern with `scientia discover`.")
    page = ctx.pages[0]
    entries: dict[str, FileEntry] = {}
    for name, url in courses.items():
        root = url.rstrip("/")
        pages = [url] + [urljoin(root + "/", sub) for sub in conf.scraper.course_subpaths
                         if not root.endswith("/" + sub.strip("/"))]
        for page_url in pages:
            try:
                html = _load(page, page_url, conf.base_url)
            except SessionExpired:
                raise
            except Exception as e:  # one broken course page shouldn't stop the run
                log.warning("Could not load %s: %s", page_url, e)
                continue
            for f in find_files(html, page.url, name, conf.scraper.file_pattern):
                entries.setdefault(f.url, f)
    return list(entries.values())
