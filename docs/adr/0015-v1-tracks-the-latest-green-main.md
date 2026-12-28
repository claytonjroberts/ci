# ADR 0015: v1 tracks the latest green main

**Status:** Proposed — 2026-12-28
**Deciders:** Clayton
**Related:** `.github/workflows/ci.yml`, `README.md`, [ADR 0001](0001-shared-setup-and-checks.md),
[ADR 0005](0005-ruff-shared-rules.md), issue #27

## Context

Callers pin `claytonjroberts/ci/...@v1` (ADR 0001). After each merge, someone moves the tag by hand with
`git tag -f v1 origin/main && git push -f origin v1`. Each move is a force-push that needs approval, so after
a merge it waits for that approval: on 2026-12-28 two moves were refused and had to be approved one at a time.
Until then, a merged fix doesn't reach callers, and `ci.yml`'s own `checks` job keeps running the old
`setup@v1`.

ADRs 0005 to 0013 also let `v1` move only once every caller of `checks.yml@v1` passes a new check. That gate
lives in someone's head, not in code, and moving the tag by hand is what carries it out.

## Decision

1. **`v1` moves itself to every commit on `main` whose CI passes.** A `move-v1` job in `ci.yml` runs on a push
   to `main`, `needs` every other job there, and force-pushes `refs/tags/v1` to that commit with the workflow's
   own `contents: write` token.
2. **It never moves backwards.** Moves run one at a time, and a run skips the move when `v1` already contains
   its commit, so a slow run for an older commit can't undo a newer one.
3. **Caller readiness is checked before merge, not before the tag moves.** A change that would turn callers red
   (a new check on by default, a new required permission) lands off by default or waits to merge until callers
   pass. Merging it is the release. A breaking input change still gets `v2`.

## Consequences

**Positive:** a merge reaches every caller as soon as `main` is green, with no force-push to approve. `v1` is
always a commit that passed this repo's CI.

**Negative / risks:** nothing holds a merge back for callers any more, so a change that breaks a caller breaks
it the moment its CI passes. The fix is a revert or a fix-forward on `main`, which moves `v1` again. A job
added to `ci.yml` without being added to `move-v1`'s `needs` doesn't gate the move.

## Alternatives considered

- **Keep moving it by hand** — rejected: a force-push to approve after every merge, and callers lag behind.
- **A separate workflow on `workflow_run` after CI** — rejected: a second file, and it has to check the run's
  conclusion and branch itself, where `needs` already does that.
- **Release tags (`v1.2.3`) cut on each merge, with `v1` following** — deferred: nothing pins a patch version
  today.
