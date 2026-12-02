# ADR 0003: Run ty 1.0 in the checks workflow for every repo that configures it

**Status:** Accepted — 2026-12-01
**Deciders:** Clayton
**Related:** `.github/workflows/checks.yml`, [ADR 0001](0001-shared-setup-and-checks.md)

## Context

ty, Astral's Python type checker, reached 1.0. Clayton asked for it to be enforced in this repo's shared CI
"so that my personal repos use it as well". Each Python repo type-checks today with whatever its own
`just`/`make` recipe runs, at whatever version it pins, if at all.

No caller is ty-clean yet, and none configures ty: running ty 1.0.0 over claylib today reports errors in
its tests. A check that ran in every caller the moment `v1` moves would turn every one of them red at once.

## Decision

1. **`checks.yml` gets a `ty` job** that runs `uvx ty@1.0.0 check` on the synced project, reading config the
   way ty does (`ty.toml`, else `[tool.ty]` in `pyproject.toml`). It is a failing check, not a warning.
2. **A repo opts in by configuring ty.** The job runs only when the caller has a `ty.toml` or a `[tool.ty]`
   table; elsewhere it passes without installing anything. Adding that config is the same commit that makes
   the repo clean, so nothing goes red on merge and each repo adopts on its own schedule. No new input.
3. **One pinned version, here.** A ty bump is a change to this repo, checked against a caller before `v1`
   moves (ADR 0001); a 1.0.x patch bump needs no ADR.

## Consequences

**Positive:** one place sets the ty version for every repo. Opting in is a config change, with no workflow
edit in the caller.

**Negative / risks:** deleting a repo's last ty setting silently stops the check there. Repos that use only
the `setup` action (shnipper, mechometer) get nothing until they call `checks.yml` or run ty themselves. A
repo whose own type-check recipe also runs ty pays for it twice.

## Alternatives considered

- **A `ty: true` workflow input** — rejected: a second switch next to the config that already says "this
  repo uses ty", and both have to change together.
- **On by default, with an opt-out input** — rejected: every caller goes red when `v1` moves.
- **Install ty in `setup` and leave running it to each repo's recipe** — rejected: nothing enforces it, and
  each repo would still pick when and how to call it.
