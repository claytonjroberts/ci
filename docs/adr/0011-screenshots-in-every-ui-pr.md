# ADR 0011: Every PR that changes UI files shows a screenshot

**Status:** Accepted — 2026-12-27
**Deciders:** Clayton
**Related:** `screenshots/check_screenshots.py`, `screenshots/action.yml`

## Context

Clayton asked for screenshots in every PR that changes a UI, in every repo. A reviewer can't judge a visual change
from its diff, and a rule written in agent instructions gets skipped. A rule CI can hold belongs in CI.

What counts as UI differs by repo: Vue or React components and stylesheets in a web app, SwiftUI views in an iOS
app. Some UI diffs change nothing visible, such as a rename or a type fix in a component.

## Decision

1. **A composite action, `screenshots`, fails a PR whose diff touches a UI file while its body shows no image.**
   It diffs the PR's merge commit against its base, the way the lint job's `changed-files` does
   ([ADR 0010](0010-the-lint-job-says-which-paths-changed.md)).
2. **Each repo names its UI files** with a `ui-files` regex over changed paths.
3. **An image is a markdown image, an `<img>`, a `github.com/user-attachments/assets/` link, or a `?raw=true`
   link.** One inside an HTML comment or fenced code doesn't count: it doesn't render.
4. **A line `no-screenshots: <reason>` passes a UI diff with nothing visible to show.** The reason is required,
   so skipping is a stated choice rather than a fake shot.
5. **Callers run it in its own workflow on `pull_request` with the `edited` type**, so fixing the body re-runs
   only this check.

## Consequences

**Positive:** no UI change merges without a picture or a stated reason, in every repo that calls the action, and
the agent instructions that stated the rule shrink to a pointer.

**Negative / risks:** the check sees that an image exists, not that it shows the change. A UI file outside a
repo's `ui-files` pattern slips through until the pattern is widened. Each body edit runs one short job.

## Alternatives considered

- **A step in `checks.yml`'s lint job** — rejected: re-running it on every body edit would re-run every check.
- **Reading changed files from the GitHub API** — rejected: a private repo's token needs `pull-requests: read`,
  and the merge-commit diff needs no token.
- **A rule in agent instructions only** — rejected: it was already there and PRs still shipped without shots.
