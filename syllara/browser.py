"""Persistent Playwright browser profile so SSO/MFA is done once by hand."""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator
from urllib.parse import urlparse

from playwright.sync_api import BrowserContext, Page, sync_playwright

from .config import HOME, PROFILE_DIR

# Chromium drops session cookies (no expiry) when the profile closes, so keep our own copy.
COOKIES_PATH = HOME / "cookies.json"

# Hosts/paths that mean we got bounced to an identity provider instead of Scientia.
_LOGIN_HINT = re.compile(
    r"login\.microsoftonline\.com|accounts\.google\.com|okta\.com|duosecurity\.com"
    r"|/(login|signin|sso|saml2?|idp|cas|shibboleth)(/|\?|$)",
    re.IGNORECASE,
)


class SessionExpired(Exception):
    """Scientia redirected to the SSO login page; the user needs to run `scientia login`."""


@contextmanager
def open_context(headless: bool = True) -> Iterator[BrowserContext]:
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            str(PROFILE_DIR),
            headless=headless,
            accept_downloads=True,
            viewport={"width": 1280, "height": 900},
        )
        if COOKIES_PATH.exists():
            ctx.add_cookies(json.loads(COOKIES_PATH.read_text()))
        try:
            yield ctx
            save_cookies(ctx)  # keep refreshed tokens
        finally:
            ctx.close()


def save_cookies(ctx: BrowserContext) -> None:
    COOKIES_PATH.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(COOKIES_PATH, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(ctx.cookies(), f)


def looks_like_login(url: str, base_url: str) -> bool:
    if urlparse(url).hostname != urlparse(base_url).hostname:
        return True
    return bool(_LOGIN_HINT.search(url))


def on_login_page(page: Page, base_url: str) -> bool:
    """True if redirected to an IdP, or the page shows a password field (in-app login form)."""
    if looks_like_login(page.url, base_url):
        return True
    return page.locator("input[type=password]").count() > 0


def open_portal(ctx: BrowserContext, base_url: str) -> Page:
    """Open Scientia's landing page, raising SessionExpired if we're not logged in."""
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto(base_url, wait_until="networkidle")
    if on_login_page(page, base_url):
        raise SessionExpired(page.url)
    return page


def interactive_login(base_url: str) -> bool:
    """Open a visible browser and wait for the user to log in. Returns True on success."""
    with open_context(headless=False) as ctx:
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(base_url, wait_until="networkidle")
        print("Log in to Scientia in the browser window (up to 5 minutes)...")
        deadline = time.monotonic() + 300
        while True:
            try:
                if not on_login_page(page, base_url):
                    break
            except Exception:
                pass  # page mid-navigation
            if time.monotonic() > deadline:
                print("Timed out waiting for login.")
                return False
            page.wait_for_timeout(1000)
        page.wait_for_load_state("networkidle")
        save_cookies(ctx)
        print(f"Logged in; session saved to {COOKIES_PATH}.")
        return True


def fetch_to_file(ctx: BrowserContext, url: str, dest: Path) -> tuple[str, int, dict[str, str]]:
    """Stream a file to `dest` using the logged-in session's cookies.

    Returns (sha256, size, lower-cased headers). Streams instead of buffering so large
    files (e.g. slide decks with embedded video) don't hit Playwright's body size limit.
    """
    cookie = "; ".join(f"{c['name']}={c['value']}" for c in ctx.cookies(url))
    req = urllib.request.Request(url, headers={"Cookie": cookie, "User-Agent": "syllara"})
    digest, size = hashlib.sha256(), 0
    try:
        resp = urllib.request.urlopen(req, timeout=120)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise SessionExpired(url) from e
        raise RuntimeError(f"GET {url} -> HTTP {e.code}") from e
    with resp, open(dest, "wb") as out:
        # Files may be served from a CDN on another host, so only treat known IdP/login URLs as expiry.
        if _LOGIN_HINT.search(resp.geturl()):
            raise SessionExpired(resp.geturl())
        while chunk := resp.read(1 << 20):
            digest.update(chunk)
            out.write(chunk)
            size += len(chunk)
        headers = {k.lower(): v for k, v in resp.headers.items()}
    return digest.hexdigest(), size, headers
