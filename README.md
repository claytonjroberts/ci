# ci

Shared GitHub Actions CI for claytonjroberts repos. Each repo keeps its checks in its own `just` (or `make`)
recipes, so a local run and CI can't drift; this repo owns how CI gets the toolchain and runs them.

| Path | What it is |
|------|------------|
| [`setup`](setup/action.yml) | Composite action: uv, a pinned just, optional Node + pnpm, then `uv sync --locked` |
| [`adr`](adr/action.yml) | Composite action: hold `docs/adr` records and the repo's citations of them to one shape ([ADR 0006](docs/adr/0006-shared-adr-checks.md)) |
| [`screenshots`](screenshots/action.yml) | Composite action: fail a PR that changes UI files without an image or a `no-screenshots: <reason>` line in its body ([ADR 0011](docs/adr/0011-screenshots-in-every-ui-pr.md)) |
| [`.github/workflows/checks.yml`](.github/workflows/checks.yml) | Reusable workflow: one job per command, the shared ADR checks, and one `lint` job ([ADR 0009](docs/adr/0009-one-lint-job.md)) with the shared ruff rules ([ADR 0005](docs/adr/0005-ruff-shared-rules.md)), actionlint, shellcheck ([ADR 0007](docs/adr/0007-shellcheck-every-shell-script.md)), Prettier ([ADR 0008](docs/adr/0008-prettier-every-web-file.md)), and ty 1.0 when the repo configures ty; its `changed` output says whether a PR touched `changed-files` ([ADR 0010](docs/adr/0010-the-lint-job-says-which-paths-changed.md)) |
| [`.github/workflows/showcase.yml`](.github/workflows/showcase.yml) | Reusable workflow: run a product's screenshot command, then PR the shots into the portfolio site ([ADR 0004](docs/adr/0004-showcase-shots-by-site-pr.md)) |

## Use

```yaml
permissions:
  contents: read
  pull-requests: read # the ADR check reads open PRs to tell who holds an ADR number

jobs:
  checks:
    uses: claytonjroberts/ci/.github/workflows/checks.yml@v1
    with:
      commands: '["just lint", "just type-check", "just test"]'
      # node-version: "22"           # also installs pnpm, pinned by package.json's packageManager
      # pnpm-dir: web                # where that package.json and pnpm-lock.yaml live
      # runs-on: '["self-hosted", "linux"]'
      # sync: uv sync --locked --all-groups
```

To turn on the ty check, add `[tool.ty]` to `pyproject.toml` (or a `ty.toml`) once `uvx ty@1.0.0 check`
passes ([ADR 0003](docs/adr/0003-ty-check-opt-in-by-config.md)).

The lint job's `shellcheck` and `prettier` steps run `shellcheck-py==0.12.0.1` and `prettier@3.9.10` over every tracked
script and css/html/js/ts/vue file. A repo that runs either in its own recipe pins the same version, and keeps its
Prettier config and `.prettierignore` at the root, where a run from there finds them.

A repo that runs its checks itself, using only `setup`, still gets the shared checks by calling `checks.yml` with no commands:

```yaml
jobs:
  lint:
    permissions:
      contents: read
      pull-requests: read # for the ADR check, as above
    uses: claytonjroberts/ci/.github/workflows/checks.yml@v1
    with:
      commands: "[]"
```

The repo's own ruff config still applies and can add rules, except those the lint job ignores, but its global
`ignore` can't lift a shared one. Exempt a file with `per-file-ignores`, or a line with `# noqa: CODE`.

A repo's own `ruff check` doesn't know these rules, so it can pass where CI fails. Select the same families in the
repo's config to see them locally; that also keeps its own `RUF100` from calling a `noqa` for one of them unused.
A `required-version` there must allow the ruff that `checks.yml` pins, and a repo that formats with single quotes
must set `flake8-quotes.inline-quotes = "single"` to match.

`checks.yml`'s `adr` job holds `docs/adr/` to the rules in [`adr/check_adrs.py`](adr/check_adrs.py); a repo without
that folder passes. These replace a repo's own ADR tests. An Accepted record that no code can cite says why on an
`**Uncited:**` line. A job outside `checks.yml` runs it with `- uses: claytonjroberts/ci/adr@v1` after checkout.

A repo with UI holds its PRs to showing it in a workflow of its own, so a body edit re-runs only this:

```yaml
name: Screenshots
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
          ui-files: '^web/.*\.(vue|ts|css)$' # a Python regex; empty takes the default components and styles
```

Showcase shots: the caller's command writes webp or png files into `out-dir`; each lands in `site-dir` by file name.

```yaml
jobs:
  showcase:
    uses: claytonjroberts/ci/.github/workflows/showcase.yml@v1
    with:
      command: just showcase
      site-repo: owner/site
      site-dir: site/src/assets/img/more
      node-version: "22"
    secrets:
      site-token: ${{ secrets.SHOWCASE_SITE_TOKEN }} # contents + pull requests: write on site-repo
```

A job that needs services, artifacts or secrets stays in the repo and uses the action directly:

```yaml
    steps:
      - uses: actions/checkout@v6
      - uses: claytonjroberts/ci/setup@v1
      - run: just test
```

## Releasing

Callers pin the `v1` tag. After a change merges, and once every repo calling `checks.yml@v1`
passes the shared ruff rules, move it only after every caller of `checks.yml@v1` also passes the ADR,
ShellCheck and Prettier checks and grants `pull-requests: read`:
`git tag -f v1 origin/main && git push -f origin v1`.
A breaking input change gets `v2`.

This repo is public and holds no secrets ([ADR 0002](docs/adr/0002-public-repo-without-secrets.md)).
