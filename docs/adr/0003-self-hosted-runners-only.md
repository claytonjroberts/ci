# ADR 0003: Run private repos' CI only on self-hosted runners, and queue when they're busy

**Status:** Accepted — 2026-11-29
**Deciders:** Clayton
**Related:** `.github/workflows/checks.yml`, `.github/workflows/ci.yml`, [0001](0001-shared-setup-and-checks.md)

## Context

A day's GitHub bill came to $44, almost all of it hosted macOS minutes on one private repo. Jobs reached
hosted runners three ways: workflows that named a hosted label outright (release signing and uploads,
every Linux job), a runner picker that fell back to a hosted label whenever the self-hosted runner was busy
or offline, and `checks.yml` defaulting `runs-on` to `ubuntu-latest`. A burst of eight PRs overflowed the
self-hosted Mac onto hosted macOS, which bills at ten times the Linux rate.

Clayton asked that everything run self-hosted, and that the only thing left on GitHub's runners be
shnipper's Windows builds.

## Decision

1. **Every job in a private repo runs on a self-hosted runner.** Hosted minutes cost money; the
   self-hosted host's don't.
2. **A busy runner queues; nothing falls back to hosted.** Jobs name their self-hosted label directly. No
   picker chooses between self-hosted and hosted, so a burst of PRs waits its turn instead of billing.
3. **`checks.yml` has no default runner.** `runs-on` is required, so a caller can't land on hosted by
   leaving it out. This repo names no runner labels ([0002](0002-public-repo-without-secrets.md)): each
   caller passes its own.
4. **Exceptions, both on hosted:**

   | Jobs | Why |
   |------|-----|
   | shnipper's Windows builds and Windows packaging | The self-hosted host is an Apple-silicon Mac; Clayton chose to keep these on hosted Windows. |
   | Public repos' workflows, this repo's own CI included | Hosted minutes are free on public repos, and a self-hosted runner there would run any fork's PR on the host. |

## Consequences

**Positive:** hosted minutes stop, apart from shnipper's Windows legs. A runner that is down shows up as
queued jobs, not as a bill.

**Negative / risks:** a burst of PRs waits for the self-hosted runners instead of finishing in parallel;
a dead runner host stalls all CI until it's back. A repo whose runner isn't registered queues forever, so
a new repo needs its runner set up before its first workflow. Requiring `runs-on` is a breaking input
change, but it stays on `v1` rather than `v2`: every caller already passes `runs-on` once its own change
to name a self-hosted runner lands, so `v1` moves only after those.

## Alternatives considered

- **Keep the picker, fall back to hosted only when the runner is offline** — rejected: an offline runner is
  when a burst bills the most, and the fallback is how the bill happened.
- **An Actions budget that stops usage** — not chosen here: it caps spend but fails jobs instead of queueing
  them. It stays available as a backstop in billing settings.
