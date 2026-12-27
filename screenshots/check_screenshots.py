"""Fail a pull request whose diff touches UI files but whose body shows no image (ADR 0011)."""

import json
import os
import re
import sys
import urllib.request
from pathlib import Path

PAGE = 100
DEFAULT_UI_FILES = r"\.(vue|svelte|tsx|jsx|css|scss|sass|less|html)$"
IMAGE = re.compile(
    r"!\[[^\]]*\]\(\s*\S"  # markdown image
    r"|<img\b[^>]*\bsrc\s*="  # HTML image
    r"|https://github\.com/user-attachments/\S+"  # a drag-and-drop upload
    r"|https?://\S+\?raw=true",  # a committed image, such as a pr-assets branch's
    re.IGNORECASE,
)
EXEMPTION = re.compile(r"^[ \t]*no-screenshots:[ \t]*\S", re.IGNORECASE | re.MULTILINE)
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
"""A PR template's placeholder image or exemption lives in a comment and shows nothing."""


def problem(body: str, paths: list[str], ui_files: str) -> str | None:
    """Why this PR fails, or None when it touches no UI file, shows an image, or says why it needs none."""
    ui = [path for path in paths if re.search(ui_files, path)]
    shown = COMMENT.sub("", body)
    if not ui or IMAGE.search(shown) or EXEMPTION.search(shown):
        return None
    return (
        "This PR changes UI files but its body has no screenshot:\n  "
        + "\n  ".join(ui)
        + "\nAdd one (a markdown image, an <img>, or an uploaded or ?raw=true link), or, when nothing visible"
        " changes, a line `no-screenshots: <why>`. Editing the body re-runs this check."
    )


def changed_paths(repository: str, number: int, token: str) -> list[str]:
    """Every path the PR touches, a move's old path too, from GitHub (up to its 3000-file cap)."""
    paths: list[str] = []
    page = 1
    while True:
        request = urllib.request.Request(
            f"https://api.github.com/repos/{repository}/pulls/{number}/files?per_page={PAGE}&page={page}",
            headers={
                "Authorization": f"bearer {token}",
                "Accept": "application/vnd.github+json",
            },
        )
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310 - a fixed https URL
            files = json.load(response)
        for file in files:
            paths.append(file["filename"])
            if previous := file.get("previous_filename"):
                paths.append(previous)
        if len(files) < PAGE:
            return paths
        page += 1


if __name__ == "__main__":
    event = Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8")
    pr = json.loads(event).get("pull_request")
    if not pr:
        sys.exit(0)
    paths = changed_paths(
        os.environ["GITHUB_REPOSITORY"], pr["number"], os.environ["GH_TOKEN"]
    )
    message = problem(
        pr.get("body") or "", paths, os.environ.get("UI_FILES") or DEFAULT_UI_FILES
    )
    if message:
        print(message, file=sys.stderr)
        sys.exit(1)
