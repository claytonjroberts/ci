# ADR 0014: Share macOS notarization and the Homebrew tap update as actions

**Status:** Accepted — 2026-12-28
**Deciders:** Clayton
**Related:** `macos-notarize/action.yml`, `homebrew-tap/action.yml`, `apple-signing/signing.sh`,
[ADR 0002](0002-public-repo-without-secrets.md), [ADR 0012](0012-shared-apple-app-actions.md)

## Context

A second app now ships a macOS build through Homebrew. The first carries both halves of that release in its own
repo: a composite action that codesigns a `.app` with a Developer ID certificate, notarizes it, staples it and
zips it, and a job that mints a GitHub App token, checks out the tap and commits a rendered cask. Copying both into
the second repo would leave two copies to drift.

Clayton asked that the release flow live here and that `apple-signing` be the one signing setup every repo uses.

## Decision

1. **`macos-notarize`** signs a built `.app` with a Developer ID identity, the hardened runtime and a secure
   timestamp, notarizes it with `notarytool`, staples the ticket and zips it, and outputs the zip's SHA-256. It
   runs after `apple-signing`, which holds the identity in its keychain and exports the App Store Connect key
   that `notarytool` reads. An App Store Connect key replaces an Apple ID and app-specific password: one key
   already serves the app repos' uploads.
2. **`apple-signing` installs Apple's Developer ID G2 intermediate**, checked by hash, so a Developer ID
   certificate chains to Apple's root on a self-hosted Mac that lacks it.
3. **`homebrew-tap`** mints a token for the tap from a GitHub App's id and key, optionally publishes files as the
   tap repo's release `v<version>`, and commits the caller's rendered cask to `Casks/`. The release stays a draft until the
   cask lands, so a failed run can be re-run; a published version is refused, since a rebuilt zip's hash would no
   longer match its cask.
4. **Callers render their own cask and pass every secret** as an input (ADR 0002): the certificate, the API key
   and the app's private key never live here.
5. **Actions, not a reusable workflow.** Each app's build differs (XcodeGen, Nuitka), so the build job stays the
   caller's, as ADR 0012 decided; these are the steps after it.

## Consequences

**Positive:** a second or third app ships through Homebrew with two `uses:` lines after its build.

**Negative / risks:** `macos-notarize` signs with `--deep`, which gives every nested executable the app's
entitlements; an app that bundles a helper needing fewer re-signs it before calling. Moving the first app onto
these actions needs an App Store Connect key in its secrets in place of its Apple ID password.

## Alternatives considered

- **A reusable release workflow** — rejected: the builds before signing share nothing, so it would need an input
  per difference.
- **Notarize with an Apple ID and app-specific password** — rejected: a personal password with full account
  scope, where the API key is a team key that can be revoked alone.
