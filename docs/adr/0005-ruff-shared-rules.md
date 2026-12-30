# ADR 0005: Lint every repo with one shared ruff rule list

**Status:** Proposed — 2026-12-15
**Deciders:** Clayton
**Related:** `.github/workflows/checks.yml`, issue #8, [ADR 0001](0001-shared-setup-and-checks.md),
[ADR 0003](0003-ty-check-opt-in-by-config.md)

## Context

Each repo runs ruff from its own recipe with its own rules, from five families to more than twenty, so the
same mistake fails one repo and passes the next. Clayton asked for ruff to be enforced here with an extensive
list of rules, including in the repos that use only the `setup` action (shnipper, mechometer).

## Decision

1. **`checks.yml`'s lint job holds the rule list** ([ADR 0009](0009-one-lint-job.md)). A repo
   that uses only `setup` calls `checks.yml` with `commands: '[]'`.
2. **No opt-in by config**, unlike ty: every repo already configures ruff, so that would signal nothing.
3. **The rules go on the command line, on top of the repo's own config.** Line length, target version, isort
   and extra rules stay the repo's. Its global `ignore` can't lift a shared rule; `per-file-ignores` and
   `# noqa` can, so each exemption names its place.
4. **A rule ignored in the shared list is ignored for everyone**, with its reason beside it.
5. **One pinned ruff version, here**, so a new release's rules arrive in a PR to this repo.
6. **`v1` moves only once the repos calling `checks.yml@v1` pass.** [ADR 0015](0015-v1-tracks-the-latest-green-main.md) moves this wait to before the merge.
7. **A repo adopting the list conforms to it.** It fixes its code: splitting functions to meet the default
   complexity limits, renaming exceptions, rewriting imports and docstrings. Where its own style doc disagrees,
   the style doc changes. A `per-file-ignores` entry or `# noqa` is for one named place, with its reason. The
   lint job's ruff step fails a ruff config that raises `max-args`, `max-positional-args`, `max-branches`,
   `max-returns`, `max-statements` or `max-complexity` above ruff's defaults, or whose `per-file-ignores` lifts a
   shared rule from a directory or a glob over file names (`"**"`, `"tests/"`, `"src/pkg/**"`, `"**/test_*.py"`)
   rather than named files. A repo with thousands of
   findings fixes them first and adopts `checks.yml` last.

Left out: `D` beyond the layout rules `D205` and `D209`, `DOC`, `CPY` (document only what code can't say), `COM` (conflicts with the formatter), `ARG`
and `TC` (fire on callbacks, fixtures and annotations that pydantic and FastAPI read at run time), `EM`,
`FBT`, `T20`, `INP`, `FIX` (style, not defects), `AIR`, `DJ` (nothing uses them).

## Consequences

**Positive:** a rule is added once and holds in every repo.

**Negative / risks:** a local `ruff check` uses only the repo's own rules, so it can pass where CI fails until
the repo selects the same families. Until every `v1` caller is clean, nothing else here can be
released. The config check (decision 7) catches a broad `per-file-ignores` pattern but not a long list of named files
or a `# noqa` on every line; review still has to catch those.

**Why conform (decision 7):** each adopting repo asked whether to exempt itself (shnipper's 3,283 findings, 141 complexity
findings and 12 exception names; mechometer's TID252 and D205 against its style doc), and the answer was always to fix
the code. An exemption in a repo's config weakens the rule there for good and with nobody watching, which defeats one shared list.

## Alternatives considered

- **A shared `ruff.toml` each repo extends** — rejected: `extend` takes a local path, so each repo would
  carry a copy that drifts, and could ignore any rule in it.
- **A separate `ruff.yml` reusable workflow** — rejected ([ADR 0009](0009-one-lint-job.md)): it cost every caller a job of its own.
- **`select = ["ALL"]`** — rejected: it turns on rules that contradict each other and the formatter, and
  every ruff bump would add unreviewed ones.
