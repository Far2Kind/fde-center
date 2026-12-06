# FDE Center

My personal learning center for growing from technical PM into a Forward Deployed Engineer.
A static dashboard on GitHub Pages, fed every day by n8n.

## What's in the dashboard

- **Insights**: daily digest of what changed in the field yesterday, every point linked to its source
- **Course**: 46 lessons in 8 modules, each with think-first, concepts, worked example, exercise, quiz and sources
- **Today**: warm-up, use case, scenario, hands-on task, news
- **Quiz**: daily questions plus spaced repetition (1, 3, 7, 21 days)
- **Skill map, Job market, Weekly, Reading, Archive**
- **References**: searchable table of articles crawled from about 67 sources (EN and JA)

## Files

| File | Written by | What it is |
|---|---|---|
| `index.html` | me | The dashboard (single file) |
| `course.json` | n8n Course Builder, then fact-checked | All lessons |
| `references.json` | n8n Knowledge Crawler, daily 05:30 JST | Articles, source health, insight digests |
| `fdc.json` | n8n Daily Content, daily 07:00 JST | Today's content, weekly items, archive |
| `progress.json` | n8n Record Progress (webhook) | Levels, quiz stats, streak, course progress |
| `course/starter_code/` | me | Lesson starter code (openai, pinecone, mcp, fastapi current SDKs) |
| `course/fact_check/` | me | Script and source list used to correct course.json |
| `crawler/` | me | Source list and crawl code used in the n8n crawler |

## How it runs

```
n8n (cloud)  ->  commits JSON to this repo  ->  GitHub Pages serves index.html  ->  dashboard reads the JSON
dashboard    ->  POST answers to the n8n webhook  ->  Google Sheet "FDE Progress"  ->  progress.json
```

No API keys or tokens are stored in this repo. The dashboard asks for its webhook token once and keeps it in the browser.

## Data checks

Every feed has a JSON Schema in `schemas/` (version 1.0, derived from the committed data):
`course.json`, `references.json`, `fdc.json`, `progress.json` and `course/outline.json`.

```
npm install --no-package-lock
node scripts/validate.js      # OK, or one FAIL line per error: file and field path
npm test                      # validator tests
```

`.github/workflows/validate.yml` runs the check on every push and pull request, so a bad n8n commit shows red in the Actions tab with the file and field named.
When n8n changes a feed's shape on purpose, update its schema in the same commit.

## Deploy gate

`.github/workflows/pages.yml` publishes the site only after its `validate` job passes (`deploy` has `needs: validate`).
If n8n commits a broken feed, the run turns red, the deploy is skipped and the previous site stays live.

To switch it on (once, after merging `devteam` into `main`):
1. GitHub > Settings > Pages > Build and deployment > Source: **GitHub Actions**.
2. Check that the next push to `main` shows **validate** then **deploy** in the Actions tab.

With the source on GitHub Actions, branch publishing is off, so no other path can skip the check.
n8n keeps committing JSON to `main` as before; each commit triggers this workflow.

## When a feed fails to load

Each feed (daily content, progress, course, references) keeps its last good copy on your device.
If a fetch fails or returns broken JSON, the tab shows that copy under a yellow notice with the data date and a **Retry** button.
With no copy yet, the tab shows a short error with **Retry**; other tabs keep working.
`tests/ui.test.js` checks this at phone width (390 px) with Playwright.
