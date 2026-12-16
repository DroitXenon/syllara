"""The daily job: find new files, download, organize, record, notify."""

from __future__ import annotations

import hashlib
import logging
import mimetypes
import re
import shutil
from pathlib import Path
from typing import TextIO

from playwright.sync_api import BrowserContext

from . import mac_notify, notify
from .report import format_report
from .browser import SessionExpired, fetch_to_file, open_context
from .config import DB_PATH, HOME, Config
from .crawl import list_files
from .models import Downloaded, FileEntry
from .organizer import available_path, sanitize, target_path
from .store import Store
from .summarize import summarize

log = logging.getLogger(__name__)


def _with_extension(name: str, headers: dict[str, str]) -> str:
    """Use the server's filename/content-type when the link text has no extension."""
    if re.search(r"\.[A-Za-z0-9]{1,5}$", name):
        return name
    disp = headers.get("content-disposition", "")
    m = re.search(r"filename\*?=(?:UTF-8'')?\"?([^\";]+)", disp, re.IGNORECASE)
    if m and (ext := Path(m.group(1)).suffix):
        return name + ext
    ctype = headers.get("content-type", "").split(";")[0].strip()
    return name + (mimetypes.guess_extension(ctype) or "") if ctype and ctype != "text/html" else name


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def download_one(ctx: BrowserContext, conf: Config, store: Store, entry: FileEntry) -> Downloaded | None:
    partial_dir = HOME / "partial"  # outside download_root, which may be a synced folder
    partial_dir.mkdir(parents=True, exist_ok=True)
    tmp = partial_dir / hashlib.sha1(entry.url.encode()).hexdigest()
    try:
        return _download_one(ctx, conf, store, entry, tmp)
    finally:
        tmp.unlink(missing_ok=True)


def _download_one(ctx: BrowserContext, conf: Config, store: Store, entry: FileEntry, tmp: Path) -> Downloaded | None:
    digest, size, headers = fetch_to_file(ctx, entry.url, tmp)
    previous = store.get(entry.url)
    if previous is not None and previous["sha256"] == digest:
        store.touch_version(entry)
        return None

    entry = FileEntry(entry.url, sanitize(_with_extension(entry.name, headers)), entry.course,
                      entry.section, entry.remote_version)
    target = target_path(conf.download_root, entry)
    if target.exists() and _sha256_file(target) == digest:
        path = target  # already on disk (e.g. state DB was reset); don't write a duplicate
    else:
        path = available_path(target)
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(tmp, path)
        log.info("Saved %s", path)
    store.record(entry, path, digest, size)
    return Downloaded(entry, path, digest, size, updated=previous is not None, summary=summarize(path))


def run(conf: Config, db_path: Path = DB_PATH, alert: bool = True, out: TextIO | None = None) -> int:
    """Download new files. With `out`, print progress and a summary of new files there."""
    say = (lambda msg: print(msg, file=out, flush=True)) if out else (lambda msg: None)
    store = Store(db_path)
    downloaded: list[Downloaded] = []
    failures = 0
    try:
        with open_context() as ctx:
            say(f"Checking Scientia ({', '.join(conf.courses) or 'all modules'})...")
            entries = list_files(ctx, conf)
            log.info("Found %d files on Scientia", len(entries))
            pending = [e for e in entries if store.needs_download(e)]
            if pending:
                say(f"Downloading {len(pending)} file(s)...")
            for entry in pending:
                try:
                    if d := download_one(ctx, conf, store, entry):
                        downloaded.append(d)
                except SessionExpired:
                    raise
                except Exception as e:
                    failures += 1
                    log.warning("Failed to download %s: %s", entry.url, e)
    except SessionExpired as e:
        log.warning("Session expired (%s); run `scientia login`", e)
        say("Your Scientia login has expired. Run: scientia login")
        if alert and conf.notify == "mac":
            mac_notify.send("Scientia: login expired", "Run: scientia login")
        elif alert and conf.notify == "email":
            notify.send_relogin(conf.email, str(e))
        return 2
    finally:
        store.close()

    log.info("Downloaded %d new file(s), %d failure(s)", len(downloaded), failures)
    say("\n" + format_report(downloaded, failures, conf.download_root))
    if alert and conf.notify == "mac" and downloaded:
        mac_notify.send(*mac_notify.summary(downloaded), open_path=conf.download_root)
    elif alert and conf.notify == "email" and (downloaded or conf.email.send_when_empty):
        notify.send(conf.email, *notify.build_digest(downloaded))
        log.info("Digest emailed to %s", conf.email.to)
    return 1 if failures else 0
