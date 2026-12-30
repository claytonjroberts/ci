# ADR 0012: Share the Apple app build's actions; keep each app's workflows in its repo

**Status:** Accepted — 2026-12-28
**Deciders:** Clayton
**Related:** `xcode/action.yml`, `fastlane/action.yml`, `apple-signing/action.yml`, `xcresult/action.yml`,
[ADR 0001](0001-shared-setup-and-checks.md)

## Context

Clayton asked for "the CICD patterns from maxtape, sunspot, etc" to live here. Three iOS app repos each carry
their own copies of the same pieces. All three run on their own self-hosted Mac VM and build through `just`:

| Piece | maxtape | sunspot | mechometer |
|-------|---------|---------|------------|
| Toolchain action: XcodeGen, just, SwiftLint (+ uv) | `setup`, brew, unpinned | `setup`, pinned with sha256 | `ios-setup`, brew, unpinned |
| Swift package cache | yes | no | yes |
| fastlane action: Ruby + `bundle install` | `fastlane` | `fastlane` | `ios-fastlane` |
| CI signing: API key file + certificate in a throwaway keychain | fastlane lanes | `ci-signing.sh` | `ci-signing.sh` |
| Test result summary after `xcodebuild -quiet` | yes, uploads the bundle on failure | yes | no |

Their copies of each piece are identical except for names and brew versus pinned installs. ADR 0001 kept
deploys and iOS releases in each repo because they share nothing beyond the toolchain. The release
workflows still differ: channels, CloudKit, perf runs, tag prefixes and Fastfile lanes. But these building
blocks are the same everywhere.

## Decision

1. **Four composite actions, one per piece:** `xcode` (setup's uv and just, then XcodeGen and SwiftLint
   pinned by release and sha256, plus an optional package cache), `fastlane`, `apple-signing` (sunspot's
   script) and `xcresult`.
2. **Pinned, not brew.** A Mac VM's brew installs whatever version is current, so two runs of one commit can
   lint differently. The pins move here, once, for every app.
3. **Workflows stay in each repo.** Release triggers, channels, Fastfile lanes and app-specific steps remain
   theirs, as ADR 0001 decided for deploys. ADR 0001 also governs the `@v1` pin.
4. **No Xcode selection.** Every caller runs on a self-hosted Mac with its own selected Xcode, so the hosted
   runners' `xcode-select` step went with nobody to use it.

## Consequences

**Positive:** a tool bump or signing fix happens once. A new app gets its toolchain,
signing and test report from four `uses:` lines.

**Negative / risks:** bumping XcodeGen or SwiftLint here changes every app's next run at once. A new SwiftLint
rule can fail all of them, so check a bump against an app's PR before moving `v1`. [ADR 0015](0015-v1-tracks-the-latest-green-main.md) moves this wait to before the merge. Signing secrets pass
through `apple-signing`'s inputs, so a bad `v1` reaches release jobs too (ADR 0001's accepted cost).

## Alternatives considered

- **A reusable release workflow** — deferred: the repos' release jobs differ in channels, CloudKit, perf
  runs and tag prefixes. A shared one would need an input for each difference and wouldn't remove the
  Fastfile lanes they call. Revisit when two releases converge.
- **Signing through fastlane's `setup_ci` and `import_certificate`**, as maxtape does — not chosen for now:
  a shared action can't reach a repo's Fastfile, and the script has shipped real releases in two repos.
