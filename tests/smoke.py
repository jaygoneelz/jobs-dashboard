"""Browser smoke test: python -I tests/smoke.py [base_url]. Serves docs/ locally unless a URL is given."""
import functools, http.server, json, shutil, sys, tempfile, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
CV = ROOT / 'samples' / 'cv_game_developer.txt'
CHROME = '/usr/bin/google-chrome'
failures = []


def check(cond, what):
    print(('ok   ' if cond else 'FAIL ') + what, flush=True)
    if not cond:
        failures.append(what)


def serve(directory):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=str(directory))
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f'http://127.0.0.1:{srv.server_port}/'


def page_for(browser, errors, width=400, init=None):
    ctx = browser.new_context(viewport={'width': width, 'height': 900}, color_scheme='dark', service_workers='block')
    if init:
        ctx.add_init_script(init)
    pg = ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(str(e)))
    return pg


def view_of(pg):
    return pg.get_attribute('#jd-view', 'data-view')


def no_hscroll(pg):
    return pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth')


def shell_checks(browser, base):
    errors = []
    pg = page_for(browser, errors)
    pg.goto(base, wait_until='networkidle')
    check(view_of(pg) == 'scaleup', 'first visit lands on Scale-up')
    for v in ['transferable', 'eu', 'scaleup', 'transferable']:
        pg.click(f'.switch [data-view={v}]')
        pg.wait_for_function(f"document.querySelector('#jd-view').dataset.view === '{v}'")
    check(pg.evaluate('location.hash') == '#transferable', 'toggle writes the view hash')
    pg.goto(base + '#foo', wait_until='networkidle')
    check(view_of(pg) == 'transferable', 'unknown hash falls back to the last view')
    pg.goto(base + '#eu', wait_until='networkidle')
    check(view_of(pg) == 'eu', '#eu opens EU directly')
    check(pg.locator('.switch [data-view] .when').count() == 4, 'each toggle shows when it was refreshed')

    pg.set_input_files('#jd-cv-file', str(CV))
    pg.wait_for_selector('#jd-cv-loaded:not([hidden])')
    check(CV.name in pg.inner_text('#jd-cv-name'), 'CV loads once for the whole site')
    stored = pg.evaluate("localStorage.getItem('jd.cv')")
    check(stored and 'Unity' in stored and 'Gameplay programmer and technical artist' not in stored, 'stored profile has skills but no CV text')
    check(pg.locator('#jd-today').count() == 0, 'no separate New today strip')
    check(no_hscroll(pg), 'no horizontal scroll at 400px')
    pg.click('#jd-cv-clear')
    check(pg.evaluate("localStorage.getItem('jd.cv')") is None, 'Remove CV clears the stored profile')
    check(not errors, f'no page errors ({errors[:2]})')


def carry_over_checks(browser, base):
    errors = []
    jobs = json.loads((ROOT / 'docs/data/scaleup/jobs.json').read_text())
    tjobs = json.loads((ROOT / 'docs/data/transferable/jobs.json').read_text())
    sid, tid = jobs[0]['Job ID'], tjobs[0]['id']
    old = {
        'tracker': {sid: {'saved': True, 'snapshot': {'Title': jobs[0]['Title'], 'Employer': jobs[0]['Employer']}},
                    'Lever:closed': {'applied': '2026-11-01', 'snapshot': {'Title': 'Closed role'}}},
        'tsj.tracker': {tid: {**tjobs[0], 'saved': True}},
    }
    init = "if (!sessionStorage.seeded) { sessionStorage.seeded = 1; " + ''.join(
        f"localStorage.setItem({json.dumps(k)}, {json.dumps(json.dumps(v))});" for k, v in old.items()) + " }"
    pg = page_for(browser, errors, init=init)
    pg.goto(base, wait_until='networkidle')
    pg.click('#jd-mylist-btn')
    rows = pg.locator('#jd-mylist .list-row')
    check(rows.count() == 3, f'old saved lists carried over into My list ({rows.count()})')
    check('Closed role' in pg.inner_text('#jd-mylist'), 'closed roles stay in My list')
    check(pg.evaluate("localStorage.getItem('tracker') !== null && localStorage.getItem('tsj.tracker') !== null"), 'old keys are left in place')
    check(not errors, f'no page errors in carry-over ({errors[:2]})')


def missing_data_checks(browser):
    tmp = Path(tempfile.mkdtemp())
    shutil.copytree(ROOT / 'docs', tmp / 'docs')
    (tmp / 'docs/data/eu/jobs.json').unlink()
    srv, base = serve(tmp / 'docs')
    errors = []
    pg = page_for(browser, errors)
    pg.goto(base + '#eu', wait_until='networkidle')
    check("This dashboard hasn't been refreshed yet." in pg.inner_text('#jd-view'), 'missing EU data shows a message')
    pg.click('.switch [data-view=scaleup]')
    pg.wait_for_function("document.querySelector('#jd-view').dataset.view === 'scaleup'")
    check("hasn't been refreshed" not in pg.inner_text('#jd-view'), 'Scale-up still works when EU data is missing')
    check(not errors, f'no page errors with missing data ({errors[:2]})')
    srv.shutdown()
    shutil.rmtree(tmp)


EXTRA = []  # view checks register here: fn(browser, base)


def board_checks(browser, base):
    for view, org_file in [('scaleup', 'sponsors.json'), ('eu', 'employers.json')]:
        errors = []
        jobs = json.loads((ROOT / f'docs/data/{view}/jobs.json').read_text())
        orgs = json.loads((ROOT / f'docs/data/{view}/{org_file}').read_text())
        pg = page_for(browser, errors)
        pg.goto(base + '#' + view, wait_until='networkidle')
        pg.wait_for_selector('#jd-view #cards .card')
        check(pg.locator('#jd-view #cards .card').count() == len(jobs), f'{view}: all {len(jobs)} roles listed with no CV')
        check(pg.locator('#jd-view #cv-file').count() == 0, f'{view}: no second CV upload inside the view')
        pg.click('#jd-view .tab[data-tab=sponsors]')
        check(pg.locator('#jd-view #sponsors .sponsor').count() == len(orgs), f'{view}: org tab lists all {len(orgs)} entries')
        pg.click('#jd-view .tab[data-tab=about]')
        if view == 'eu':
            check(pg.locator('#jd-view #thr-list li').count() >= 4, 'eu: salary thresholds listed in About')
        check(pg.locator('#jd-view .tab[data-tab=tracker]').count() == 0, f'{view}: per-view My list tab removed')
        pg.click('#jd-view .tab[data-tab=jobs]')
        check(pg.evaluate('location.hash') == '#' + view, f'{view}: inner tabs leave the hash alone')
        pg.set_input_files('#jd-cv-file', str(CV))
        pg.wait_for_selector('#jd-view #cv-families .chip')
        first = pg.locator('#jd-view #cards .card').first
        check(first.locator('.badge.strong, .badge.good').count() == 1, f'{view}: with the sample CV the top role is a Strong or Good match')
        title = first.locator('.title').inner_text()
        first.locator('.star').click()
        check(pg.inner_text('#jd-mylist-count') == '(1)', f'{view}: saving a role adds it to My list')
        pg.click('#jd-mylist-btn')
        check(title in pg.inner_text('#jd-mylist'), f'{view}: saved role shows in My list')
        pg.click('#jd-mylist-btn')
        check(no_hscroll(pg), f'{view}: no horizontal scroll at 400px')
        check(not errors, f'{view}: no page errors ({errors[:2]})')


EXTRA.append(board_checks)


def transferable_checks(browser, base):
    errors = []
    su = {j['Job ID']: j for j in json.loads((ROOT / 'docs/data/scaleup/jobs.json').read_text())}
    tr = json.loads((ROOT / 'docs/data/transferable/jobs.json').read_text())
    shared = next((j for j in tr if j['id'] in su), None)
    pg = page_for(browser, errors)
    pg.goto(base + '#transferable', wait_until='networkidle')
    pg.wait_for_selector('#jd-view .fam')
    check(pg.locator('#jd-view #cv-file').count() == 0, 'transferable: no second CV upload inside the view')
    check(pg.locator('#jd-view #jobs .job').count() > 0, 'transferable: openings listed with no CV')
    pg.set_input_files('#jd-cv-file', str(CV))
    pg.wait_for_selector('#jd-view .fam .band')
    check(pg.locator('#jd-view .fam .band.strong').count() >= 1, 'transferable: CV ranks role families with bands')
    check(pg.locator('#jd-view .fam details.gaps').count() >= 1, 'transferable: shows skills not shown in the CV')
    btn = pg.locator('#jd-view .fam button:has-text("Show openings")').first
    fam_count = int(btn.locator('xpath=..').locator('span').inner_text().split()[0])
    btn.click()
    pg.wait_for_timeout(300)
    fid = pg.input_value('#jd-view #f-family')
    check(bool(fid), 'transferable: Show openings sets the family filter')
    check(pg.locator('#jd-view #jobs .job').count() == min(fam_count, 40), f'transferable: family filter shows its {fam_count} openings')
    check(pg.evaluate('location.hash') == '#transferable', 'transferable: inner tabs leave the hash alone')
    if shared:
        pg.goto(base + '#scaleup', wait_until='networkidle')
        pg.wait_for_selector('#jd-view #cards .card')
        pg.click('#jd-view #toggle-filters')
        pg.select_option('#jd-view select[data-f=match]', '')
        pg.fill('#jd-view #q', su[shared['id']]['Title'])
        pg.wait_for_timeout(400)
        pg.locator('#jd-view #cards .card').filter(has_text=su[shared['id']]['Employer']).first.locator('.star').click()
        pg.goto(base + '#transferable', wait_until='networkidle')
        pg.wait_for_selector('#jd-view #jobs .job')
        pg.click('#jd-view #reset')
        pg.fill('#jd-view #f-q', shared['title'])
        pg.wait_for_timeout(300)
        row = pg.locator('#jd-view #jobs .job').filter(has_text=shared['employer']).first
        check(row.locator('.save').inner_text() == 'Saved ✓', 'transferable: a role saved in Scale-up shows as saved here')
        pg.click('#jd-mylist-btn')
        check(pg.locator('#jd-mylist .list-row').count() == 1, 'a role in two dashboards appears once in My list')
        pg.click('#jd-mylist-btn')
    check(no_hscroll(pg), 'transferable: no horizontal scroll at 400px')
    check(not errors, f'transferable: no page errors ({errors[:2]})')


EXTRA.append(transferable_checks)


def sponsor_checks(browser, base):
    errors = []
    pg = page_for(browser, errors)
    pg.goto(base + '#transferable', wait_until='networkidle')
    pg.wait_for_selector('#jd-view #sp-q')
    check('licensed sponsor' in pg.inner_text('#jd-view #sponsors-section').lower(), 'sponsor check explains the register')
    pg.fill('#jd-view #sp-q', 'telegraph media')
    pg.wait_for_selector('#jd-view #sp-results li', timeout=20000)
    names = pg.locator('#jd-view #sp-results li .sp-name').all_inner_texts()
    check('Telegraph Media Group Limited' in names, f'register search finds Telegraph ({names[:3]})')
    check('Skilled Worker' in pg.inner_text('#jd-view #sp-results li:first-child'), 'register results show the route')
    btn = pg.locator('#jd-view #sp-results button.sp-open').first
    if btn.count():
        btn.click()
        pg.wait_for_timeout(400)
        emps = pg.locator('#jd-view #jobs .job .job-meta').all_inner_texts()
        check(emps and all('Telegraph' in e for e in emps), f'Show openings filters to that employer ({len(emps)})')
    pg.fill('#jd-view #sp-q', 'zzqqxx')
    pg.wait_for_timeout(300)
    check('No employer' in pg.inner_text('#jd-view #sp-status'), 'unknown employer says it is not on the register')
    check(no_hscroll(pg), 'sponsor check: no horizontal scroll at 400px')
    check(not errors, f'sponsor check: no page errors ({errors[:2]})')


EXTRA.append(sponsor_checks)


def visa_filter_checks(browser, base):
    errors = []
    tr = json.loads((ROOT / 'docs/data/transferable/jobs.json').read_text())
    pg = page_for(browser, errors)
    pg.goto(base + '#transferable', wait_until='networkidle')
    pg.wait_for_selector('#jd-view #jobs .job')
    pg.click('#jd-view #reset')
    opts = pg.locator('#jd-view #f-sponsor option').all_inner_texts()
    check(len(opts) == 3 and 'Graduate visa' in opts[2], f'visa filter has all / sponsors / not on register ({opts})')
    check(pg.locator('#jd-view #jobs .job').count() == min(len(tr), 40), 'all jobs shown by default, sponsored or not')
    pg.select_option('#jd-view #f-sponsor', 'yes')
    pg.wait_for_timeout(300)
    badges = pg.locator('#jd-view #jobs .job').evaluate_all("els => els.map(e => e.querySelector('.badge.sponsor') ? 1 : 0)")
    check(badges and all(badges), 'sponsors only: every job has a licensed-sponsor badge')
    pg.select_option('#jd-view #f-sponsor', 'no')
    pg.wait_for_timeout(300)
    n_no = sum(1 for j in tr if not j.get('sponsor'))
    nos = pg.locator('#jd-view #jobs .job').evaluate_all("els => els.map(e => e.querySelector('.badge.nosponsor') ? 1 : 0)")
    check(len(nos) == min(n_no, 40) and n_no > 0 and all(nos), f'not on register: {n_no} jobs, each badged')
    check(not errors, f'visa filter: no page errors ({errors[:2]})')


EXTRA.append(visa_filter_checks)


def cv_switch_checks(browser, base):
    errors = []
    J = ROOT / 'samples' / 'cv_journalist.txt'
    pg = page_for(browser, errors)
    pg.goto(base + '#transferable', wait_until='networkidle')
    pg.wait_for_selector('#jd-view #jobs .job')
    pg.set_input_files('#jd-cv-file', str(J))
    pg.wait_for_selector('#jd-view .fam .band')
    pg.locator('#jd-view .fam button:has-text("Show openings")').first.click()
    pg.select_option('#jd-view #f-strength', 'Strong')
    pg.select_option('#jd-view #f-city', index=1)
    city = pg.input_value('#jd-view #f-city')
    pg.set_input_files('#jd-cv-file', str(CV))
    pg.wait_for_timeout(800)
    check(pg.input_value('#jd-view #f-family') == '' and pg.input_value('#jd-view #f-strength') == '',
          'transferable: a new CV clears the previous CV\'s family and strength filters')
    check(pg.input_value('#jd-view #f-city') == city, 'transferable: a new CV keeps preferences like city')
    pg.click('#jd-view #reset')
    check(pg.locator('#jd-view #jobs .job').count() > 0, 'transferable: openings show for the new CV')
    pg.reload(wait_until='networkidle')
    pg.wait_for_selector('#jd-view #jobs .job')
    check(pg.input_value('#jd-view #f-family') == '', 'transferable: cleared filters stay cleared after reload')

    pg.goto(base + '#scaleup', wait_until='networkidle')
    pg.wait_for_selector('#jd-view #cards')
    pg.set_input_files('#jd-cv-file', str(J))
    pg.wait_for_timeout(800)
    pg.click('#jd-view #toggle-filters')
    pg.select_option('#jd-view select[data-f=family]', 'Legal, Risk & Compliance')
    pg.select_option('#jd-view select[data-f=match]', 'strong')
    pg.set_input_files('#jd-cv-file', str(CV))
    pg.wait_for_timeout(800)
    check(pg.input_value('#jd-view select[data-f=family]') == '' and pg.input_value('#jd-view select[data-f=match]') == 'good',
          'scaleup: a new CV resets role type and match level')
    check(pg.locator('#jd-view #cards .card').count() > 0, 'scaleup: roles show for the new CV')
    pg.goto(base + '#transferable', wait_until='networkidle')
    pg.wait_for_selector('#jd-view .fam .band')
    pg.locator('#jd-view .fam button:has-text("Show openings")').first.click()
    pg.select_option('#jd-view #f-strength', 'Strong')
    pg.click('.switch [data-view=eu]')
    pg.wait_for_function("document.querySelector('#jd-view').dataset.view === 'eu'")
    pg.set_input_files('#jd-cv-file', str(J))
    pg.wait_for_timeout(800)
    pg.click('.switch [data-view=transferable]')
    pg.wait_for_selector('#jd-view #jobs .job')
    check(pg.input_value('#jd-view #f-family') == '' and pg.input_value('#jd-view #f-strength') == '',
          'a CV loaded on another dashboard also clears Transferable\'s CV filters')
    check(not errors, f'cv switch: no page errors ({errors[:2]})')


EXTRA.append(cv_switch_checks)


def stale_filter_cleanup_checks(browser, base):
    errors = []
    stale = {'jd.migrated': '1', 'jd.filters.transferable': json.dumps({'f-family': 'journalist', 'f-strength': 'Strong', 'f-city': 'London'})}
    init = "if (!sessionStorage.seeded) { sessionStorage.seeded = 1; " + ''.join(
        f"localStorage.setItem({json.dumps(k)}, {json.dumps(v)});" for k, v in stale.items()) + " }"
    pg = page_for(browser, errors, init=init)
    pg.goto(base + '#transferable', wait_until='networkidle')
    pg.wait_for_selector('#jd-view #jobs .job')
    saved = json.loads(pg.evaluate("localStorage.getItem('jd.filters.transferable')"))
    check(saved.get('f-family') == '' and saved.get('f-strength') == '' and saved.get('f-city') == 'London',
          f'filters saved before the fix are cleaned once, keeping city ({saved})')
    check(not errors, f'stale cleanup: no page errors ({errors[:2]})')


EXTRA.append(stale_filter_cleanup_checks)


def new_today_filter_checks(browser, base):
    errors = []
    tr = json.loads((ROOT / 'docs/data/transferable/jobs.json').read_text())
    newest = max(j['first_seen'] for j in tr)
    n = sum(1 for j in tr if j['first_seen'] == newest)
    pg = page_for(browser, errors)
    pg.goto(base + '#transferable', wait_until='networkidle')
    pg.wait_for_selector('#jd-view #jobs .job')
    pg.click('#jd-view #reset')
    pg.select_option('#jd-view #f-days', 'new')
    pg.wait_for_timeout(300)
    check(pg.inner_text('#jd-view #count').startswith(f'{n:,} of'), f'transferable: New today shows the {n} roles first seen in the latest sweep')
    check(not errors, f'new today filter: no page errors ({errors[:2]})')


EXTRA.append(new_today_filter_checks)


def ukjobs_checks(browser, base):
    errors = []
    tr = json.loads((ROOT / 'docs/data/transferable/jobs.json').read_text())
    pg = page_for(browser, errors)
    pg.goto(base + '#ukjobs', wait_until='networkidle')
    check(view_of(pg) == 'ukjobs', 'UK jobs opens from its own link')
    check(pg.locator('.switch [data-view]').count() == 4, 'toggle has four dashboards')
    pg.wait_for_selector('#jd-view .uk-job')
    check(pg.locator('#jd-view .uk-job').count() == min(len(tr), 40), 'UK jobs lists every tracked opening, 40 per page')
    check(str(len(tr)) in pg.inner_text('#jd-view #uk-count').replace(',', ''), 'UK jobs count covers all openings')
    text = pg.inner_text('#jd-view').lower()
    check('licensed sponsor' not in text and 'sponsor register' not in text, 'UK jobs has no visa wording')
    pg.set_input_files('#jd-cv-file', str(CV))
    pg.wait_for_selector('#jd-view .uk-job .badge.match')
    first = pg.locator('#jd-view .uk-job').first
    check('Strong' in first.locator('.badge.match').inner_text(), 'with a CV the best matches come first')
    pg.select_option('#jd-view #uk-match', 'Strong')
    pg.wait_for_timeout(300)
    bands = pg.locator('#jd-view .uk-job .badge.match').all_inner_texts()
    check(bands and all('Strong' in b for b in bands), 'match filter keeps only strong matches')
    title = pg.locator('#jd-view .uk-job .uk-title').first.inner_text()
    pg.locator('#jd-view .uk-job .save').first.click()
    pg.click('#jd-mylist-btn')
    check(title in pg.inner_text('#jd-mylist') and 'UK jobs' in pg.inner_text('#jd-mylist'), 'saving from UK jobs lands in My list')
    pg.click('#jd-mylist-btn')
    check(no_hscroll(pg), 'UK jobs: no horizontal scroll at 400px')
    check(not errors, f'UK jobs: no page errors ({errors[:2]})')


EXTRA.append(ukjobs_checks)


def split_checks(browser, base):
    errors = []
    sc = json.loads((ROOT / 'docs/data/scaleup/jobs.json').read_text())
    tr = json.loads((ROOT / 'docs/data/transferable/jobs.json').read_text())
    pg = page_for(browser, errors, width=1280)
    pg.goto(base + '#scaleup', wait_until='networkidle')
    pg.wait_for_selector('#jd-view #cards .card')
    n = lambda v: pg.inner_text(f'.switch [data-view={v}] .n').replace(',', '')
    check(n('scaleup') == f'{len(sc)} roles', f'switcher shows the Scale-up job count ({n("scaleup")})')
    check(n('ukjobs') == f'{len(tr)} roles', 'switcher shows the UK jobs count')
    check(f'{len(sc)} roles' in pg.inner_text('#jd-view .headline').replace(',', ''), 'scaleup: headline names the number of roles')
    pane = pg.locator('#jd-view .detail')
    cards = pg.locator('#jd-view #cards .card')
    check(pane.is_visible(), 'scaleup: wide screens show a detail pane')
    check(pane.locator('.title').inner_text() == cards.first.locator('.title').inner_text(), 'scaleup: the first role is open in the pane')
    check(cards.first.get_attribute('aria-current') == 'true', 'scaleup: the open role is marked as current')
    second = cards.nth(1)
    check(second.locator('.pick').evaluate('e => e.tagName') == 'BUTTON', 'scaleup: roles open with a real button')
    second.locator('.pick').click()
    check(pane.locator('.title').inner_text() == second.locator('.title').inner_text(), 'scaleup: picking a role opens it in the pane')
    check(second.get_attribute('aria-current') == 'true' and cards.first.get_attribute('aria-current') != 'true', 'scaleup: current marker moves with the pick')
    pane.locator('.star').click()
    check(pg.inner_text('#jd-mylist-count') == '(1)', 'scaleup: saving from the pane adds to My list')
    pg.set_input_files('#jd-cv-file', str(CV))
    pg.wait_for_selector('#jd-view #cv-families .chip')
    check('fit your CV' in pg.inner_text('#jd-view .headline'), 'scaleup: with a CV the headline says how many fit')
    check(pane.locator('.meter').count() == 1, 'scaleup: the pane shows a match bar with a CV')
    for view, item, title in [('transferable', '#jobs .job', '.job-title'), ('ukjobs', '#uk-jobs .uk-job', '.job-title')]:
        pg.goto(base + '#' + view, wait_until='networkidle')
        pg.wait_for_selector(f'#jd-view {item}')
        rows = pg.locator(f'#jd-view {item}')
        check(pg.locator('#jd-view .detail').is_visible(), f'{view}: wide screens show a detail pane')
        rows.nth(2).locator('.pick').click()
        check(pg.locator(f'#jd-view .detail {title}').inner_text() == rows.nth(2).locator(title).inner_text(), f'{view}: picking a role opens it in the pane')
        check('fit your CV' in pg.inner_text('#jd-view .headline'), f'{view}: headline says how many fit the CV')
    check(no_hscroll(pg), 'split view: no horizontal scroll at 1280px')
    narrow = page_for(browser, errors)
    narrow.goto(base + '#scaleup', wait_until='networkidle')
    narrow.wait_for_selector('#jd-view #cards .card')
    check(not narrow.locator('#jd-view .detail').is_visible() and narrow.locator('#jd-view .pick').count() == 0, 'phones keep full cards with no pane')
    check(not errors, f'split view: no page errors ({errors[:2]})')


EXTRA.append(split_checks)


def extras_checks(browser, base):
    errors = []
    sc = json.loads((ROOT / 'docs/data/scaleup/jobs.json').read_text())
    ids = [j['Job ID'] for j in sc]
    seen = json.dumps({'at': 0, 'ids': ids[3:], 'base': None})
    init = "if (!sessionStorage.getItem('seeded')) { sessionStorage.setItem('seeded', '1'); localStorage.setItem('jd.seen.scaleup', %s); localStorage.setItem('jd.filters.scaleup', JSON.stringify({ match: '' })); }" % json.dumps(seen)
    pg = page_for(browser, errors, width=1280, init=init)
    pg.context.grant_permissions(['clipboard-read', 'clipboard-write'], origin=base.rstrip('/'))
    pg.goto(base + '#scaleup', wait_until='networkidle')
    pg.wait_for_selector('#jd-view #cards .card')
    fresh = pg.locator('#extras label', has_text='New since your last visit')
    check('null' not in pg.inner_text('#extras'), 'filter row has no stray text')
    check(fresh.count() == 1 and '(3)' in fresh.inner_text(), f'new since last visit counts roles not seen before ({fresh.inner_text() if fresh.count() else "missing"})')
    fresh.locator('input').check()
    check(pg.locator('#jd-view #cards .card').count() == 3, 'new since last visit filter shows only those roles')
    check(pg.locator('#jd-view #cards .badge.fresh').count() == 3, 'new roles carry a badge')
    fresh.locator('input').uncheck()
    below = pg.evaluate('''async (rows) => { const m = await import('./lib/salary.js'); return rows.filter((r) => m.visaPay(r, 'scaleup')).length; }''', [j['Salary (GBP)'] or '' for j in sc])
    check(pg.locator('#jd-view #cards .badge.warn').count() >= 1, 'scaleup: low pay is flagged')
    before = pg.locator('#jd-view #cards .card').count()
    pg.locator('#extras label', has_text='below the visa minimum').locator('input').check()
    check(pg.locator('#jd-view #cards .card').count() == before - below, f'visa pay filter removes the {below} roles paying below £39,100')
    pg.locator('#extras label', has_text='below the visa minimum').locator('input').uncheck()
    cards = pg.locator('#jd-view #cards .card')
    first = cards.first.locator('.title').inner_text()
    pg.locator('#jd-view .detail .hide').click()
    check(pg.locator('#jd-view #cards .card').first.locator('.title').inner_text() != first or pg.locator('#jd-view #cards .card').count() == before - 1, 'hiding a role takes it out of the list')
    check('(1)' in pg.inner_text('#extras label:has-text("Show roles you hid")'), 'hidden roles can be shown again')
    check(pg.inner_text('#jd-mylist-count') == '', 'hiding a role does not add it to My list')
    pane_title = pg.locator('#jd-view .detail .title').inner_text()
    pg.locator('#jd-view .detail .share').click()
    link = pg.evaluate('navigator.clipboard.readText()')
    check('#scaleup/' in link, f'share copies a link to the role ({link[-40:]})')
    check(pg.locator('#jd-view .detail .share').inner_text() == 'Link copied', 'share says the link was copied')
    pg.locator('#jd-view #cards .pick').first.focus()
    pg.keyboard.press('ArrowDown')
    check(pg.locator('#jd-view #cards .card').nth(1).get_attribute('aria-current') == 'true', 'down arrow opens the next role')
    other = page_for(browser, errors, width=400)
    other.goto(link, wait_until='networkidle')
    other.wait_for_selector('#jd-view #shared:not([hidden])')
    check(other.locator('#shared .title').inner_text() == pane_title, 'a shared link opens that role for someone else')
    other.locator('#shared .shared-head button').click()
    check(other.locator('#shared').is_hidden() and '/' not in other.evaluate('location.hash'), 'the shared role can be closed')
    other.goto(base + '#transferable/' + 'no-such-role', wait_until='networkidle')
    other.wait_for_selector('#jd-view #shared:not([hidden])')
    check('no longer listed' in other.inner_text('#shared'), 'an old shared link says the role is gone')

    # Transferable: Skilled Worker pay applies only to licensed sponsors
    pg.goto(base + '#transferable', wait_until='networkidle')
    pg.wait_for_selector('#jd-view #jobs .job')
    pg.select_option('#f-sponsor', 'yes')
    total = pg.inner_text('#count')
    pg.locator('#extras label', has_text='below the visa minimum').locator('input').check()
    check(pg.inner_text('#count') != total, 'transferable: visa pay filter drops low-paid sponsored roles')
    pg.locator('#extras label', has_text='below the visa minimum').locator('input').uncheck()
    pg.select_option('#f-sponsor', '')

    # My list stages, notes and follow-up
    pg.goto(base + '#scaleup', wait_until='networkidle')
    pg.wait_for_selector('#jd-view #cards .card')
    pg.locator('#jd-view .detail .star').click()
    pg.click('#jd-mylist-btn')
    pg.locator('#jd-mylist-rows .stage select').select_option('interview')
    check('Interview' in pg.inner_text('#jd-mylist-rows .tr-meta'), 'My list: stage can move to interview')
    check('Interview (1)' in pg.inner_text('#jd-stage-tabs'), 'My list: stage tabs count roles')
    pg.locator('#jd-mylist-rows .note summary').click()
    pg.fill('#jd-mylist-rows .note textarea', 'Call with hiring manager Tuesday')
    pg.locator('#jd-mylist-rows .note textarea').blur()
    pg.reload(wait_until='networkidle')
    pg.click('#jd-mylist-btn')
    check(pg.input_value('#jd-mylist-rows .note textarea') == 'Call with hiring manager Tuesday', 'My list: notes are kept')
    pg.evaluate("""() => { const t = JSON.parse(localStorage.getItem('jd.tracker')); const id = Object.keys(t).find((k) => t[k].saved);
      t[id] = { ...t[id], stage: 'applied', applied: '2026-01-01', stageAt: '2026-01-01' }; localStorage.setItem('jd.tracker', JSON.stringify(t)); }""")
    pg.reload(wait_until='networkidle')
    check(pg.inner_text('#jd-mylist-due') == '1 to follow up', 'header shows roles due a follow-up')
    pg.click('#jd-mylist-btn')
    check(pg.locator('#jd-mylist-rows .follow-up').count() == 1, 'My list: an old application asks for a follow-up')
    pg.locator('#jd-mylist-rows .follow-up button').click()
    check(pg.locator('#jd-mylist-rows .follow-up').count() == 0 and pg.locator('#jd-mylist-due').is_hidden(), 'following up clears the reminder')
    check(not errors, f'extras: no page errors ({errors[:2]})')


EXTRA.append(extras_checks)


def places_checks(browser, base):
    errors = []
    tr = json.loads((ROOT / 'docs/data/transferable/jobs.json').read_text())
    merged = next(j for j in tr if j.get('places') and len(j['places']) > 2)
    city, url = merged['places'][1]
    pg = page_for(browser, errors, width=1280)
    pg.goto(base + '#ukjobs', wait_until='networkidle')
    pg.wait_for_selector('#jd-view #uk-jobs .uk-job')
    check(len(tr) == len({j['id'] for j in tr}), 'no duplicate role ids after merging copies')
    pg.click('#jd-view .more-filters summary')
    pg.select_option('#uk-city', city)
    pg.fill('#uk-q', merged['title'])
    pg.wait_for_timeout(400)
    row = pg.locator('#jd-view #uk-jobs .uk-job', has_text=merged['employer']).first
    check(f'{city} and ' in row.locator('.job-meta').inner_text(), f'a merged role shows the chosen town ({row.locator(".job-meta").inner_text()[:80]})')
    row.locator('.pick').click()
    pane = pg.locator('#jd-view .detail')
    check(pane.locator('a.btn.primary').get_attribute('href') == url, 'apply opens the advert for the chosen town')
    check(pane.locator('.places li').count() == len(merged['places']), 'the full role lists every place')
    check(not errors, f'places: no page errors ({errors[:2]})')


EXTRA.append(places_checks)


def offline_checks(browser, base):
    errors = []
    ctx = browser.new_context(viewport={'width': 400, 'height': 900}, service_workers='allow')
    pg = ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.goto(base + '#scaleup', wait_until='networkidle')
    pg.evaluate('navigator.serviceWorker.ready.then(() => true)')
    pg.reload(wait_until='networkidle')
    pg.wait_for_selector('#jd-view #cards .card')
    ctx.set_offline(True)
    pg.reload()
    pg.wait_for_selector('#jd-view #cards .card', timeout=10000)
    check(pg.locator('#jd-view #cards .card').count() > 0, 'offline: shell and last data still render')
    check(pg.evaluate("fetch('manifest.webmanifest').then(r => r.json()).then(m => m.name)") == 'Jobs Dashboard', 'offline: manifest served')
    ctx.set_offline(False)
    check(not errors, f'offline: no page errors ({errors[:2]})')
    ctx.close()


EXTRA.append(offline_checks)


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else None
    srv = None
    if not base:
        srv, base = serve(ROOT / 'docs')
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
        shell_checks(browser, base)
        carry_over_checks(browser, base)
        if srv:
            missing_data_checks(browser)
        for fn in EXTRA:
            fn(browser, base)
        browser.close()
    if srv:
        srv.shutdown()
    print(f'\n{len(failures)} failed' if failures else '\nall passed')
    sys.exit(1 if failures else 0)


if __name__ == '__main__':
    main()
