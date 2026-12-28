# ADR 0008: Check every repo's web files with one pinned Prettier

**Status:** Proposed — 2026-12-18
**Deciders:** Clayton
**Related:** `.github/workflows/checks.yml`, [ADR 0005](0005-ruff-shared-rules.md),
[ADR 0007](0007-shellcheck-every-shell-script.md)

## Context

`checks.yml` holds Python and shell to shared tools, but not CSS, HTML, JS or TS. summoner formats with
Prettier 3.9.10 and lints with ESLint (eslint-plugin-vue, check-file, the Vue TypeScript config), both from
`web/package.json`, but only over `web/src`, `web/e2e` and `web/tui`: its service worker, updating page and
widget sat outside them, unformatted. Clayton asked for a CSS, HTML, TS and JS linter and formatter here.

## Decision

1. **`checks.yml` runs a `prettier` job**, on by default and off with `prettier: false`: `prettier --check` over
   every tracked `.css`, `.html`, `.js`, `.mjs`, `.cjs`, `.jsx`, `.ts`, `.mts`, `.cts`, `.tsx` and `.vue` file,
   from the repo root. A repo with none passes.
2. **The repo's own Prettier config and `.prettierignore` apply.** Prettier finds the nearest config above each
   file, but reads `.prettierignore` only from the root, so a repo keeps both there.
3. **One version, pinned here**, `prettier@3.9.10` through `npx` on Node 22. A repo that runs Prettier itself
   pins the same one.
4. **ESLint stays in the repo's own recipe.** Its rules live in plugins only the repo's lockfile installs
   (summoner's Vue and file-name rules), so a shared job would install each repo's dependencies to rerun what
   `just web-check` already runs.

## Consequences

**Positive:** every web file in every repo is formatted one way, files outside the app's folder included, and
the formatter changes only in a PR here.

**Negative / risks:** `v1` can't move until every caller of `checks.yml@v1` passes. [ADR 0015](0015-v1-tracks-the-latest-green-main.md) moves this wait to before the merge. A repo whose Prettier
config names a plugin fails the job, since `npx` installs Prettier alone; it turns the job off and checks in
its own recipe. A repo pinning another Prettier version disagrees with CI on that release's changes.

## Alternatives considered

- **Biome, which formats and lints in one fast binary** — rejected: its Vue and HTML support is still
  partial, and summoner would lose eslint-plugin-vue's template rules and its file-name rules.
- **A shared ESLint job with a shared config** — rejected: ESLint's value is in each stack's plugins; one config
  for every repo either drops them or installs all of them everywhere.
- **Run the repo's own installed Prettier** — rejected: it needs each repo's Node setup in the job, and the
  version would drift per repo instead of being held here.
