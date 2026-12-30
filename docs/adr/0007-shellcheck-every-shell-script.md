# ADR 0007: Lint every repo's shell scripts with one pinned shellcheck

**Status:** Proposed — 2026-12-18
**Deciders:** Clayton
**Related:** `.github/workflows/checks.yml`, [ADR 0001](0001-shared-setup-and-checks.md),
[ADR 0005](0005-ruff-shared-rules.md)

## Context

`checks.yml` lints Python with ruff and workflows with actionlint, but nothing lints shell. summoner alone
tracks nine scripts (seven `*.sh`, plus `scripts/qa-shots` and `githooks/pre-commit` by shebang), and
shellcheck 0.12.0 found four defects in them: `grep -q` ending a `pipefail` pipeline, which can fail the pipe
with SIGPIPE once grep quits early, and an unquoted value it read as arithmetic. Clayton asked for a shell
linter here, on in every repo that calls `checks.yml`.

## Decision

1. **`checks.yml` runs a `shellcheck` job**, on by default and off with `shellcheck: false`, like actionlint.
2. **It lints every tracked file that ends in `.sh` or opens with an `sh`, `bash`, `dash` or `ksh` shebang.**
   Hooks and extensionless scripts count; a repo with none passes.
3. **shellcheck's defaults, plus the repo's own `.shellcheckrc`**, which shellcheck reads by itself. A
   deliberate exception is a `# shellcheck disable=SCnnnn # why` line at its place.
4. **One version, pinned here**, as `shellcheck-py==0.12.0.1` run through `uvx`: the same pin works on any
   runner with uv and in a repo's own recipe, so a local run can match CI.
5. **No formatter.** shfmt would restyle working scripts for no defect found.

## Consequences

**Positive:** a shell defect fails CI in every repo, at one version that changes only in a PR here.

**Negative / risks:** `v1` can't move until every caller of `checks.yml@v1` passes shellcheck. [ADR 0015](0015-v1-tracks-the-latest-green-main.md) moves this wait to before the merge. A repo that runs
shellcheck locally must pin the same version, or the two disagree on a new release's rules.

## Alternatives considered

- **The shellcheck preinstalled on GitHub's Ubuntu image** — rejected: unpinned, and absent on self-hosted
  runners.
- **A marketplace action (ludeeus/action-shellcheck)** — rejected: its own file discovery and version, which a
  repo's local recipe can't reproduce.
- **The release binary by URL, as `setup` does for just** — rejected: more code per OS and architecture than
  `uvx`, which every caller already has through uv.
