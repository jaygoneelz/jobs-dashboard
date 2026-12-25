# Jobs Dashboard

Four free job dashboards in one app, refreshed every day:

- **Scale-up (UK):** every UK role at companies licensed to sponsor the Scale-up visa, with each ad's permit signal and the full sponsor list.
- **Transferable (UK):** upload your CV to see which UK role families your experience transfers to, the skills your CV doesn't show yet, ONS pay for each family, and live openings. Covers tech, games, business, hospitality, and media and communications (journalism, editing, PR, content, social media, broadcast, policy). Includes a **visa sponsor check** that searches the full Home Office register of Skilled Worker and Scale-up sponsors.
- **Europe:** games, tech, media and communications roles in Germany, Ireland (including Irish universities' listings on jobs.ac.uk), Finland and the Netherlands, plus iGaming and tech roles in Gibraltar, with visa signals and a check against each country's work-permit salary threshold.
- **UK jobs:** every UK opening tracked, across all kinds of work, ranked against your CV, with no visa framing. For people who don't need sponsorship: UK and Irish citizens, settled status, Graduate or dependant visa holders.

**Open the app:** https://jaygoneelz.github.io/jobs-dashboard/
On Android, open it in Chrome → ⋮ → **Install app**. Link straight to a dashboard with `#scaleup`, `#transferable`, `#eu` or `#ukjobs`.

## Features

- One CV upload ranks roles on every dashboard. The CV is read in your browser (pdf.js, mammoth) and never uploaded. Only the extracted skills, skill groups and level are kept, and **Remove CV** clears them.
- **Matching by meaning:** a small language model (all-MiniLM-L6-v2, hosted here, about 20 MB to download once) compares what each role involves with your CV, in your browser. The daily run builds each advert's fingerprint. It can be switched off, and then roles are ranked by skills only. On the judged test set in `tests/eval`, it puts about 4.3 good fits in the top 10, against 1 to 2.7 for keyword matching.
- **Requirement checks:** adverts are read for minimum years of experience and "no sponsorship" statements. Roles asking for more years than your CV shows move down and carry a warning.
- **Tailored CV notes:** every role says which of your skills to lead with, what the advert mentions that your CV doesn't show, and any years or sponsorship catch. Copy them as plain text.
- **Not for me:** hide a role with a reason (wrong kind of work, too senior or junior, wrong place, not this employer) and similar roles move down.
- **Split view** on wide screens: the list on the left, the picked role's details on the right. Up/Down arrows (or j/k) move through roles.
- **Visa salary check:** roles whose advertised pay is below the Skilled Worker (£41,700, or £33,400 for new entrants) or Scale-up (£39,100) minimum are flagged and can be filtered out. The occupation's going rate can be higher.
- **Application tracker (My list):** move each role through Saved, Applied, Interview, Offer and Rejected, add notes, and get a nudge to follow up 10 days after applying. CSV export.
- **New since your last visit**, **Hide** for roles you've ruled out, and **Share** links that open a specific role (`#view/role-id`).
- The same advert posted in many towns shows once, listing every place, with Apply going to the advert for the town you filtered to.
- **Guided tour** on the first visit (and from **How it works**), and **sample CVs** to try matching without uploading anything.
- **RSS feeds** of new roles: `feeds/scaleup.xml`, `feeds/uk.xml`, `feeds/europe.xml`, rebuilt by the daily run.
- **Feedback:** every role has a Report link that opens a pre-filled GitHub issue form.
- No account, no ads, no tracking: everything you save stays in your browser. Works offline with the last data you loaded.

## How the daily sweep works

`.github/workflows/update.yml` runs `scrapers/run_all.py` every day at 05:41 UTC (and on demand from the Actions tab). The runner starts each dashboard's scraper in its own process and writes `docs/data/status.json`. If one fails, it keeps its previous data and the app marks it "not refreshed today". The others are unaffected.

The data is always committed. If a dashboard didn't refresh, Reed failed, the sponsor register couldn't be downloaded, or more than a quarter of a dashboard's employer boards failed, the run is then marked as failed, so GitHub emails the repository owner. Listings past their closing date are dropped.

| Dashboard | Scraper | Data |
|---|---|---|
| Scale-up | `scrapers/scaleup/` | `docs/data/scaleup/` |
| Transferable | `scrapers/transferable/` (taxonomy in `scrapers/transferable/taxonomy/`, design in `TAXONOMY.md`) | `docs/data/transferable/` |
| EU | `scrapers/eu/` | `docs/data/eu/` |

Jobs come only from employers' public job-board feeds, the official Reed API, the NHS Jobs search feed (published by NHSBSA for other sites to use), the public job feeds of 26 UK universities (`scrapers/transferable/universities.json`) and jobs.ac.uk's public search pages, which its robots.txt allows, for university research software, VR, graphics, simulation and games roles. No site that forbids automated access or uses bot checks is read.

### Reed API key (optional, free)

Add this as a repository secret (Settings → Secrets and variables → Actions). Reed is free; without the key it is skipped.

- `REED_API_KEY`

## Run it locally

```bash
python -m http.server -d docs 8000          # open http://localhost:8000
python scrapers/run_all.py                  # refresh all three datasets
```

## Tests

```bash
node --test 'tests/*.test.mjs'              # shared logic: job format, storage, CV profile, scoring, feedback, tailoring notes
node tests/test_match.cjs samples/cv_game_developer.txt
python -m pytest tests                      # daily runner, scrapers, requirement extraction, security rules
python tests/smoke.py                       # browser checks (needs Playwright and Chrome)
python tests/eval/evaluate.py               # matching quality against the judged test set
```

## Good to know

Not affiliated with GOV.UK, the Home Office, any EU government agency or any employer listed. Nothing here is legal or immigration advice. Each dashboard's About section lists its sources, licences and caveats.

## Licence

[PolyForm Noncommercial 1.0.0](LICENSE). You're free to use, study and change this code for any noncommercial purpose. Commercial use needs my written permission.
