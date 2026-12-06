# Changelog (devteam)

Crew releases for FDE Center. Newest first.

## v0.3.0 · 2026-12-06 · iteration 3 (auto-run chain)
- **Page checks in CI**: validate.yml runs the validate, last good data, empty state and outbox checks with Chromium on every push and pull request (i-far2ki-id-run-the-page-checks-in-ci-on-every)
- **Not saved yet label**: a finished lesson still waiting in the outbox shows a grey label in the course path until it is sent (i-far2ki-id-show-which-finished-lessons-are-no)
- Test gate: 72/72 (validate 5, ui 11, empty 35, outbox 21 at 390 px)

## v0.2.0 · 2026-12-06 · iteration 2 (auto-run)
- **Empty states**: every section shows a named, neutral card with the next step when its feed is valid but empty; the red error stays for failures (i-far2ki-05)
- **Failed writes kept and resent**: progress writes that fail go to an on-device outbox with a notice and Retry, resent in order on Retry, the next load or a saved token; a rejected token asks to re-enter it (i-far2ki-06)
- Test gate: 69/69 (validate 5, ui 11, empty 35, outbox 18 at 390 px)

## v0.1.0 · 2026-12-06 · iteration 1 (owner Execute)
- **Schemas and CI** for every data feed: `schemas/`, `scripts/validate.js`, `validate.yml` (i-far2ki-01)
- **Deploy gate**: `pages.yml` deploys only after validate passes; Pages source switch waits for the owner after merge (i-far2ki-02)
- **Last good data**: each feed falls back to its cached copy with a notice, or an error with Retry (i-far2ki-03)
- Test gate: 16/16 (validate 5, ui 11 at 390 px)
