# ADR 0015: v1 tracks the latest green main

**Status:** Accepted — 2026-12-28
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
2. **It never moves backwards.** A run re-reads `v1` and skips the move when `v1` already contains its commit,
   so a slow run for an older commit can't undo a newer one. Its push is a `--force-with-lease` on the `v1` it
   read, so two runs that race retry rather than overwrite each other. Any other refusal fails the job at once
and prints the command that moves `v1` by hand. There is no concurrency group: GitHub
   cancels a pending run when another queues, which would leave that commit untagged.
3. **Caller readiness is checked before merge, not before the tag moves.** A change that would turn callers red
   (a new check on by default, a new required permission) lands off by default or waits to merge until callers
   pass. Merging it is the release. A breaking input change still gets `v2`. This replaces the wait for callers
   before `v1` moves in ADR 0001's and 0012's consequences, ADR 0005's decision 6, and the consequences of ADRs
   0006, 0007, 0008 and 0013; each now points here, and the rest of those records stands.

## Consequences

**Positive:** a merge reaches every caller as soon as `main` is green, with no force-push to approve. `v1` is
always a commit that passed this repo's CI.

**Negative / risks:** nothing holds a merge back for callers any more, so a change that breaks a caller breaks
it the moment its CI passes. The fix is a revert or a fix-forward on `main`, which moves `v1` again. `move-v1`'s `needs` is a
list kept by hand; `test_checks.py` fails when it misses a job in `ci.yml`. `GITHUB_TOKEN` can't hold the
`workflows` permission, so GitHub may refuse its push when `v1`'s new commit range changes
`.github/workflows/`. Then `move-v1` fails red and someone moves `v1` by hand, as before. A token that could
make that push is a secret, and this repo holds none (ADR 0002).

## Alternatives considered

- **Keep moving it by hand** — rejected: a force-push to approve after every merge, and callers lag behind.
- **A separate workflow on `workflow_run` after CI** — rejected: a second file, and it has to check the run's
  conclusion and branch itself, where `needs` already does that.
- **Release tags (`v1.2.3`) cut on each merge, with `v1` following** — deferred: nothing pins a patch version
  today.
