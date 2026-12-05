# Jobs Dashboard: one site for Scale-up, Transferable and EU jobs

Date: 2026-12-05
Repo: `jaygoneelz/jobs-dashboard` (new) → https://jaygoneelz.github.io/jobs-dashboard/

## Why

Jay runs three self-updating job apps: `uk-scaleup-jobs`, `uk-transferable-jobs` and `eu-games-tech-jobs`. He wants them in one place for two reasons:
1. He can check everything at one link each morning.
2. He can share one public link that anyone looking for work can use.

## Goals

- One site and one repo, with a toggle at the top: **Scale-up (UK)**, **Transferable (UK)** and **Countries (EU)**.
- Each view keeps what makes its current app useful:
  - **Scale-up:** the sponsor list, the permit signal and the Home Office register date.
  - **Transferable:** "where your CV transfers" by role family, missing skills, ONS (ASHE) pay and openings for each family.
  - **EU:** Germany, Ireland, Finland and the Netherlands, with the visa signal, the salary-threshold check, language and the employer list.
- A daily sweep runs on the site itself: one GitHub Actions workflow refreshes all three datasets each morning, and the site shows when each one was last updated.
- A **Today** strip above the views shows new roles from all three. It is CV-ranked when a CV is loaded, and each role carries a badge naming its view.
- Shared across views:
  - one CV upload, still read in the browser and never uploaded;
  - one saved/applied list, covering all views, with a CSV export;
  - one installable app (PWA).
- Existing saved lists and CV profiles carry over automatically. This works because the old apps are on the same address (jaygoneelz.github.io), so the new site can read what they stored.

## Non-goals

- No new countries, sources or data in this round. Scope stays the same as the three apps today.
- No rewrite of the scrapers' logic. They move into the new repo and keep working as they do now.
- No accounts and no server. The site stays static on GitHub Pages.
- The personal `scaleup-jobs` repo is not touched.

## Anti-goals (any of these makes it a failure even if it works)

- Losing anyone's saved or applied jobs.
- The CV leaving the browser.
- One view's failed sweep blanking the other two.
- A slower or clunkier experience on a phone than the separate apps.
- Commits with Claude trailer lines. Commits carry only Jay's name and message.

## Approaches considered

- **A. One repo, three views behind one toggle, with shared CV, saved list and daily job (chosen).**
  - Keeps each dashboard's special view and gives one link, one repo and one sweep.
  - Costs a shared job format and a careful move.
- **B. A wrapper page showing the three live sites inside it.**
  - Quick to make, but it leaves three repos, three CV uploads and three saved lists, and is clunky on mobile.
- **C. One merged feed with a region filter.**
  - Simplest to scan, but it throws away the view-specific dashboards Jay wants to toggle between.

## What exists today (and what it means for the build)

- **Same stack in all three:**
  - static `docs/` site with plain JS;
  - pdf.js and mammoth for reading CVs in the browser;
  - a service worker for offline use and install;
  - a Python updater run by a daily GitHub Actions job that commits to `docs/data`.
- **Scale-up and EU:**
  - Both use a near-identical `app.js` (about 450 lines) and the same `skills.json`.
  - Their job records use similar Title-Case fields (`Title`, `Apply URL`, `Family`, `Skills`, `Seniority`, `First Seen`).
  - Scale-up needs Playwright with Chromium, used for Revolut.
- **Transferable:**
  - Uses its own lowercase records (`title`, `url`, `family`, `sponsor`, `salary_min`), with no per-role skills.
  - Matches by taxonomy (`taxonomy.json`, `match.js`) and has a JS test (`taxonomy/test_match.js`).
- **Bug found:** Scale-up and EU both store data under unprefixed keys (`tracker`, `filters`, `cvProfile`) on the same address. Today they overwrite each other's saved list and filters, depending on which app was opened last. Transferable uses `tsj.*` keys and isn't affected.
- **Secrets:** the workflows use `REED_API_KEY`, `ADZUNA_APP_ID` and `ADZUNA_APP_KEY`. Each portal is skipped when its key is missing.

## Design

### Repo layout

```
jobs-dashboard/
  scrapers/scaleup/        moved from uk-scaleup-jobs/scraper (unchanged logic, output path changed)
  scrapers/transferable/   moved from uk-transferable-jobs/scraper + taxonomy/
  scrapers/eu/             moved from eu-games-tech-jobs/scraper
  scrapers/run_all.py      runs each, isolated; writes docs/data/status.json
  docs/
    index.html             shell: header, view toggle, Today strip, CV panel, My list
    app.js                 shell logic: routing, shared store, CV, tracker, Today strip
    views/scaleup.js       ported from uk-scaleup-jobs/docs/app.js
    views/transferable.js  ported from uk-transferable-jobs/docs/app.js (+ match.js)
    views/eu.js            ported from eu-games-tech-jobs/docs/app.js
    lib/                   shared helpers: store, cv-read, skills-match, normalise
    data/scaleup/ data/transferable/ data/eu/   each view's existing JSON, as now
    data/status.json       last run time + ok/failed per view
    skills.json taxonomy/ vendor/ icons/ sw.js manifest.webmanifest style.css
  tests/                   node:test unit tests for lib/ and the views' pure functions
  .github/workflows/update.yml
```

### Views and the toggle

- The toggle is a segmented control under the header, sticky on phones. Each view has its own URL hash (`#scaleup`, `#transferable`, `#eu`), so a view can be linked directly.
- The last view used is remembered. A first-time visitor lands on Scale-up.
- Each view module exposes `mount(el, ctx)` and `unmount()`. The `ctx` gives the view the shared store, the CV profile, the tracker and its own data folder.
- Each view's existing tabs (Jobs, Sponsors or Employers, About) stay inside it.

### Shared job format (for the Today strip and My list only)

- Each view keeps its native records for its own rendering.
- A small `normalise(view, record)` turns any record into one shared shape: `{ id, view, title, employer, city, country, url, site, posted, firstSeen, salaryText, family }`.
- The Today strip and My list use only this shared shape.

### CV

- **One upload.** Parsing stays in the browser, using the existing code.
- **Stored profile:** the union of what both matchers need:
  - extracted skills and level, used by Scale-up and EU;
  - skill clusters, used by Transferable.
- **Never stored:** the CV text itself.
- **Remove CV** clears the profile from every view.

### Storage and carry-over

- Every key the new site uses starts with `jd.` (`jd.tracker`, `jd.cv`, `jd.view`, `jd.filters.<view>`).
- **On first load**, the old saved lists are merged into `jd.tracker`:
  - `tracker` holds whatever Scale-up/EU last wrote. Job IDs are matched against both datasets to work out which view each entry belongs to.
  - `tsj.tracker` comes from Transferable.
- **Old keys are left in place**, so nothing is destroyed.
- **Saved lists are keyed by the job's own id** (for example `Ashby:…`), so a role that appears in two views (17 do today) is saved once and shows as saved in both.
- **Last saved wins.** If the same job is saved in two places, the newest saved or applied mark is kept.

### Daily sweep

- One workflow at 05:41 UTC, plus a manual run button.
- It installs Playwright, then runs `run_all.py`.
- `run_all.py` runs each scraper as its own process. A failed view keeps yesterday's data and is shown as "not refreshed today" in the header.
- One commit per run, from `jobs-bot`.
- The Today strip uses each view's `First Seen == today`.

### Old apps

- After the new site is live and its first scheduled run succeeds, each old repo's `docs/index.html` is replaced by a short redirect page. The page links to the matching view and keeps the old data reachable for a week.
- After that, the old repos' daily workflows are switched off.
- Archiving the old repos is left to Jay.

## Testing

- Unit tests (`node --test`) cover:
  - `normalise` for all three record shapes;
  - carry-over merge, including the `tracker` key clash;
  - CV profile union;
  - the Today strip selection.
- The existing `test_match.js` moves to `tests/`.
- Playwright smoke test against a local server:
  - switch all three views;
  - load the sample CVs;
  - save a role in each view and confirm it appears in My list;
  - confirm the console has no errors;
  - check at phone width (400 px).
- Scrapers: each one runs once locally against live sources before the first push.

## Setup only Jay can do

- Copy `REED_API_KEY`, `ADZUNA_APP_ID` and `ADZUNA_APP_KEY` into the new repo's Actions secrets, if he has them. Each portal is skipped until its key is added.
- Turn on GitHub Pages from `main` / `docs`, if it can't be done from the session.

## Left to the builder

- Visual polish of the toggle and Today strip, within the existing dark style.
- How much of the two near-identical Scale-up/EU `app.js` files moves into `lib/`. Shared where it is a clean lift; no forced abstraction.
- Service-worker cache versioning.

## Calls Claude made (Jay to check)

1. **Repo name:** `jobs-dashboard`.
2. **Default view** for first-time visitors: Scale-up.
3. **Daily run time:** 05:41 UTC, the earlier of today's two times.
4. **Old apps:** the old links redirect to the new site, and their daily jobs are switched off after a week.
5. **Today strip:** added, since one daily sweep across all three is the point.
