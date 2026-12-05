# Jobs Dashboard Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One GitHub Pages site and repo (`jaygoneelz/jobs-dashboard`) with a toggle between the Scale-up, Transferable and EU job dashboards. The three share one CV, one saved list, a Today strip and one daily sweep.

**Architecture:**
- **Front end:** the three existing front ends become view modules mounted by a small shell. Shared code lives in `docs/lib/` as ES modules, with unit tests under `node --test`.
- **Scrapers:** the three scrapers move in almost unchanged and write to `docs/data/<view>/`. A runner isolates each one and writes `docs/data/status.json`.

**Tech Stack:**
- Plain JS (ES modules plus the existing classic scripts), with the vendored pdf.js and mammoth.
- Python 3.12 scrapers, with Playwright for Revolut.
- GitHub Actions and GitHub Pages.
- `node:test` for unit tests; pytest for the runner; Playwright (Python) for the smoke test.

**Spec:** `docs/superpowers/specs/2026-12-05-jobs-dashboard-design.md`

**Sources (read-only, cloned at `/home/claude/`):**
- `uk-scaleup-jobs`
- `uk-transferable-jobs`
- `eu-games-tech-jobs`

## Global Constraints

- **Commit identity:** `Jaygovindhan Neelanarayanan <jaygoneelz@users.noreply.github.com>`. No `Co-Authored-By` or `Claude-Session` trailer lines.
- **Storage keys:** every key the new site writes starts with `jd.`. Old keys (`tracker`, `filters`, `cvProfile`, `tsj.*`) are read, never deleted.
- **CV handling:** CV text is never stored or sent anywhere. Only the extracted profile is stored.
- **View ids:** `scaleup`, `transferable`, `eu`. Hashes: `#scaleup`, `#transferable`, `#eu`. The default for first-time visitors is `scaleup`.
- **Schedule:** the workflow runs daily at cron `41 5 * * *`, plus `workflow_dispatch`, and installs `playwright==1.48.0` chromium.
- **Secrets:** `REED_API_KEY`, `ADZUNA_APP_ID` and `ADZUNA_APP_KEY`, all optional. A portal without its key is skipped.
- **Failed sweep:** a view whose sweep fails keeps its previous data.
- **Phone layout:** works at 400 px wide with no horizontal scroll.
- **Code style:** no banner comments, and comments only where they earn it.

## Review Focus

1. **First run of a view.** On a view's first run every role is first seen today: Transferable has 207. The Today strip shows at most 8 per view, plus a "+N more in <view>" link. (Task 4)
2. **Corrupt or foreign old storage.** Old keys may hold `null`, a string, or the wrong shape. Carry-over skips them without throwing and still loads the rest. (Task 2)
3. **A missing data file.** A view whose `jobs.json` is missing or returns 404 (for example, its first sweep failed) shows "This dashboard hasn't been refreshed yet." The other views and the Today strip still work. (Task 5)
4. **The same role in two views.** 17 IDs appear in both Scale-up and Transferable. Saving one in either view marks it saved in both, and My list shows it once. (Tasks 2, 5)
5. **Unknown or old hash.** A hash like `#jobs` or `#foo` falls back to the last-used view, or to `scaleup`, without an error. (Task 5)

---

### Task 1: Repo, moved scrapers, isolated runner, daily workflow

**Files:**
- Create: `scrapers/scaleup/` (copy of `uk-scaleup-jobs/scraper/*`)
- Create: `scrapers/transferable/` (copy of `uk-transferable-jobs/scraper/*` and `taxonomy/*`)
- Create: `scrapers/eu/` (copy of `eu-games-tech-jobs/scraper/*`)
- Modify: each `scrapers/<v>/update.py`. The data directory becomes `Path(os.environ.get('JD_DATA_DIR', <old default>))`, and the `ROOT` paths are fixed so the taxonomy and boards still resolve.
- Create: `scrapers/run_all.py`
- Create: `docs/data/{scaleup,transferable,eu}/` (seeded from each repo's current `docs/data`), `docs/taxonomy/`, `docs/skills.json`, `docs/vendor/`, `docs/icons/`
- Create: `.github/workflows/update.yml`, `.gitignore`, `README.md`
- Test: `tests/test_run_all.py`

**Interfaces:**
- Produces: `run_all.main(views: list[str] = VIEWS, root: Path = ROOT) -> dict`. Each view runs `python scrapers/<v>/update.py` as a subprocess with `JD_DATA_DIR=docs/data/<v>` and a 40-minute timeout per view.
- Produces: `docs/data/status.json`, shaped `{"updated_at": iso, "views": {"<v>": {"ok": bool, "refreshed_at": iso|null, "error": str}}}`. A failed view keeps its previous `refreshed_at`.

- [ ] **Step 1: Write the failing tests**

```python
def test_failed_view_keeps_old_data(tmp_path):
    root = fake_repo(tmp_path, ok=['scaleup', 'eu'], fail=['transferable'])
    before = (root / 'docs/data/transferable/jobs.json').read_text()
    status = run_all.main(root=root)
    assert status['views']['transferable']['ok'] is False
    assert status['views']['scaleup']['ok'] is True
    assert (root / 'docs/data/transferable/jobs.json').read_text() == before
    assert json.loads((root / 'docs/data/status.json').read_text()) == status

def test_failed_view_keeps_previous_refreshed_at(tmp_path):
    root = fake_repo(tmp_path, ok=['scaleup', 'eu'], fail=['transferable'],
                     prior={'transferable': '2026-12-04T05:41+00:00'})
    assert run_all.main(root=root)['views']['transferable']['refreshed_at'] == '2026-12-04T05:41+00:00'
```

`fake_repo` writes a stub `scrapers/<v>/update.py` for each view. A stub either writes `$JD_DATA_DIR/jobs.json` or runs `sys.exit(1)`.

- [ ] **Step 2: Run the tests and see them fail**

Run: `pytest tests/test_run_all.py -q`
Expected: FAIL with `ModuleNotFoundError: run_all`

- [ ] **Step 3: Implement `run_all.main`, copy the scrapers in and set `JD_DATA_DIR`**

- [ ] **Step 4: Run the unit tests and see them pass**

Run: `pytest tests/test_run_all.py -q`
Expected: PASS

- [ ] **Step 5: Run each real scraper once against live sources**

Run: `CHROME_PATH=/usr/bin/google-chrome python scrapers/run_all.py`
Expected: all three `ok: true`, with role counts within ±20% of today's (196 / 207 / 266).

- [ ] **Step 6: Write the workflow**

The workflow has one job:
1. checkout and setup-python 3.12;
2. `pip install playwright==1.48.0 openpyxl==3.1.5` and `python -m playwright install --with-deps chromium`;
3. `python scrapers/run_all.py`, with the three secrets passed in;
4. commit `docs/data` as `jobs-bot` with the message `Update jobs YYYY-MM-DD`.

- [ ] **Step 7: Commit**

`git commit -m "Move the three scrapers in behind one isolated daily runner"`

### Task 2: Shared storage and carry-over

**Files:**
- Create: `docs/lib/store.js`
- Create: `docs/lib/package.json` with `{"type":"module"}`
- Test: `tests/store.test.mjs`

**Interfaces:**
- Produces: `store.get(key, fallback)`, `store.set(key, value)` and `store.del(key)`. Keys are auto-prefixed with `jd.`, and storage errors are swallowed.
- Produces: `migrate(ls, datasets) -> { tracker, cv }`.
  - `ls` is a Storage-like object.
  - `datasets` is `{ scaleup: Set<id>, eu: Set<id>, transferable: Set<id> }`.
  - It runs once and then sets `jd.migrated = 1`.
- Produces: the tracker entry shape `{ view, saved: bool, applied: 'YYYY-MM-DD'|null, at: iso, job: NormalisedJob }`, keyed by the raw job id (for example `Ashby:00f6…`).
- Produces: `trackerToggle(tracker, job: NormalisedJob, kind: 'saved'|'applied', today) -> tracker`. It removes the entry when neither mark is set.

- [ ] **Step 1: Write the failing tests**

```js
test('old tracker split by dataset', () => {
  const ls = mem({ tracker: { 'Ashby:a': { saved: true, snapshot: { Title: 'X' } }, 'Greenhouse:g': { applied: '2026-12-01' } },
                   'tsj.tracker': { 'Pinpoint:p': { saved: true, title: 'Y' } } });
  const { tracker } = migrate(ls, { scaleup: new Set(['Ashby:a']), eu: new Set(['Greenhouse:g']), transferable: new Set(['Pinpoint:p']) });
  assert.equal(tracker['Ashby:a'].view, 'scaleup');
  assert.equal(tracker['Greenhouse:g'].applied, '2026-12-01');
  assert.equal(tracker['Pinpoint:p'].job.title, 'Y');
});
test('id in two old trackers: applied beats saved, newest wins', () => { /* same id in tracker (saved) and tsj.tracker (applied) -> applied kept */ });
test('closed role (id in no dataset) is kept, view guessed from source key', () => { /* tracker -> 'scaleup', tsj.tracker -> 'transferable' */ });
test('garbage old values do not throw', () => {
  for (const bad of ['null', '"x"', '[1,2]', '{bad json']) assert.doesNotThrow(() => migrate(memRaw({ tracker: bad, 'tsj.tracker': bad, cvProfile: bad }), sets()));
});
test('runs once and never deletes old keys', () => { /* second call returns stored jd.tracker; ls still has 'tracker' and 'tsj.tracker' */ });
```

- [ ] **Step 2: Run the tests and see them fail**

Run: `node --test tests/`
Expected: FAIL, cannot find `../docs/lib/store.js`

- [ ] **Step 3: Implement `store.js`**

Old Scale-up/EU entries carry `snapshot` with Title-Case fields. Old Transferable entries are the whole job record. Both go through `normalise` (Task 3) into `job`. Write Task 3's `normalise` first if you are working in order.

- [ ] **Step 4: Run the tests and see them pass**

Run: `node --test tests/`
Expected: PASS

- [ ] **Step 5: Commit**

### Task 3: Shared job format

**Files:**
- Create: `docs/lib/normalise.js`
- Test: `tests/normalise.test.mjs`

**Interfaces:**
- Produces: `normalise(view, record) -> { id, view, title, employer, city, country, url, site, posted, firstSeen, salaryText, family }`.
  - Missing fields become `''`.
  - `url` passes only `^https?://`, otherwise `''`.
  - `country` is `'UK'` for scaleup and transferable, and `record.Country` for eu.
- Field mapping:
  - **scaleup and eu:** `Job ID`, `Title`, `Employer`, `City`, `Apply URL`, `Source`, `Date Posted`, `First Seen`, `Family`, plus `Salary (GBP)` (scaleup) or `Salary` (eu).
  - **transferable:** `id`, `title`, `employer`, `city`, `url`, `site`, `posted`, `first_seen`, `salary`, `family`.

- [ ] **Step 1: Write the failing tests, one for each view, using the first record of each repo's real `jobs.json`**

Check the exact values in each record. Also test that a `javascript:` URL becomes `''`.

- [ ] **Step 2: Run the tests and see them fail**

Run: `node --test tests/`
Expected: FAIL

- [ ] **Step 3: Implement `normalise`**

- [ ] **Step 4: Run the tests and see them pass**

Run: `node --test tests/`
Expected: PASS

- [ ] **Step 5: Commit**

### Task 4: Today strip selection and shared CV profile

**Files:**
- Create: `docs/lib/today.js`
- Create: `docs/lib/cv.js`
- Move: `docs/match.js` (classic script, unchanged)
- Test: `tests/today.test.mjs`, `tests/cv.test.mjs`
- Move: `uk-transferable-jobs/taxonomy/test_match.js` → `tests/test_match.cjs`

**Interfaces:**
- Produces: `pickToday(byView: {view: NormalisedJob[]}, status, today, rank?: (job) => number, cap = 8) -> [{ view, jobs: NormalisedJob[], more: number }]`.
  - It picks jobs with `firstSeen === today`.
  - It skips a view whose `status.views[view].ok` is false.
  - When `rank` is given, it sorts by rank descending; otherwise by `posted` descending.
- Produces: `buildProfile(text, { vocab, tax, Matcher }) -> { label, savedAt, su: { skills, families, level }, tr: <Matcher.analyse output> }`. `su` uses the Scale-up/EU algorithm (lifted from `uk-scaleup-jobs/docs/app.js:85-104`); `tr = Matcher.analyse(text, tax)`.
- Produces: `readCvFile(file) -> Promise<string>`, which lazy-loads `vendor/pdf.min.js` and `vendor/mammoth.browser.min.js` as in the existing apps. Browser only, with no unit test.

- [ ] **Step 1: Write the failing tests**

```js
test('caps each view at 8 with a more count', () => { /* 207 transferable today -> jobs.length 8, more 199 */ });
test('skips views that failed today', () => { /* status.views.eu.ok=false -> no eu group */ });
test('profile from the sample game-dev CV has both halves and no text', () => {
  const p = buildProfile(read('samples/cv_game_developer.txt'), deps());
  assert.ok(p.su.skills.includes('Unity'));
  assert.ok(Object.keys(p.tr.clusters).length > 0);
  assert.ok(!JSON.stringify(p).includes(read('samples/cv_game_developer.txt').slice(0, 80)));
});
```

- [ ] **Step 2: Run the tests and see them fail**

Run: `node --test tests/`
Expected: FAIL

- [ ] **Step 3: Implement `today.js` and `cv.js`, copy `samples/` in, and keep `test_match.cjs` working**

- [ ] **Step 4: Run the tests and see them pass**

Run: `node --test tests/ && node tests/test_match.cjs samples/cv_game_developer.txt`
Expected: PASS, and the matcher prints Strong/Moderate bands as before.

- [ ] **Step 5: Commit**

### Task 5: Shell: toggle, routing, CV panel, Today strip, My list

**Files:**
- Create: `docs/index.html`, `docs/app.js` (module), `docs/style.css`. The style is built from the three apps' shared dark style.
- Test: `tests/smoke.py` (Playwright, run against `python -m http.server -d docs`)

**Interfaces:**
- Consumes: Tasks 2–4.
- Produces the view contract. Each view module default-exports `{ id, label, mount(el, ctx), unmount() }`. The `ctx` holds:
  - `ctx.data(path) -> Promise<json|null>`, which reads `data/<view>/<path>` and returns null on 404;
  - `ctx.profile()`;
  - `ctx.onProfile(cb)`;
  - `ctx.isTracked(id)`;
  - `ctx.toggle(job, kind)`;
  - `ctx.filters` (`get()`/`set(v)` under `jd.filters.<view>`);
  - `ctx.status`.
- Header:
  - The title is "Jobs Dashboard".
  - A segmented toggle (Scale-up UK · Transferable UK · Countries EU) sits under the header and is sticky on phones.
  - Each toggle segment shows "updated <date>" or "not refreshed today".
- Body, top to bottom: the CV panel (one upload, Remove CV), the Today strip, the active view, and My list (a drawer or tab across all views, with CSV export).
- Hash routing:
  - A known view hash mounts that view.
  - Anything else falls back to `jd.view`, then to `scaleup`.
  - A view's own inner tabs must not write to `location.hash`.

- [ ] **Step 1: Write the failing smoke test**

The test covers:
- the toggle reaches all three views;
- `#foo` lands on the last view;
- uploading `samples/cv_game_developer.txt` shows a profile and the Today strip reorders;
- removing `docs/data/eu/jobs.json` (in a temp copy of `docs/`) shows "This dashboard hasn't been refreshed yet." for EU while Scale-up still renders;
- no `pageerror` events;
- no horizontal scroll at 400 px.

Use stub views that render "<label> view" until Tasks 6–7 land.

- [ ] **Step 2: Run the smoke test and see it fail**

Run: `python -I tests/smoke.py`
Expected: FAIL

- [ ] **Step 3: Implement the shell**

- [ ] **Step 4: Run the smoke test and see it pass**

Run: `python -I tests/smoke.py`
Expected: PASS

- [ ] **Step 5: Commit**

### Task 6: Scale-up and EU views

**Files:**
- Create: `docs/views/jobboard.js`. This is the shared engine lifted from `uk-scaleup-jobs/docs/app.js`. The Scale-up and EU files differ by about 150 lines: labels, permit/visa/threshold badges, EU country and language filters, and Sponsors vs Employers.
- Create: `docs/views/scaleup.js` and `docs/views/eu.js`, each a thin config over `jobboard.js`.
- Modify: `tests/smoke.py`

**Interfaces:**
- Consumes: the Task 5 view contract.
- `jobboard.js` exports `makeJobBoard(config) -> View`. The config holds `{ id, label, jobsFile: 'jobs.json', orgFile: 'sponsors.json'|'employers.json', orgLabel, badges(job) -> [text, cls][], extraFilters: [...] }`.
- All `store.*` calls become `ctx.filters` or `ctx.toggle`. The view's own CV upload UI is removed; it uses `ctx.profile().su`. Each view's About tab text is kept.

- [ ] **Step 1: Extend the smoke test**

For each of these views, the smoke test checks that:
- the card count equals `jobs.json` length when filters are cleared;
- the Sponsors/Employers tab lists entries;
- with the sample CV, the first card has a Strong or Good tier;
- saving a card puts it in My list.

- [ ] **Step 2: Run it and see it fail**

Run: `python -I tests/smoke.py`
Expected: FAIL

- [ ] **Step 3: Port the views**

- [ ] **Step 4: Run all tests and see them pass**

Run: `python -I tests/smoke.py && node --test tests/`
Expected: PASS

- [ ] **Step 5: Commit**

### Task 7: Transferable view

**Files:**
- Create: `docs/views/transferable.js`, ported from `uk-transferable-jobs/docs/app.js`
- Modify: `tests/smoke.py`

**Interfaces:**
- Consumes: the Task 5 view contract. It reads `ctx.profile().tr` instead of its own `tsj.profile`, and uses `window.Matcher` from `match.js`.

- [ ] **Step 1: Extend the smoke test**

The smoke test checks that:
- with the sample CV, role-family cards appear with bands, and a "Not shown in your CV" list appears;
- opening a family filters openings;
- a role whose id is also in Scale-up shows as saved after it was saved in the Scale-up view.

- [ ] **Step 2: Run it and see it fail**

Run: `python -I tests/smoke.py`
Expected: FAIL

- [ ] **Step 3: Port the view**

- [ ] **Step 4: Run all tests and see them pass**

Run: `python -I tests/smoke.py && node --test tests/`
Expected: PASS

- [ ] **Step 5: Commit**

### Task 8: PWA, README, publish

**Files:**
- Create: `docs/sw.js` (cache name `jd-shell-v1`; app files are revalidated as in Transferable's service worker), `docs/manifest.webmanifest` (name "Jobs Dashboard", `start_url: "./"`, existing icons)
- Modify: `README.md` (what each view is, the live link, sources, the privacy line, and the setup line about secrets)

- [ ] **Step 1: Run the smoke test with the service worker on**

The test reloads the page offline and checks that the shell and the last data still render.

Run: `python -I tests/smoke.py`
Expected: FAIL first, then PASS once the service worker is in place.

- [ ] **Step 2: Create the GitHub repo and push**

1. Run `add_repo` with push access to `jaygoneelz/jobs-dashboard`. If the repo doesn't exist, create it with `gh repo create --public`.
2. Push `main`.
3. Turn on Pages from `main:/docs` via `gh api`. If that fails, Jay turns it on.

- [ ] **Step 3: Verify the live site**

Run the smoke test against `https://jaygoneelz.github.io/jobs-dashboard/`.
Expected: PASS

- [ ] **Step 4: Commit**

### Task 9: Point the old apps at the new site (after the first scheduled run succeeds)

**Files:**
- Modify, in each old repo: `docs/index.html` becomes a redirect page. It meta-refreshes to `https://jaygoneelz.github.io/jobs-dashboard/#<view>` and shows a visible link. The data files are left in place.

- [ ] **Step 1: Check the first scheduled run**

Wait until `status.json` shows all three views with `ok: true` from a scheduled run.

- [ ] **Step 2: Push the redirects and check them**

Expected: each old link lands on the right view, and saved lists show up because they were carried over.

- [ ] **Step 3: Tell Jay to switch off the old workflows after a week**

The Actions settings aren't reachable from this session.
