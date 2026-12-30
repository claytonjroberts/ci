"""What `check_screenshots.py` counts as a UI change, an image and an escape hatch."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from check_screenshots import problem

UI = r"\.(vue|tsx|jsx|css|scss)$|Views?/.+\.swift$"


@pytest.mark.parametrize(
    "body",
    [
        "```example```\n\n![after](a.png)",
        "    ```\n\n![after](a.png)",
        "```\r\ncode\r\n```\r\n![after](a.png)",
        "```\ncode\n````\n![after](a.png)",
        "a `\n\n![after](a.png)\n\nb `",
        "Before/after:\n\n![after](https://example.com/a.png)",
        '<img width="400" alt="after" src="https://example.com/a.png">',
        "https://github.com/user-attachments/assets/0b1c2d3e-aaaa-bbbb-cccc-123456789abc",
        "[shot](https://github.com/o/r/blob/pr-assets/42/after.webp?raw=true)",
        "no-screenshots: a class rename, nothing renders differently",
        "Notes\n\nNo-Screenshots: CSS variable rename only\n",
    ],
)
def test_a_ui_change_passes_with_an_image_or_a_reason(body: str) -> None:
    assert problem(body, ["web/src/App.vue"], UI) is None


@pytest.mark.parametrize(
    "body",
    [
        "",
        "Example: `![after](a.png)`",
        "Restyles the header.",
        "<!-- ![after](https://example.com/a.png) -->",
        "```md\n![after](https://example.com/a.png)\n```",
        "no-screenshots:",
        "no-screenshots:   \n",
        "See [the docs](https://example.com/guide).",
        "Mentions no-screenshots: mid-line, which is not the escape line.",
        "![]()",
        "![after]( )",
        '<img src="">',
        "<img src=''>",
        "Template:\n\n<!-- unclosed\n\n![after](https://example.com/a.png)",
        "- Shots:\n\n      ```\n      ![after](https://example.com/a.png)\n      ```",
    ],
)
def test_a_ui_change_fails_without_an_image_or_a_reason(body: str) -> None:
    message = problem(body, ["src/a.py", "web/src/App.vue"], UI)
    assert message is not None
    assert "web/src/App.vue" in message


@pytest.mark.parametrize(
    "path",
    [
        "web/x.tsx",
        "a/b.jsx",
        "s.css",
        "s.scss",
        "App/Views/Home.swift",
        "App/View/Row.swift",
    ],
)
def test_each_configured_ui_path_counts(path: str) -> None:
    assert problem("", [path], UI) is not None


def test_a_diff_without_ui_files_passes_with_any_body() -> None:
    assert problem("", ["src/a.py", "App/Model.swift", "README.md"], UI) is None


def test_a_bad_pattern_raises() -> None:
    with pytest.raises(ValueError, match="ui-files"):
        problem("", ["a.vue"], "(")


def test_the_script_reads_the_event_and_the_merge_diff(tmp_path: Path) -> None:
    def git(*args: str) -> None:
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
            cwd=tmp_path,
            check=True,
        )

    git("init", "-q")
    (tmp_path / "a.py").write_text("x\n")
    git("add", ".")
    git("commit", "-qm", "base")
    (tmp_path / "App.vue").write_text("<template/>\n")
    git("add", ".")
    git("commit", "-qm", "ui")
    event = tmp_path / ".git" / "event.json"
    script = Path(__file__).with_name("check_screenshots.py")

    def run(
        body: str | None, kind: str = "pull_request"
    ) -> subprocess.CompletedProcess[str]:
        payload = {"pull_request": {"body": body}} if kind == "pull_request" else {}
        event.write_text(json.dumps(payload))
        env = {"GITHUB_EVENT_PATH": str(event), "UI_FILES": UI, "PATH": "/usr/bin:/bin"}
        return subprocess.run(
            [sys.executable, script],
            check=False,
            cwd=tmp_path,
            env=env,
            capture_output=True,
            text=True,
        )

    failed = run(None)
    assert failed.returncode == 1
    assert "App.vue" in failed.stdout
    assert run("![a](https://example.com/a.png)").returncode == 0
    assert run(None, kind="push").returncode == 0
