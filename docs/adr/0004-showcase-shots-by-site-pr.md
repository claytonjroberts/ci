# ADR 0004: Render showcase shots in the product's CI and PR them into the site

**Status:** Proposed — 2026-12-10
**Deciders:** Clayton
**Related:** `.github/workflows/showcase.yml`, [ADR 0002](0002-public-repo-without-secrets.md), issue #6

## Context

claytonjroberts.com shows a few pictures of each product, imported as static webp files from
`site/src/assets/img/` so Vite hashes and ships them. They were captured by hand, so they go stale, and
TicketTantrum's shows only its sign-in screen because the planner needs an account. Clayton asked for CI
here that renders a product's real UI and gets it onto the site, "or even better, just rendered showcase
UI", without a new cloud bucket unless one clearly wins.

## Decision

1. **Each product renders its own shots**, with a command it owns (e.g. `just showcase`): Playwright
   against the product in a demo or fixture state that needs no secrets. Only the product knows how to
   stage its UI.
2. **`showcase.yml` runs that command and opens or updates one draft PR on the site** per product, on a
   rolling `showcase/<product>` branch, copying the shots into a directory by file name. No PR opens when
   the pixels match what the site has.
3. The PR needs a token that can write to the site repo, passed by the caller as `site-token`. Without it
   the shots still render and the job warns.

## Consequences

**Positive:** the site keeps static, build-time images: no network fetch at build, no new infra, and a
human sees every new shot in a PR before it ships.

**Negative / risks:** each calling repo holds a token with write access to the site. A shot only lands
when someone merges its PR. A file name the site doesn't import is copied but never shown.

## Alternatives considered

- **A cloud bucket the site reads at build or run time** — rejected: new infra and a credential for the
  site build, for images that change a few times a year.
- **Release assets on the product repo, fetched by the site build** — rejected: the products are private,
  so every site build (CI and local) would need a cross-repo token, and a broken fetch breaks the build.
