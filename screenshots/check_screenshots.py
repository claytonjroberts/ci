"""Fail a pull request whose diff touches UI files but whose body shows no image and gives no reason (ADR 0011)."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

HIDDEN = re.compile(
    r"<!--.*?(?:-->|\Z)"
    r"|^[ \t]{0,3}((?=`+[^`\n]*$|~)([`~])\2{2,}+).*?(?:^[ \t]*\1\2*[ \t]*$|\Z)"
    r"|^[ \t]{4,}(([`~])\4{2,}+).*?^[ \t]*\3\4*[ \t]*$"
    r"|(?<!`)(`+)(?!`)(?:(?!\n[ \t]*\n).)*?(?<!`)\5(?!`)",
    re.DOTALL | re.MULTILINE,
)
"""Ignore comments and code. Require a closing fence at list depth to avoid swallowing later prose."""
IMAGE = re.compile(
    r"!\[[^\]]*\]\(\s*[^\s)]"
    r"""|<img\b[^>]*\bsrc\s*=\s*["']?[^\s"'>]"""
    r"|https://github\.com/user-attachments/assets/\S"
    r"|https?://\S+\?raw=true",
    re.IGNORECASE,
)
ESCAPE = re.compile(r"^\s*no-screenshots:[ \t]*\S", re.IGNORECASE | re.MULTILINE)


def problem(body: str, paths: list[str], ui_files: str) -> str | None:
    """Why this PR fails the check, or None when it passes."""
    try:
        pattern = re.compile(ui_files)
    except re.error as error:
        raise ValueError(f"ui-files is not a valid regex: {error}") from error
    ui = [path for path in paths if pattern.search(path)]
    shown = HIDDEN.sub("", body.replace("\r\n", "\n"))
    if not ui or IMAGE.search(shown) or ESCAPE.search(shown):
        return None
    listed = "\n".join(f"  {path}" for path in ui)
    return (
        f"This PR changes UI files but its body has no screenshot:\n{listed}\n"
        "Add one (a markdown image, an <img>, or an attachment link), or, when nothing visible changed,"
        " a line `no-screenshots: <reason>`. Editing the body re-runs this check."
    )


def main() -> int:
    with Path(os.environ["GITHUB_EVENT_PATH"]).open() as event_file:
        pull_request = json.load(event_file).get("pull_request")
    if pull_request is None:
        print("Not a pull request.")
        return 0
    # The checkout is the PR's merge commit at depth 2; a move lists both paths, and -z never quotes one.
    diff = subprocess.check_output(
        ["git", "diff", "--name-only", "--no-renames", "-z", "HEAD^1", "HEAD"]
    )
    paths = [path for path in diff.decode().split("\0") if path]
    message = problem(pull_request.get("body") or "", paths, os.environ["UI_FILES"])
    print(message or "Screenshots: OK.")
    return 1 if message else 0


if __name__ == "__main__":
    sys.exit(main())
