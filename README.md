# ci

Shared GitHub Actions CI for claytonjroberts repos. Each repo keeps its checks in its own `just` (or `make`)
recipes, so a local run and CI can't drift; this repo owns how CI gets the toolchain and runs them.

| Path | What it is |
|------|------------|
| [`setup`](setup/action.yml) | Composite action: uv, a pinned just, optional Node + pnpm, then `uv sync --locked` |
| [`.github/workflows/checks.yml`](.github/workflows/checks.yml) | Reusable workflow: one job per command, actionlint, and ty 1.0 when the repo configures ty |
| [`.github/workflows/showcase.yml`](.github/workflows/showcase.yml) | Reusable workflow: run a product's screenshot command, then PR the shots into the portfolio site ([ADR 0004](docs/adr/0004-showcase-shots-by-site-pr.md)) |

## Use

```yaml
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

Callers pin the `v1` tag. After a change merges, move it: `git tag -f v1 origin/main && git push -f origin v1`.
A breaking input change gets `v2`.

This repo is public and holds no secrets ([ADR 0002](docs/adr/0002-public-repo-without-secrets.md)).
