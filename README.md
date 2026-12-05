# Jobs Dashboard

Three free job dashboards in one app, refreshed every day:

- **Scale-up (UK):** every UK role at companies licensed to sponsor the Scale-up visa, with each ad's permit signal and the full sponsor list.
- **Transferable (UK):** upload your CV to see which UK role families your experience transfers to, the skills your CV doesn't show yet, ONS pay for each family, and live openings. Covers tech, games, business, hospitality, and media and communications (journalism, editing, PR, content, social media, broadcast, policy). Includes a **visa sponsor check** that searches the full Home Office register of Skilled Worker and Scale-up sponsors.
- **Countries (EU):** games, tech, media and communications roles in Germany, Ireland, Finland and the Netherlands, with visa signals and a check against each country's work-permit salary threshold.

**Open the app:** https://jaygoneelz.github.io/jobs-dashboard/
On Android, open it in Chrome → ⋮ → **Install app**. Link straight to a dashboard with `#scaleup`, `#transferable` or `#eu`.

## Features

- One CV upload ranks roles on all three dashboards. The CV is read in your browser (pdf.js, mammoth) and never uploaded. Only the extracted skills, skill groups and level are kept, and **Remove CV** clears them.
- **New today** lists the roles first seen in the latest daily sweep, up to 8 per dashboard, best matches first when a CV is loaded.
- **My list** keeps saved and applied roles from every dashboard in one place on your device, with CSV export. Saved lists from the old separate apps are carried over automatically.
- Works offline with the last data you loaded.

## How the daily sweep works

`.github/workflows/update.yml` runs `scrapers/run_all.py` every day at 05:41 UTC (and on demand from the Actions tab). The runner starts each dashboard's scraper in its own process and writes `docs/data/status.json`. If one fails, it keeps its previous data and the app marks it "not refreshed today". The other two are unaffected.

| Dashboard | Scraper | Data |
|---|---|---|
| Scale-up | `scrapers/scaleup/` | `docs/data/scaleup/` |
| Transferable | `scrapers/transferable/` (taxonomy in `scrapers/transferable/taxonomy/`, design in `TAXONOMY.md`) | `docs/data/transferable/` |
| EU | `scrapers/eu/` | `docs/data/eu/` |

Jobs come only from employers' public job-board feeds and the official Reed and Adzuna APIs. No site that forbids automated access or uses bot checks is read.

### API keys (optional)

Add these as repository secrets (Settings → Secrets and variables → Actions). A portal without its key is skipped.

- `REED_API_KEY`
- `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`

## Run it locally

```bash
python -m http.server -d docs 8000          # open http://localhost:8000
python scrapers/run_all.py                  # refresh all three datasets
```

## Tests

```bash
node --test 'tests/*.test.mjs'              # shared logic: job format, storage carry-over, Today strip, CV profile, scoring
node tests/test_match.cjs samples/cv_game_developer.txt
python -m pytest tests/test_run_all.py      # daily runner isolation
python tests/smoke.py                       # browser checks (needs Playwright and Chrome)
```

## Good to know

Not affiliated with GOV.UK, the Home Office, any EU government agency or any employer listed. Nothing here is legal or immigration advice. Each dashboard's About section lists its sources, licences and caveats.
