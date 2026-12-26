# ADR 0010: The lint job says whether a PR changed paths a caller names

**Status:** Proposed — 2026-12-25
**Deciders:** Clayton, on a CI waste audit's measurements
**Related:** `.github/workflows/checks.yml`, [ADR 0009](0009-one-lint-job.md)

## Context

A caller job that matters only for some paths, a browser suite that reads only the web app say, can skip its work
when a PR touches none of them. GitHub offers no expression for a PR's changed files, so today such a job decides
from inside itself: it takes a runner, checks out, diffs, and passes with nothing run. On a self-hosted pool that
is a VM boot and a slot held for under a minute. In one repo it was a third of that job's runs, about 270 boots
a week.

A job-level `if:` needs the answer from a job that already ran. A separate `changes` job would take a slot of its
own, and a hosted runner bills minutes in a private repo. Every caller already runs `checks.yml`'s `lint` job.

## Decision

1. **`checks.yml` takes a `changed-files` input**, an extended regex over a PR's changed paths, **and returns a
   `changed` output.** The `lint` job's first step diffs the PR's merge commit against its base (checkout at depth
   2) and writes `changed=true` when any path matches.
2. **On any event but a pull request, `changed` is `true`**, so a push to the default branch runs everything.
3. **A failed diff or a bad pattern fails the step** rather than reading as "nothing matched", and a move lists
   both its paths, so neither a broken checkout nor a typo nor a file moved out of the tree can skip a suite.
4. **With no `changed-files`, the step skips** and `changed` is empty; callers that don't ask are unaffected.

A caller gates its job on it:

```yaml
browser:
  needs: checks
  if: ${{ !cancelled() && needs.checks.outputs.changed == 'true' }}
```

## Consequences

**Positive:** a path-gated caller job boots no runner when its paths are untouched, at the cost of one `git diff`
on a job that runs anyway.

**Negative / risks:** the gated job now waits for `lint` to finish, about a minute or two, before it starts. A
skipped job reports `skipped`, not `success`, so a caller's gate job must accept `skipped` for it. The regex is
the list of what the gated job reads: a file it starts reading outside the pattern changes without the job
running, until the default branch's push catches it.

## Alternatives considered

- **A `changes` job feeding `if:`** — rejected: on a pool it takes a slot to answer what `lint` can answer for free.
- **A hosted runner for that job** — deferred: it bills Actions minutes in a private repo.
- **`paths` on the caller's workflow** — rejected: a skipped workflow never reports, so a required status never
  passes.
