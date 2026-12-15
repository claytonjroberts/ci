"""Hold a repo's ADRs to one format and its references to them to one spelling, each resolving to a live record."""

import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

RECORD_NAME = re.compile(r"(\d{4})-[a-z0-9]+(?:-[a-z0-9]+)*\.md")
NOT_RECORDS = {"README.md", "template.md"}
REFERENCE = re.compile(r"\bADR (\d{4})\b")
ANY_SPELLING = re.compile(r"(?<![/+=-])\badrs?[ _#:-]*\d+", re.IGNORECASE)
"""Not after a base64 character: a lockfile hash can spell `/adr3`."""
ADR_FILE = re.compile(r"docs/adr/((\d{4})-[\w-]+\.md)")
RELATIVE_LINK = re.compile(r"\]\(((?:\.\./)*docs/adr/[^)#\s]+)")
STATUS = re.compile(
    r"^\*\*Status:\*\* (Proposed|Accepted|Superseded by \[?(?:ADR )?(\d{4}))",
    re.MULTILINE,
)
"""The three states; a superseded record's successor is the second group."""
UNCITED = re.compile(r"^\*\*Uncited:\*\* \S", re.MULTILINE)
INDEX_ROW = re.compile(r"^\| \[\d{4}\]", re.MULTILINE)
HERE = Path(__file__).resolve().parent
"""This checker and its fixtures; in a caller it sits outside the checkout and matches nothing."""

OPEN_PRS = """query($owner: String!, $name: String!, $cursor: String) {
  repository(owner: $owner, name: $name) {
    pullRequests(states: OPEN, first: 100, after: $cursor) { pageInfo { hasNextPage endCursor }
      nodes { number files(first: 100) { nodes { path changeType } } } } } }"""
"""shortcut: a PR's first 100 files only; page its files too if a PR that large ever adds an ADR."""


def records(adr_dir: Path) -> tuple[dict[str, Path], list[str]]:
    """Each number's record, and what's wrong with the folder's file names."""
    found: dict[str, Path] = {}
    wrong: list[str] = []
    for path in sorted(adr_dir.glob("*.md")):
        if path.name in NOT_RECORDS:
            continue
        if not RECORD_NAME.fullmatch(path.name):
            wrong.append(f"{path.name}: name a record NNNN-kebab-case-title.md")
        elif (number := path.name[:4]) in found:
            wrong.append(f"{path.name}: ADR {number} is already {found[number].name}")
        else:
            found[number] = path
    return found, wrong


def record_errors(found: dict[str, Path]) -> list[str]:
    """A record opens with its own number and has a Status line whose successor exists."""
    wrong: list[str] = []
    for number, path in found.items():
        text = path.read_text(encoding="utf-8")
        if not text.startswith(f"# ADR {number}: "):
            wrong.append(f"{path.name}: open with `# ADR {number}: <title>`")
        status = STATUS.search(text)
        if not status:
            wrong.append(
                f"{path.name}: no `**Status:** Proposed|Accepted|Superseded by NNNN` line"
            )
        elif (after := status.group(2)) and after not in found:
            wrong.append(f"{path.name}: superseded by ADR {after}, which has no record")
    return wrong


def successor(path: Path) -> str | None:
    status = STATUS.search(path.read_text(encoding="utf-8"))
    return status.group(2) if status else None


def reference_errors(root: Path, found: dict[str, Path], files: list[str]) -> list[str]:
    """Outside docs/, a reference is spelled `ADR NNNN` and names a live record; a path or link to one exists.

    An Accepted record is cited there at the rule it holds, or its header says why not on an `**Uncited:**` line.
    """
    wrong: list[str] = []
    cited: set[str] = set()
    for name in files:
        path = root / name
        if (
            name.startswith("docs/")
            or path.is_symlink()
            or not path.is_file()
            or path.resolve().is_relative_to(HERE)
        ):
            continue
        data = path.read_bytes()
        if b"\0" in data[:8192]:
            continue  # binary: an image's bytes can spell `adr7`
        text = data.decode("utf-8", errors="ignore")
        wrong.extend(
            f"{name}: spell `{m.group()}` as `ADR NNNN`"
            for m in ANY_SPELLING.finditer(text)
            if not REFERENCE.fullmatch(m.group())
        )
        cited.update(
            REFERENCE.findall(text), (number for _, number in ADR_FILE.findall(text))
        )
        for number in REFERENCE.findall(text):
            if number not in found:
                wrong.append(f"{name}: ADR {number} has no record")
            elif after := successor(found[number]):
                wrong.append(f"{name}: ADR {number} is superseded by ADR {after}")
        wrong.extend(
            f"{name}: docs/adr/{file} does not exist"
            for file, _ in ADR_FILE.findall(text)
            if not (root / "docs/adr" / file).is_file()
        )
        if name.endswith(".md"):
            wrong.extend(
                f"{name}: link {link} does not resolve"
                for link in RELATIVE_LINK.findall(text)
                if not path.parent.joinpath(link).resolve().is_file()
            )
    for number, path in found.items():
        text = path.read_text(encoding="utf-8")
        status = STATUS.search(text)
        if (
            status
            and status.group(1) == "Accepted"
            and number not in cited
            and not UNCITED.search(text)
        ):
            wrong.append(
                f"{path.name}: cite ADR {number} at the rule it holds, or say why not on an `**Uncited:**` line"
            )
    return wrong


def index_errors(adr_dir: Path) -> list[str]:
    """The folder is the index: two PRs that each add a row to a table conflict."""
    readme = adr_dir / "README.md"
    if readme.is_file() and INDEX_ROW.search(readme.read_text(encoding="utf-8")):
        return [
            "docs/adr/README.md: drop the index rows; the numbered files list the records"
        ]
    return []


def taken_first(
    added: dict[int, set[str]], mine: int, found: dict[str, Path]
) -> list[str]:
    """Each record PR `mine` adds whose number the earliest-opened PR adding it gave another file.

    The same file in two PRs is one record: a stack carries its parent's, and two PRs can make one rename.
    """
    taken = {*found, *(name[:4] for names in added.values() for name in names)}
    free = max((int(number) for number in taken), default=0) + 1
    wrong: list[str] = []
    for name in sorted(added.get(mine, set())):
        holder = min(
            pr for pr, names in added.items() if any(n[:4] == name[:4] for n in names)
        )
        if name not in added[holder]:
            wrong.append(
                f"{name}: ADR {name[:4]} is PR #{holder}'s; renumber to {free + len(wrong):04d}"
            )
    return wrong


def open_prs_records(repository: str, token: str) -> dict[int, set[str]]:
    """Each open PR's number and the ADR file names it adds or renames to, from GitHub."""
    owner, name = repository.split("/")
    found: dict[int, set[str]] = {}
    cursor = None
    while True:
        request = urllib.request.Request(
            "https://api.github.com/graphql",
            data=json.dumps(
                {
                    "query": OPEN_PRS,
                    "variables": {"owner": owner, "name": name, "cursor": cursor},
                }
            ).encode(),
            headers={"Authorization": f"bearer {token}"},
        )
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310 - a fixed https URL
            body = json.load(response)
        if "errors" in body:
            raise RuntimeError(f"GitHub refused the open-PR query: {body['errors']}")
        page = body["data"]["repository"]["pullRequests"]
        for pr in page["nodes"]:
            found[pr["number"]] = {
                match.group(1)
                for file in pr["files"]["nodes"]
                if file["changeType"] in {"ADDED", "RENAMED", "COPIED"}
                and (match := ADR_FILE.fullmatch(file["path"]))
            }
        if not page["pageInfo"]["hasNextPage"]:
            return found
        cursor = page["pageInfo"]["endCursor"]


def errors(root: Path) -> list[str]:
    adr_dir = root / "docs/adr"
    if not adr_dir.is_dir():
        return []
    found, wrong = records(adr_dir)
    files = subprocess.run(
        ["git", "ls-files", "-z"], cwd=root, capture_output=True, text=True, check=True
    ).stdout.split("\0")
    wrong += (
        record_errors(found)
        + reference_errors(root, found, [f for f in files if f])
        + index_errors(adr_dir)
    )
    # On a pull request: CI checks the PR merged into its base, so only another open PR can hold its numbers.
    # shortcut: a stacked PR misses a number main gained after its parent branched; main's push run catches it.
    if (pr := os.environ.get("PR_NUMBER")) and (token := os.environ.get("GH_TOKEN")):
        wrong += taken_first(
            open_prs_records(os.environ["GITHUB_REPOSITORY"], token), int(pr), found
        )
    return wrong


if __name__ == "__main__":
    problems = errors(Path.cwd())
    print(*problems, sep="\n", file=sys.stderr)
    sys.exit(1 if problems else 0)
