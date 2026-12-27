"""Each rule `check_screenshots.py` holds."""

import io
import json
import urllib.request

import check_screenshots
import pytest
from check_screenshots import DEFAULT_UI_FILES, problem

UI = ["web/src/App.vue", "README.md"]


@pytest.mark.parametrize(
    "body",
    [
        "![after](https://example.com/a.png)",
        'Before and after: <img width="400" alt="x" src="https://example.com/a.png">',
        "https://github.com/user-attachments/assets/0b1c2d3e-aaaa-bbbb-cccc-0123456789ab",
        "[shot](https://github.com/o/r/blob/pr-assets/42/home.png?raw=true)",
        "Nothing on screen moves.\n\nno-screenshots: renames a CSS variable, same pixels",
        "  NO-SCREENSHOTS: a test-only change to a .tsx fixture",
    ],
)
def test_an_image_or_a_reasoned_exemption_passes(body: str) -> None:
    assert problem(body, UI, DEFAULT_UI_FILES) is None


@pytest.mark.parametrize(
    "body",
    [
        "",
        "Restyles the header.",
        "[a link, not an image](https://example.com/page)",
        "no-screenshots:",
        "no-screenshots:   ",
        "Say why with a `no-screenshots: <reason>` line.",
        "<!-- ![placeholder](https://example.com/a.png) -->",
        "<!--\nno-screenshots: a template's example\n-->",
    ],
)
def test_a_ui_diff_without_one_fails_and_names_its_files(body: str) -> None:
    message = problem(body, UI, DEFAULT_UI_FILES)
    assert message is not None
    assert "web/src/App.vue" in message
    assert "README.md" not in message


def test_a_diff_with_no_ui_file_needs_nothing() -> None:
    assert problem("", ["src/app.py", "docs/a.md"], DEFAULT_UI_FILES) is None


@pytest.mark.parametrize(
    ("path", "ui"),
    [
        ("a/B.vue", True),
        ("a/b.tsx", True),
        ("a/b.jsx", True),
        ("a/b.css", True),
        ("a/b.scss", True),
        ("a/b.svelte", True),
        ("a/b.html", True),
        ("a/b.ts", False),
        ("a/b.swift", False),
        ("a/b.css.map", False),
    ],
)
def test_the_default_ui_files(path: str, ui: bool) -> None:
    assert (problem("", [path], DEFAULT_UI_FILES) is not None) == ui


def test_a_repo_names_its_own_ui_files() -> None:
    swift = r"(View|Screen)\.swift$"
    assert problem("", ["App/HomeView.swift"], swift) is not None
    assert problem("", ["App/Model.swift"], swift) is None


def test_changed_paths_reads_every_page_and_a_moves_old_path(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pages = [
        [{"filename": f"f{i}.py"} for i in range(100)],
        [{"filename": "new/A.vue", "previous_filename": "old/A.vue"}],
    ]
    seen: list[str] = []

    def urlopen(request: urllib.request.Request, **_: object) -> io.BytesIO:
        seen.append(request.full_url)
        return io.BytesIO(json.dumps(pages.pop(0)).encode())

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    paths = check_screenshots.changed_paths("o/r", 7, "t")
    assert paths == [f"f{i}.py" for i in range(100)] + ["new/A.vue", "old/A.vue"]
    assert seen == [
        "https://api.github.com/repos/o/r/pulls/7/files?per_page=100&page=1",
        "https://api.github.com/repos/o/r/pulls/7/files?per_page=100&page=2",
    ]
