# ADR 0011: A PR that changes UI shows a screenshot

**Status:** Accepted — 2026-12-27
**Deciders:** Clayton
**Related:** `screenshots/check_screenshots.py`, `screenshots/action.yml`, [ADR 0006](0006-shared-adr-checks.md)

## Context

Clayton reviews UI changes by looking at them. A PR that restyles a page but shows no picture of it makes him
check out the branch, or merge blind. He asked for screenshots in every PR that changes UI, in every repo. Until
now the rule lived only in agent instructions, which a busy author skips and nothing catches.

## Decision

1. **`screenshots/action.yml` fails a pull request whose diff touches a UI file and whose body shows no image.**
   It reads the PR's changed paths, a move's old path too, and its body from GitHub: no checkout.
2. **UI files are a regex each repo sets** with the `ui-files` input. The default covers components and styles:
   `.vue`, `.svelte`, `.tsx`, `.jsx`, `.css`, `.scss`, `.sass`, `.less` and `.html`. A repo with Swift views, or a
   front end under one folder, names its own.
3. **An image is** a markdown image, an `<img>`, a GitHub `user-attachments` upload link, or a `?raw=true` link to
   a committed image. Anything inside an HTML comment doesn't count, so a PR template's placeholder can't pass.
4. **A UI diff with nothing visible to show says so**: a line starting `no-screenshots: <reason>` passes. The rule
   asks for a reason, never a fake shot.
5. **Callers run it on `edited` as well as pushes**, so adding a screenshot to the body re-runs the check without
   a new commit:

```yaml
on:
  pull_request:
    types: [opened, edited, reopened, synchronize]
permissions:
  pull-requests: read
jobs:
  screenshots:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - uses: claytonjroberts/ci/screenshots@v1
        with:
          ui-files: '\.(vue|css)$'
```

## Consequences

**Positive:** a UI PR can't reach review without a picture or a stated reason, in every repo that calls it, from
one definition of what counts.

**Negative / risks:** it checks that an image is there, not that it shows the change. The regex is the repo's
list of UI paths: a view in a file it doesn't match ships without the check. A body edit runs one small job.

## Alternatives considered

- **A step in `checks.yml`'s `lint` job** — rejected: re-running the whole lint job, or every command job, on each
  body edit wastes a runner for a check that needs only the GitHub API.
- **Agent instructions alone** — rejected: that is what failed.
- **A label instead of a body line to exempt a PR** — rejected: a label carries no reason, and a reader of the PR
  can't see why.
