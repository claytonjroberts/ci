# ADR 0006: Hold every repo's ADRs to one shared check

**Status:** Accepted — 2026-12-15
**Deciders:** Clayton
**Related:** `adr/check_adrs.py`, `adr/action.yml`, `.github/workflows/checks.yml`, issue #10,
[ADR 0001](0001-shared-setup-and-checks.md), [ADR 0005](0005-ruff-shared-rules.md)

## Context

Six repos keep ADRs in `docs/adr/`, in one shape: `NNNN-kebab-title.md`, a `# ADR NNNN: Title` heading and a
`**Status:**` line. Only summoner checks it, in `summoner/test/test_adr.py`: references spelled `ADR NNNN` and
resolving to a live record, one record per number, no hand-kept index (its README rows conflict whenever two
PRs add a record), every Accepted record cited from code, and the earlier-opened PR keeping a contested
number. The other repos drift: claylib, claytonjroberts.com, maxtape and this repo keep index tables;
maxtape's 0011 opens `# ADR 0010`; 25 Accepted records across them are cited nowhere. Clayton asked for the
ADR checks to live here, superseding a repo's own where they clash.

## Decision

### 1. One script, run as an action

`adr/check_adrs.py` holds summoner's rules, standard library only. `adr/action.yml` runs it with uv from its
own ref, and `checks.yml` runs that action as a step of its `lint` job. A repo without `docs/adr/` passes.

| Rule | Where |
|------|-------|
| A record is `NNNN-kebab-case-title.md`, one per number, opening `# ADR NNNN: ` | `docs/adr/` |
| A `**Status:**` line: `Proposed`, `Accepted`, or `Superseded by NNNN` naming a record that exists | each record |
| No index rows in `docs/adr/README.md`; the folder is the index | README |
| A reference is spelled `ADR NNNN`, names a record and not a superseded one | every tracked text file outside `docs/` |
| A `docs/adr/` path, or a relative Markdown link to one, exists | same |
| An Accepted record is cited there, or carries `**Uncited:** <why>` | each record |
| On a pull request, the earliest-opened open PR adding a number keeps it | open PRs, through the GraphQL API |

### 2. Callers grant `pull-requests: read`

The open-PR rule reads other PRs. A called workflow gets no more than its caller grants, so each caller's
workflow grants `pull-requests: read` alongside `contents: read`.

### 3. The shared check wins

A repo deletes its own copy of these rules (summoner's `test_adr.py` and its CI step). The allowlist of
uncited records moves into each record as its `**Uncited:**` line, beside the reason.

## Consequences

**Positive:** one definition of an ADR's shape across every repo, and a new repo gets the check by calling
`checks.yml`.

**Negative / risks:** `v1` can't move until every caller's ADRs pass and grant the permission. [ADR 0015](0015-v1-tracks-the-latest-green-main.md) moves this wait to before the merge. A rule a single
repo wants stays in that repo's tests, and must not contradict this one.

## Alternatives considered

- **A reusable workflow that checks out this repo at `job.workflow_sha`** — rejected: actionlint 1.7.12, the
  latest, doesn't know the `job.workflow_*` contexts and fails this repo's own lint; the action needs no second
  checkout.
- **A pytest module each repo vendors** — rejected: that is the drift this removes.
- **Keep the index tables and check they match the folder** — rejected: two PRs adding a record still conflict.
