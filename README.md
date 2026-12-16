# syllara

Checks Imperial DoC Scientia once a day, downloads new files from every tab of each module (Materials, Exercises,
Past papers) into `<download_root>/<code> <module>/<category>/`, and lists them in the terminal.

- **Materials:** one folder per Scientia category (Lecture, Tutorials, ...)
- **Exercises:** `Exercises/<nn> <title>/` with Spec, Supplementary, Model answer, your
  submissions and marker feedback (whichever exist)
- **Past Papers:** `2024-25.pdf` plus `2024-25 feedback.pdf` where examiners published feedback

## Setup

```sh
python3.12 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/playwright install chromium

mkdir -p ~/.syllara && cp config.example.toml ~/.syllara/config.toml
# edit ~/.syllara/config.toml: set courses to your module codes
```

## First run

```sh
.venv/bin/scientia login       # browser opens; log in to Scientia; it closes by itself
.venv/bin/scientia list        # all files it would download
.venv/bin/scientia test-notify # shows a test notification
.venv/bin/scientia check       # download new files and list them
.venv/bin/scientia check 70017 # only module 70017 (also works with list; several codes allowed)
```

## Notifications

By default `scientia check` only prints the new files. For scheduled runs, set
`[notify] method` in the config: `"mac"` (Notification Center), `"email"`
(Gmail SMTP using the `[email]` section and a Keychain password), or `"none"`.
Install `terminal-notifier` (`brew install terminal-notifier`) to make clicking the
notification open the download folder.

## Daily schedule (optional)

```sh
scripts/install-launchd.sh     # runs `scientia check` at 08:00; catches up after sleep
```

Logs: `~/.syllara/logs/`. If the session expires, you'll get a "login expired"
notification; run `scientia login` again.

## How it works

- **Source**: Scientia's JSON API (`source = "api"`); `source = "html"` with `scientia discover`
  is a generic page-scraping fallback.
- **Session**: a persistent Chromium profile in `~/.syllara/profile`, plus `~/.syllara/cookies.json`.
- **State**: `~/.syllara/state.db` (SQLite) records each downloaded URL and its SHA-256.
- **Changes**: if a known file's content changes, the new version is saved next to the old one
  as `name (YYYY-MM-DD).ext` and marked "updated" in the digest.
- **Summaries**: `syllara/summarize.py` is a stub to be replaced with Claude-API summaries later.

## Tests

```sh
.venv/bin/pytest
```
