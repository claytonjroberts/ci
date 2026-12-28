# ADR 0013: Lint every repo's Swift files with one pinned SwiftLint

**Status:** Proposed — 2026-12-28
**Deciders:** Clayton
**Related:** `.github/workflows/checks.yml`, [ADR 0008](0008-prettier-every-web-file.md),
[ADR 0009](0009-one-lint-job.md)

## Context

`checks.yml` holds Python, shell, workflow and web files to shared tools, but not Swift. Each Swift repo pins
SwiftLint in its own recipe, at whatever version its Mac happens to have, and lints only on a macOS runner, where
minutes cost the most. Clayton asked for Swift lint to run as a step of the shared lint job, like the others.

The lint job runs on the caller's runner, usually Linux. SwiftLint publishes release zips for Linux (amd64 and
arm64) and macOS. The Linux zip's static build runs without a Swift toolchain, but skips the few rules that need
SourceKit, which only a toolchain carries.

## Decision

1. **The lint job runs a `swiftlint` step**, on by default and off with `swiftlint: false`:
   `swiftlint lint --strict` over every tracked `.swift` file, from the repo root, with the repo's own
   `.swiftlint.yml`. Its `excluded` paths stay excluded; its `included` list does not narrow the tracked files. A
   repo with none skips the step and downloads nothing.
2. **One version, pinned here by checksum**, SwiftLint 0.65.1 from its GitHub release: the static build on Linux,
   the portable build on macOS. The `swiftlint` composite action holds the pin. The lint job and the `xcode` action
   install through `swiftlint@v1`, so a new pin reaches them when `v1` moves. A
   repo that runs SwiftLint itself pins the same version.
3. **Warnings fail.** `--strict` makes a warning an error, so a repo's config decides what is enforced and nothing
   lingers as noise.
4. **Layout stays with the repo.** swift-format ships inside Xcode's toolchain, which a Linux lint job lacks, so
   a repo runs `swift format lint` in its own macOS job, with the rules SwiftLint would argue with turned off.

## Consequences

**Positive:** every Swift repo is linted the same way on a cheap Linux runner, and SwiftLint's version changes
only in a PR here.

**Negative / risks:** on Linux the SourceKit rules are skipped with a warning, so a repo that relies on one runs
SwiftLint on macOS too. Windows has no SwiftLint build: a Windows caller with Swift files turns the step off.
`v1` can't move until every caller of `checks.yml@v1` with Swift files passes. [ADR 0015](0015-v1-tracks-the-latest-green-main.md) moves this wait to before the merge.

## Alternatives considered

- **SwiftLint's Docker image** — rejected: it needs Docker on the runner, which hosted macOS and Windows lack, and
  pulls a Swift runtime to run one binary.
- **swift-format here as well** — rejected: it has no prebuilt Linux binary, so the job would install a Swift
  toolchain of about a gigabyte to check layout a repo's macOS build job can check for free.
- **Each repo's own installed SwiftLint** — rejected: the version drifts per machine instead of being held here.
