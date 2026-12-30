# ci

Shared GitHub Actions CI for claytonjroberts repos. Each repo keeps its checks in its own `just` (or `make`)
recipes, so a local run and CI can't drift; this repo owns how CI gets the toolchain and runs them.

| Path | What it is |
|------|------------|
| [`setup`](setup/action.yml) | Composite action: uv, a pinned just, optional Node + pnpm, then `uv sync --locked` |
| [`adr`](adr/action.yml) | Composite action: hold `docs/adr` records and the repo's citations of them to one shape ([ADR 0006](docs/adr/0006-shared-adr-checks.md)) |
| [`screenshots`](screenshots/action.yml) | Composite action: fail a PR that changes UI files without an image or a `no-screenshots: <reason>` line in its body ([ADR 0011](docs/adr/0011-screenshots-in-every-ui-pr.md)) |
| [`swiftlint`](swiftlint/action.yml) | Composite action: the one SwiftLint pin, put on PATH on Linux or macOS ([ADR 0013](docs/adr/0013-swiftlint-every-swift-file.md)) |
| [`xcode`](xcode/action.yml), [`fastlane`](fastlane/action.yml), [`apple-signing`](apple-signing/action.yml), [`xcresult`](xcresult/action.yml) | Composite actions for an Apple app on a self-hosted Mac: setup's uv and just with pinned XcodeGen and SwiftLint, fastlane's gems, CI signing, and the test result summary ([ADR 0012](docs/adr/0012-shared-apple-app-actions.md)) |
| [`macos-notarize`](macos-notarize/action.yml), [`homebrew-tap`](homebrew-tap/action.yml) | Composite actions for a macOS app shipped through Homebrew: Developer ID signing, notarization and stapling after `apple-signing`, then the tap's cask and an optional release in the tap repo ([ADR 0014](docs/adr/0014-shared-macos-notarize-and-homebrew-tap.md)) |
| [`.github/workflows/checks.yml`](.github/workflows/checks.yml) | Reusable workflow: one job per command, the shared ADR checks, and one `lint` job ([ADR 0009](docs/adr/0009-one-lint-job.md)) with the shared ruff rules ([ADR 0005](docs/adr/0005-ruff-shared-rules.md)), actionlint, shellcheck ([ADR 0007](docs/adr/0007-shellcheck-every-shell-script.md)), Prettier ([ADR 0008](docs/adr/0008-prettier-every-web-file.md)), SwiftLint ([ADR 0013](docs/adr/0013-swiftlint-every-swift-file.md)), and ty 1.0 when the repo configures ty; its `changed` output says whether a PR touched `changed-files` ([ADR 0010](docs/adr/0010-the-lint-job-says-which-paths-changed.md)) |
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
script and css/html/js/ts/vue file, and `swiftlint` runs the SwiftLint that the `swiftlint` action pins (0.65.1) over every tracked .swift file with the repo's `.swiftlint.yml` files. A repo that runs any of them in its own recipe pins the same version, and keeps its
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
`ignore` can't lift a shared one. A repo adopting the shared rules conforms to them: it fixes its code, and changes its
own style doc where that disagrees ([ADR 0005](docs/adr/0005-ruff-shared-rules.md)). Exempt one named file with
`per-file-ignores`, or one line with `# noqa: CODE`, and give the reason. The ruff step fails a config that raises
the pylint or mccabe limits above ruff's defaults, or that lifts a shared rule from a directory or a file-name glob.

A repo's own `ruff check` doesn't know these rules, so it can pass where CI fails. Select the same families in the
repo's config to see them locally; that also keeps its own `RUF100` from calling a `noqa` for one of them unused.
A `required-version` there must allow the ruff that `checks.yml` pins, and a repo that formats with single quotes
must set `flake8-quotes.inline-quotes = "single"` to match.

`checks.yml`'s `adr` job holds `docs/adr/` to the rules in [`adr/check_adrs.py`](adr/check_adrs.py); a repo without
that folder passes. These replace a repo's own ADR tests. An Accepted record that no code can cite says why on an
`**Uncited:**` line. A job outside `checks.yml` runs it with `- uses: claytonjroberts/ci/adr@v1` after checkout.

A repo with UI runs the screenshots check in its own workflow, so editing a PR's body re-runs only it. `ui-files`
is a Python regex searched in each changed path:

```yaml
name: Screenshots

on:
  pull_request:
    types: [opened, synchronize, reopened, edited]

permissions:
  contents: read

jobs:
  screenshots:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - uses: claytonjroberts/ci/screenshots@v1
        with:
          ui-files: \.(vue|tsx|jsx|css|scss)$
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

An Apple app's jobs are its own, on its own Mac runner. Each uses the actions it needs:

```yaml
    steps:
      - uses: actions/checkout@v6
      - uses: claytonjroberts/ci/xcode@v1
        with:
          packages: build/DerivedData/SourcePackages # optional cache of Swift package checkouts
          packages-key: ${{ hashFiles('project.yml') }}
      - run: just lint && just test-app
      - uses: claytonjroberts/ci/xcresult@v1 # prints the summary; uploads the bundle when a test failed
        if: ${{ !cancelled() }}

# A release job adds fastlane (with BUNDLE_GEMFILE set) and signing around `just archive` / `just upload`:
      - uses: claytonjroberts/ci/fastlane@v1
      - uses: claytonjroberts/ci/apple-signing@v1 # exports ASC_KEY_PATH, ASC_KEY_ID, ASC_ISSUER_ID
        with:
          asc-key-id: ${{ secrets.ASC_KEY_ID }}
          asc-issuer-id: ${{ secrets.ASC_ISSUER_ID }}
          asc-key-p8: ${{ secrets.ASC_KEY_P8 }}
          dist-cert-p12: ${{ secrets.DIST_CERT_P12 }}
          dist-cert-password: ${{ secrets.DIST_CERT_PASSWORD }}
      # ... archive and upload ...
      - uses: claytonjroberts/ci/apple-signing@v1
        if: always()
        with:
          remove: "true"
```

A macOS app shipped through Homebrew signs, notarizes and publishes after its build. The tap job mints write
credentials, so give it a hosted runner rather than a persistent Mac that runs PR code:

```yaml
      # ... apple-signing as above, with the Developer ID Application .p12 as dist-cert-p12 ...
      - id: notarize
        uses: claytonjroberts/ci/macos-notarize@v1
        with:
          app: build/App.app
          zip: build/App.zip
          entitlements: App/App.entitlements
      # ... render app.rb with steps.notarize.outputs.sha256, upload it and the zip as artifact "release" ...
  tap:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - uses: actions/download-artifact@v4
        with:
          name: release
      - uses: claytonjroberts/ci/homebrew-tap@v1
        with:
          app-id: ${{ vars.HOMEBREW_TAP_APP_ID }} # a GitHub App installed on the tap, Contents read and write
          private-key: ${{ secrets.HOMEBREW_TAP_APP_PRIVATE_KEY }}
          tap: owner/homebrew-app
          cask: app.rb
          version: ${{ inputs.version }}
          release-files: App.zip # optional: publish it as the tap repo's release v<version>
```

## Releasing

Callers pin the `v1` tag, which always tracks the latest green `main`: once CI passes on a push to `main`, its
`move-v1` job moves `v1` to that commit ([ADR 0015](docs/adr/0015-v1-tracks-the-latest-green-main.md)). Merging
is releasing, so a change that would turn callers red lands off by default or waits until they pass. When
`move-v1` fails, it prints the command to move `v1` by hand: `git tag -f v1 <sha> && git push -f origin v1`.
A breaking input change gets `v2`.

This repo is public and holds no secrets ([ADR 0002](docs/adr/0002-public-repo-without-secrets.md)).
