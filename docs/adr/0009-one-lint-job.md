# ADR 0009: Run every shared check as a step of one lint job

**Status:** Proposed — 2026-12-25
**Deciders:** Clayton
**Related:** `.github/workflows/checks.yml`, [ADR 0003](0003-ty-check-opt-in-by-config.md),
[ADR 0005](0005-ruff-shared-rules.md), [ADR 0006](0006-shared-adr-checks.md),
[ADR 0007](0007-shellcheck-every-shell-script.md), [ADR 0008](0008-prettier-every-web-file.md)

## Context

`checks.yml` gives each shared check its own job: ty, ruff (through `ruff.yml`), the ADR check, actionlint,
shellcheck and Prettier, six jobs beside one per caller command. Each job boots a VM or takes a pool runner,
checks out the repo and sets up its tool, to run a check that takes seconds. A run of summoner's one command
is seven jobs, claytonjroberts.com's three commands nine. `v1` still carries only ty and actionlint, so moving
the tag would add four jobs to every caller's run; a CI audit put that at about 3,000 more jobs a week, on top
of about 2,500 VM boots a week the existing split already costs. The jobs also set up more than they use:
ruff's setup downloaded just, and Prettier's installed Node before finding no web files.

Clayton chose to fold the shared checks into one lint job. Each check must still run, and a failure must still
name the check that failed.

## Decision

1. **One `lint` job runs every shared check as its own named step**: ruff, actionlint, shellcheck, Prettier
   and ty. Each step runs whatever failed before it (`!cancelled()`), so one run reports every failing check,
   and the caller sees which step failed. The `ty` job of ADR 0003 and the ruff, shellcheck and Prettier jobs of
   ADRs 0005, 0007 and 0008 become these steps; what each checks is unchanged. The job takes the caller's
   `timeout-minutes`, as the ty job did, since a slow project sync now runs inside it.
2. **The ADR check keeps its own job until `v1` carries `adr/`.** GitHub resolves every step's action when the
   job starts, a step its `if:` would skip included, and `claytonjroberts/ci/adr@v1` doesn't exist yet, so as a
   step it would fail every caller's lint job. Once `v1` moves past this change, it folds in as a step.
3. **Each tool is set up only for a step that needs it.** The job installs uv for everything; Node only when
   the repo has a web file; the full `setup` action, just and the project's dependencies, only when the repo
   configures ty.
4. **The caller's commands keep one job each.** They are the repo's own checks and tests, of any length, and a
   repo that wants fewer jobs passes fewer commands; summoner already folds its lint commands into one.
5. **`ruff.yml` goes; ruff's rule list lives in the lint job.** It never reached `v1`, and nothing called it.
   A repo that uses only `setup` gets the shared checks by calling `checks.yml` with `commands: '[]'`, which
   skips the command jobs.

| Jobs per run | `v1` today | before this | after | once the ADR check folds in |
|--------------|-----------:|------------:|------:|----------------------------:|
| N commands | N + 2 | N + 6 | N + 2 | N + 1 |

## Consequences

**Positive:** every caller's run boots four fewer VMs than `main` had, and moving `v1` no longer adds jobs; once
the ADR check folds in, one fewer than `v1` has today. The checks that need nothing set up skip the just download and the Node install.

**Negative / risks:** the shared checks run one after another, so the lint job takes as long as all of them
together rather than the slowest; each takes seconds, against a VM boot. A check stops being reported on its own
in the checks list: a branch rule can no longer require one shared check, only `lint`. A step added later
without `!cancelled()` would skip after an earlier failure and hide its own result; every step here carries it.

## Alternatives considered

- **Fold the caller's commands into the lint job too** — rejected: they include test suites that take minutes,
  and splitting them across jobs is the caller's call, made through `commands`.
- **A composite action per check, called from the lint job** — rejected: `checks.yml` runs actions at `v1`, so
  a new action can't be tried in this repo's CI before the tag moves, and inline steps already test here.
- **Keep the jobs and cut setup only** — rejected: the VM boot and checkout, not the setup, are most of each
  job's cost.
