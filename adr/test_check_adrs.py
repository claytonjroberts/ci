"""Each rule `check_adrs.py` holds, on a throwaway repo."""

import io
import json
import subprocess
import urllib.request
from pathlib import Path

import check_adrs
import pytest
from check_adrs import errors, taken_first

RECORD = "# ADR {n}: A title\n\n**Status:** {status} — 2026-12-15\n**Deciders:** Clayton\n**Related:** `x.py`\n"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "docs/adr").mkdir(parents=True)
    write(
        tmp_path, "docs/adr/0001-first.md", RECORD.format(n="0001", status="Accepted")
    )
    write(tmp_path, "x.py", "# Held here (ADR 0001).\n")
    return tmp_path


def write(root: Path, name: str, text: str | bytes) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(text, bytes):
        path.write_bytes(text)
    else:
        path.write_text(text)
    subprocess.run(["git", "add", name], cwd=root, check=True)


def test_a_clean_repo_and_one_without_adrs_pass(
    repo: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    assert errors(repo) == []
    assert errors(tmp_path_factory.mktemp("none")) == []


@pytest.mark.parametrize(
    ("name", "text", "error"),
    [
        ("docs/adr/0002-Bad_Name.md", "", "name a record"),
        (
            "docs/adr/0001-again.md",
            RECORD.format(n="0001", status="Proposed"),
            "ADR 0001 is already",
        ),
        (
            "docs/adr/0002-second.md",
            RECORD.format(n="0003", status="Proposed"),
            "open with `# ADR 0002: ",
        ),
        (
            "docs/adr/0002-second.md",
            RECORD.format(n="0002", status="Draft"),
            "no `**Status:**",
        ),
        (
            "docs/adr/0002-second.md",
            RECORD.format(n="0002", status="Superseded by 0009"),
            "ADR 0009, which",
        ),
        (
            "docs/adr/0002-second.md",
            RECORD.format(n="0002", status="Accepted"),
            "cite ADR 0002",
        ),
        ("docs/adr/7-short.md", "x\n", "7-short.md: name a record"),
        ("docs/adr/adr-0007.md", "x\n", "adr-0007.md: name a record"),
        ("y.py", "see adr-1\n", "spell `adr-1`"),
        ("y.py", "ADR 0042\n", "ADR 0042 has no record"),
        ("y.py", "docs/adr/0042-gone.md\n", "docs/adr/0042-gone.md does not exist"),
        (
            "y.md",
            "[it](docs/adr/0042-gone.md)\n",
            "link docs/adr/0042-gone.md does not resolve",
        ),
        (
            "docs/adr/README.md",
            "| [0001](0001-first.md) | First |\n",
            "drop the index rows",
        ),
    ],
)
def test_each_rule_names_what_breaks_it(
    repo: Path, name: str, text: str, error: str
) -> None:
    write(repo, name, text)
    assert any(error in e for e in errors(repo)), errors(repo)


def test_a_superseded_record_is_not_cited_but_its_successor_is(repo: Path) -> None:
    write(
        repo,
        "docs/adr/0001-first.md",
        RECORD.format(n="0001", status="Superseded by 0002"),
    )
    write(repo, "docs/adr/0002-second.md", RECORD.format(n="0002", status="Proposed"))
    assert errors(repo) == ["x.py: ADR 0001 is superseded by ADR 0002"]


def test_an_uncited_line_excuses_a_record_and_binaries_are_skipped(repo: Path) -> None:
    write(
        repo,
        "docs/adr/0002-second.md",
        RECORD.format(n="0002", status="Accepted") + "**Uncited:** process\n",
    )
    write(repo, "img.webp", b"\0AdR0")
    assert errors(repo) == []


def test_the_earlier_opened_pr_keeps_a_number(repo: Path) -> None:
    found = {"0001": repo / "docs/adr/0001-first.md"}
    added = {
        10: {"0002-a.md"},
        11: {"0003-c.md"},
        12: {"0002-b.md"},
        13: {"0002-a.md", "0003-c.md"},
    }
    assert taken_first(added, 10, found) == taken_first(added, 11, found) == []
    assert taken_first(added, 12, found) == [
        "0002-b.md: ADR 0002 is PR #10's; renumber to 0004"
    ]
    assert taken_first(added, 13, found) == [], (
        "a stacked PR carries its parent's record"
    )


def test_a_base64_hash_is_not_a_reference(repo: Path) -> None:
    write(repo, "pnpm-lock.yaml", "integrity: sha512-adr3Xq/adr7+ADR9==\n")
    assert errors(repo) == []


def test_open_prs_are_read_page_by_page(monkeypatch: pytest.MonkeyPatch) -> None:
    def page(numbers: dict[int, list[tuple[str, str]]], cursor: str | None) -> bytes:
        nodes = [
            {
                "number": n,
                "files": {"nodes": [{"path": p, "changeType": c} for p, c in files]},
            }
            for n, files in numbers.items()
        ]
        info = {"hasNextPage": cursor is not None, "endCursor": cursor}
        return json.dumps(
            {
                "data": {
                    "repository": {"pullRequests": {"pageInfo": info, "nodes": nodes}}
                }
            }
        ).encode()

    pages = [
        page(
            {1: [("docs/adr/0002-a.md", "ADDED"), ("docs/adr/0001-x.md", "MODIFIED")]},
            "next",
        ),
        page({2: [("docs/adr/0003-b.md", "RENAMED"), ("src/adr.py", "ADDED")]}, None),
    ]
    monkeypatch.setattr(
        urllib.request, "urlopen", lambda *_, **__: io.BytesIO(pages.pop(0))
    )
    assert check_adrs.open_prs_records("o/r", "t") == {
        1: {"0002-a.md"},
        2: {"0003-b.md"},
    }

    monkeypatch.setattr(
        urllib.request, "urlopen", lambda *_, **__: io.BytesIO(b'{"errors": ["no"]}')
    )
    with pytest.raises(RuntimeError, match="refused"):
        check_adrs.open_prs_records("o/r", "t")
