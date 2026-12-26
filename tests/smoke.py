"""Browser smoke test: python -I tests/smoke.py [base_url]. Serves docs/ locally unless a URL is given."""
import functools, http.server, json, os, re, shutil, sys, tempfile, threading, time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
CV = ROOT / 'samples' / 'cv_game_developer.txt'
CHROME = '/usr/bin/google-chrome'
failures = []


def open_filters(pg):
    """Open the view's filter panel, as a user would before picking a filter."""
    pg.evaluate("document.querySelectorAll('#jd-view [aria-controls][aria-expanded=false]').forEach((b) => { if (/^Filters/.test(b.textContent)) b.click(); })")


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
    pg.on('pageerror', lambda e: errors.append(str(e) + (os.environ.get('SMOKE_STACK') and str(e.stack) or '')))
    return pg


def wait_until(pg, expr, timeout=30000):
    """Poll from outside the page: wait_for_function evaluates strings in-page, which the site's CSP blocks."""
    import time
    end = time.time() + timeout / 1000
    while time.time() < end:
        if pg.evaluate(expr):
            return
        pg.wait_for_timeout(100)
    raise TimeoutError(f'timed out waiting for: {expr[:80]}')


def wait_meaning(pg):
    """Matching by meaning re-ranks once the CV fingerprint is built; wait so checks see the final list."""
    wait_until(pg, "(JSON.parse(localStorage.getItem('jd.cv')) || {}).fp?.length > 0 || /couldn/.test(document.querySelector('#jd-cv-status').textContent)", timeout=90000)
    pg.wait_for_timeout(300)


def settled(pg, items, timeout=15000):
    """Wait until a list stops re-sorting (a view re-ranks once its meaning vectors load)."""
    order = lambda: pg.eval_on_selector_all(items, 'es => es.slice(0, 8).map(e => e.dataset.jid || e.textContent.slice(0, 60))')
    last, waited = order(), 0
    while waited < timeout:
        pg.wait_for_timeout(500)
        waited += 500
        now = order()
        if now == last:
            return
        last = now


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
        wait_until(pg, f"document.querySelector('#jd-view').dataset.view === '{v}'")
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
    wait_until(pg, "document.querySelector('#jd-view').dataset.view === 'scaleup'")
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
        wait_meaning(pg)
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
    fam_count = int(btn.locator('xpath=..').locator('.openings strong').inner_text().replace(',', ''))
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
        open_filters(pg)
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
    open_filters(pg)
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
    open_filters(pg)
    pg.select_option('#jd-view #f-strength', 'Strong')
    pg.select_option('#jd-view #f-city', index=1)
    city = pg.input_value('#jd-view #f-city')
    pg.set_input_files('#jd-cv-file', str(CV))
    pg.wait_for_timeout(800)
    check(pg.input_value('#jd-view #f-family') == '' and pg.input_value('#jd-view #f-strength') == '',
          'transferable: a new CV clears the previous CV\'s family and strength filters')
    check(pg.input_value('#jd-view #f-city') == city, 'transferable: a new CV keeps preferences like city')
    open_filters(pg)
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
    open_filters(pg)
    pg.select_option('#jd-view #f-strength', 'Strong')
    pg.click('.switch [data-view=eu]')
    wait_until(pg, "document.querySelector('#jd-view').dataset.view === 'eu'")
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
    open_filters(pg)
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
    wait_meaning(pg)
    first = pg.locator('#jd-view .uk-job').first
    check('Strong' in first.locator('.badge.match').inner_text(), 'with a CV the best matches come first')
    open_filters(pg)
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
        settled(pg, f'#jd-view {item}')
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
    open_filters(pg)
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
    open_filters(pg)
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


def make_pdf(text):
    objs = ['<< /Type /Catalog /Pages 2 0 R >>', '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
            '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>',
            None, '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>']
    stream = 'BT /F1 12 Tf 72 720 Td (%s) Tj ET' % text
    objs[3] = '<< /Length %d >>\nstream\n%s\nendstream' % (len(stream), stream)
    out, offs = '%PDF-1.4\n', []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += f'{i} 0 obj\n{o}\nendobj\n'
    x = len(out)
    out += f'xref\n0 {len(objs) + 1}\n0000000000 65535 f \n' + ''.join(f'{o:010d} 00000 n \n' for o in offs)
    out += f'trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n'
    return out.encode('latin-1')


def make_docx(text, path):
    import zipfile
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('[Content_Types].xml', '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr('_rels/.rels', '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr('word/document.xml', '<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>%s</w:t></w:r></w:p></w:body></w:document>' % text)


def security_checks(browser, base):
    errors = []
    watch = "window.__csp = []; document.addEventListener('securitypolicyviolation', (e) => window.__csp.push(e.violatedDirective + ' ' + e.blockedURI));"
    pg = page_for(browser, errors, width=1280, init=watch)
    pg.on('console', lambda m: errors.append(m.text) if 'Content Security Policy' in m.text else None)
    for v in ['scaleup', 'transferable', 'eu', 'ukjobs']:
        pg.goto(base + '#' + v, wait_until='networkidle')
        pg.wait_for_timeout(600)
    pdf = Path('/tmp/smoke-cv.pdf')
    pdf.write_bytes(make_pdf('Software engineer with five years of Python, C++, Unity and Git experience building games and tools'))
    pg.set_input_files('#jd-cv-file', str(pdf))
    wait_until(pg, "document.querySelector('#jd-cv-name').textContent === 'smoke-cv.pdf' || /empty|couldn|could not/i.test(document.querySelector('#jd-cv-status').textContent)", timeout=30000)
    check(pg.inner_text('#jd-cv-name') == 'smoke-cv.pdf' and not pg.inner_text('#jd-cv-summary').startswith('0 skills'), f'a PDF CV is read with the updated pdf.js ({pg.inner_text("#jd-cv-status")[:80]})')
    docx = Path('/tmp/smoke-cv.docx')
    make_docx('Journalist and editor with six years of news writing, copy editing, social media, interviewing and Adobe InDesign', docx)
    pg.set_input_files('#jd-cv-file', str(docx))
    wait_until(pg, "document.querySelector('#jd-cv-name').textContent === 'smoke-cv.docx' || /empty|couldn|could not/i.test(document.querySelector('#jd-cv-status').textContent)", timeout=30000)
    check(pg.inner_text('#jd-cv-name') == 'smoke-cv.docx' and not pg.inner_text('#jd-cv-summary').startswith('0 skills'), f'a Word CV is read under the security policy ({pg.inner_text("#jd-cv-status")[:80]})')
    viol = pg.evaluate('window.__csp')
    check(viol == [], f'no Content-Security-Policy violations on any dashboard or upload ({viol[:3]})')
    framed = page_for(browser, errors, width=800)
    framed.set_content(f'<iframe id="f" src="{base}" width="600" height="400"></iframe>')
    framed.wait_for_timeout(2500)
    inner = framed.frames[1] if len(framed.frames) > 1 else None
    busted = framed.url.startswith(base)
    check(busted or (inner is not None and inner.url.startswith(base) and inner.evaluate('document.documentElement.hidden')), 'the site refuses to run inside another site\'s frame')
    check(not [e for e in errors if 'Content Security Policy' in e], f'no CSP errors in the console ({[e for e in errors if "Content Security Policy" in e][:2]})')


EXTRA.append(security_checks)


def onboarding_checks(browser, base):
    errors = []
    pg = page_for(browser, errors, width=1280)
    pg.goto(base + '#scaleup', wait_until='networkidle')
    pg.wait_for_selector('#jd-view #cards .card')
    check(pg.locator('#jd-tour').count() == 0, 'the tour does not start by itself for automated browsers')
    samples = pg.locator('#jd-cv-empty [data-sample]')
    check(samples.count() == 3, f'three sample CVs are offered ({samples.count()})')
    pg.locator('#jd-cv-empty [data-sample="cv_journalist"]').click()
    wait_until(pg, "document.querySelector('#jd-cv-name').textContent.length > 0")
    wait_meaning(pg)
    check('Sample' in pg.inner_text('#jd-cv-name'), f'a sample CV is labelled as a sample ({pg.inner_text("#jd-cv-name")})')
    check('fit your CV' in pg.inner_text('#jd-view .headline'), 'the sample CV ranks roles straight away')
    empty = pg.locator('#jd-view #cards .empty')
    check(empty.count() == 1 and 'Transferable' in empty.inner_text(), 'no good matches explains why and points to Transferable')
    empty.get_by_role('button', name='Show all roles').click()
    check(pg.locator('#jd-view #cards .card').count() > 0, 'Show all roles clears the match filter')
    pg.locator('[data-sample]').first.count()
    pg.click('#jd-cv-clear')
    pg.locator('#jd-cv-empty [data-sample="cv_game_developer"]').click()
    wait_until(pg, "document.querySelector('#jd-view .detail a.report') !== null")
    pg.click('#jd-tour-btn')
    tip = pg.locator('#jd-tour [role=dialog]')
    check(tip.is_visible() and '1 of' in tip.inner_text(), 'How it works starts the tour at step 1')
    check(pg.evaluate("document.activeElement.closest('#jd-tour') !== null"), 'focus moves into the tour')
    first = tip.locator('h2').inner_text()
    wait_until(pg, "document.querySelector('#jd-tour .tour-spot').getBoundingClientRect().width > 0")
    target = pg.evaluate("(() => { const s = document.querySelector('#jd-tour .tour-spot').getBoundingClientRect(); const t = document.querySelector('.switch').getBoundingClientRect(); return Math.abs(s.top - t.top) < 20 && Math.abs(s.left - t.left) < 20; })()")
    check(target, 'step 1 highlights the dashboard switcher')
    tip.get_by_role('button', name='Next').click()
    check(tip.locator('h2').inner_text() != first, 'Next moves to the next step')
    tip.get_by_role('button', name='Back').click()
    check(tip.locator('h2').inner_text() == first, 'Back returns to the previous step')
    steps = int(tip.inner_text().split(' of ')[1].split()[0])
    for _ in range(steps - 1):
        tip.get_by_role('button', name='Next').click()
    check(tip.get_by_role('button', name='Done').count() == 1, f'the last of {steps} steps ends with Done')
    tip.get_by_role('button', name='Done').click()
    check(pg.locator('#jd-tour').count() == 0, 'Done closes the tour')
    pg.click('#jd-tour-btn')
    pg.keyboard.press('Escape')
    check(pg.locator('#jd-tour').count() == 0, 'Escape skips the tour')
    pg.click('#jd-tour-btn')
    pg.locator('#jd-tour').get_by_role('button', name='Skip tour').click()
    check(pg.locator('#jd-tour').count() == 0 and pg.evaluate("localStorage.getItem('jd.tour.done')") is not None, 'Skip closes the tour and remembers it')
    rss = pg.locator('#jd-view a.feed')
    check(rss.count() == 1 and rss.get_attribute('href').endswith('feeds/scaleup.xml'), 'each dashboard links its RSS feed')
    check(pg.locator('head link[type="application/rss+xml"]').count() == 3, 'feeds are listed in the page head')
    report = pg.locator('#jd-view .detail a.report')
    href = report.get_attribute('href') if report.count() else ''
    check('issues/new' in href and 'template=listing.yml' in href, 'each role has a report-a-problem link')
    check('issues/new' in (pg.locator('footer a.feedback').get_attribute('href') or ''), 'the footer links to feedback')
    phone = page_for(browser, errors)
    phone.goto(base + '#transferable', wait_until='networkidle')
    phone.wait_for_selector('#jd-view #jobs .job')
    phone.click('#jd-tour-btn')
    box = phone.locator('#jd-tour [role=dialog]').bounding_box()
    check(box and box['x'] >= 0 and box['x'] + box['width'] <= 400, 'on phones the tour tip stays on screen')
    check(not errors, f'onboarding: no page errors ({errors[:2]})')


EXTRA.append(onboarding_checks)


def notfor_checks(browser, base):
    errors = []
    pg = page_for(browser, errors, width=1280, init="localStorage.setItem('jd.tour.done', '1'); window.__csp = []; document.addEventListener('securitypolicyviolation', (e) => window.__csp.push(e.violatedDirective));")
    pg.goto(base + '#transferable', wait_until='networkidle')
    pg.wait_for_selector('#jd-view #jobs .job')
    pg.set_input_files('#jd-cv-file', str(CV))
    wait_meaning(pg)
    check(pg.evaluate('window.__csp') == [], f"transferable with a CV: no security-policy violations ({pg.evaluate('window.__csp')[:2]})")
    order = lambda: pg.evaluate("[...document.querySelectorAll('#jd-view #jobs > [data-jid]')].map(li => [li.dataset.jid, li.querySelector('.job-meta').textContent.split(',')[0].trim()])")
    before = order()
    employers = [e for _, e in before]
    emp = next(e for e in employers if employers.count(e) >= 2)
    first = next(i for i, (_, e) in enumerate(before) if e == emp)
    second_id = next(j for j, e in before[first + 1:] if e == emp)
    before_title = pg.locator('#jd-view #jobs > [data-jid]').nth(first).locator('.job-title').inner_text()
    pg.locator('#jd-view #jobs > [data-jid]').nth(first).locator('.pick').click()
    menu = pg.locator('#jd-view .detail details.notfor')
    menu.locator('summary').click()
    check(menu.get_by_role('button', name='Not this employer').is_visible(), 'Not for me offers reasons')
    menu.get_by_role('button', name='Not this employer').click()
    pg.wait_for_timeout(600)
    after = order()
    check(before[first][0] not in [j for j, _ in after], 'the dismissed role leaves the list')
    old = [j for j, _ in before].index(second_id)
    new = [j for j, _ in after].index(second_id) if second_id in [j for j, _ in after] else len(after)
    check(new > old, f'other roles from {emp} move down ({old} -> {new})')
    gone_title = pg.evaluate("t => t", before_title)
    pg.locator('#extras label', has_text='Show roles you hid').locator('input').check()
    pg.fill('#jd-view #f-q', gone_title)
    pg.wait_for_timeout(500)
    check('Not for me: not this employer' in pg.inner_text('#jd-view #jobs'), 'dismissed roles are labelled with the reason')
    pg.locator('#jd-view #jobs > [data-jid]', has=pg.locator('.hidden-badge')).first.locator('.pick').click()
    pg.locator('#jd-view .detail .hide').click()
    pg.fill('#jd-view #f-q', '')
    pg.wait_for_timeout(400)
    for _ in range(5):
        toggle = pg.locator('#extras label', has_text='Show roles you hid')
        if not toggle.count() or not toggle.locator('input').is_checked():
            break
        try:
            toggle.locator('input').uncheck(timeout=2000)
        except Exception:
            pg.wait_for_timeout(300)
    pg.wait_for_timeout(600)
    restored = [j for j, _ in order()]
    check(restored.index(second_id) <= old + 1, 'Unhide removes the feedback and restores the ranking')
    check(not errors, f'not for me: no page errors ({errors[:2]})')


EXTRA.append(notfor_checks)


def offline_checks(browser, base):
    errors = []
    ctx = browser.new_context(viewport={'width': 400, 'height': 900}, service_workers='allow')
    pg = ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(str(e) + (os.environ.get('SMOKE_STACK') and str(e.stack) or '')))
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


def meaning_checks(browser, base):
    errors, models = [], []
    watch = "window.__csp = []; document.addEventListener('securitypolicyviolation', (e) => window.__csp.push(e.violatedDirective + ' ' + e.blockedURI));"
    pg = page_for(browser, errors, width=1280, init=watch)
    pg.on('console', lambda m: errors.append(m.text) if 'Content Security Policy' in m.text else None)
    pg.on('request', lambda r: models.append(r.url) if '/models/' in r.url else None)
    pg.goto(base + '#eu', wait_until='networkidle')
    check(pg.is_checked('#jd-smart'), 'matching by meaning is on by default')
    check(not models, 'the model is not downloaded until a CV is added')
    pg.set_input_files('#jd-cv-file', str(CV))
    wait_meaning(pg)
    cv = pg.evaluate("JSON.parse(localStorage.getItem('jd.cv'))")
    check(bool(cv.get('fp')), f'the CV gets a meaning fingerprint ({pg.inner_text("#jd-cv-status")[:80]})')
    sentence = max(CV.read_text().splitlines(), key=len)[:60]
    stored = pg.evaluate("JSON.stringify(Object.assign({}, localStorage))")
    check(sentence not in stored, 'the CV text itself is not stored, only the fingerprint and skills')
    check('what the work involves' in pg.inner_text('#jd-cv-summary'), 'the CV summary says roles are ranked by meaning')
    pg.wait_for_selector('#jd-view #cards .card')
    first = pg.locator('#jd-view #cards .card').first
    title = first.locator('.title').inner_text()
    check(any(w in title.lower() for w in ('game', 'design', 'artist', 'unity', 'gameplay', 'level', 'technical')), f'the games CV puts games work first on Europe ({title})')
    first.locator('.title button, .title a').first.click()
    pg.wait_for_selector('#jd-view #detail .match-box')
    check('what the work involves' in pg.inner_text('#jd-view #detail .match-box'), 'the detail pane explains the meaning-based score')
    viol = pg.evaluate('window.__csp')
    check(viol == [] and not errors, f'the model runs under the security policy ({viol[:2]} {errors[:2]})')
    pg.click('#jd-smart')
    check(not (pg.evaluate("JSON.parse(localStorage.getItem('jd.cv'))") or {}).get('fp'), 'turning matching by meaning off deletes the fingerprint')
    off = []
    pg2 = page_for(browser, off, width=1280, init="localStorage.setItem('jd.smart', 'false')")
    req = []
    pg2.on('request', lambda r: req.append(r.url) if '/models/' in r.url or '/vendor/ort/' in r.url else None)
    pg2.goto(base + '#scaleup', wait_until='networkidle')
    pg2.set_input_files('#jd-cv-file', str(CV))
    pg2.wait_for_selector('#jd-view #cv-families .chip')
    pg2.wait_for_timeout(800)
    check(not req and not pg2.is_checked('#jd-smart'), f'with it off, nothing is downloaded ({req[:1]})')
    pg3 = page_for(browser, [], width=1280)
    pg3.goto(base + '#ukjobs', wait_until='networkidle')
    pg3.set_input_files('#jd-cv-file', str(CV))
    pg3.wait_for_selector('#jd-view .uk-job .badge.match')
    open_filters(pg3)
    pg3.select_option('#jd-view #uk-match', 'Strong')
    wait_meaning(pg3)
    check(pg3.input_value('#jd-view #uk-match') == 'Strong', 'a filter picked while the fingerprint builds is kept when it arrives')


EXTRA.append(meaning_checks)


def polish_checks(browser, base):
    errors = []
    pg = page_for(browser, errors, width=375, init="localStorage.setItem('jd.tour.done', '1')")
    for v in ('scaleup', 'transferable', 'eu', 'ukjobs'):
        pg.goto(base + '#' + v, wait_until='networkidle')
        pg.wait_for_selector('#jd-view [data-jid]')
        gap = pg.evaluate("(() => { const r = document.createRange(); r.selectNodeContents(document.querySelector('.brand')); return document.querySelector('.top-actions').getBoundingClientRect().left - Math.max(...[...r.getClientRects()].map(x => x.right)); })()")
        check(gap >= 0, f'{v} on a phone: the title does not run under the header buttons ({gap:.0f}px)')
        check(no_hscroll(pg), f'{v} on a phone: no sideways scrolling')
        check(pg.locator('#jd-view .stat').count() == 0, f'{v}: counts read as a sentence, not a row of stat tiles')
    pg.goto(base + '#scaleup', wait_until='networkidle')
    check(not pg.locator('#jd-view .view-meta').inner_text().startswith('Updated'), 'the update time is shown once, in the header')
    pg.set_input_files('#jd-cv-file', str(CV))
    wait_meaning(pg)
    first = pg.evaluate("document.querySelector('#jd-view [data-jid]').getBoundingClientRect().top + scrollY")
    check(first < 900, f'on a phone with a CV, the first role starts within about a screen ({first:.0f}px)')
    check(not pg.locator('.smart-opt .hint').is_visible(), 'the download note hides once the model is saved')
    pg.fill('#jd-view #q', 'zzqqxx')
    pg.wait_for_timeout(400)
    empty = pg.locator('#jd-view #cards .empty')
    check('zzqqxx' in empty.inner_text() and 'your CV' not in empty.inner_text(), 'an empty search names the search, not the CV')
    empty.get_by_role('button', name='Clear search').click()
    pg.wait_for_timeout(300)
    check(pg.input_value('#jd-view #q') == '' and pg.locator('#jd-view #cards [data-jid]').count() > 0, 'Clear search brings the roles back')
    pg.goto(base + '#transferable', wait_until='networkidle')
    pg.wait_for_selector('#jd-view #jobs .job')
    order = pg.evaluate("[...document.querySelectorAll('#jd-view .v-tr > *')].map(e => e.id || e.className)")
    check(order.index('sponsors-section') > order.index('jobs-section'), f'Transferable with a CV: role matches come before the register search ({order})')
    check(not errors, f'polish: no page errors {errors[:2]}')


EXTRA.append(polish_checks)


def tailor_checks(browser, base):
    errors = []
    pg = page_for(browser, errors, width=1280, init="localStorage.setItem('jd.tour.done', '1')")
    pg.context.grant_permissions(['clipboard-read', 'clipboard-write'])
    pg.goto(base + '#scaleup', wait_until='networkidle')
    pg.wait_for_selector('#jd-view [data-jid]')
    check(pg.locator('#jd-view .detail .tailor').count() == 0, 'no tailoring notes before a CV is added')
    pg.set_input_files('#jd-cv-file', str(CV))
    wait_meaning(pg)
    for v in ('scaleup', 'eu', 'transferable', 'ukjobs'):
        pg.goto(base + '#' + v, wait_until='networkidle')
        pg.wait_for_selector('#jd-view [data-jid] .pick')
        pg.locator('#jd-view [data-jid] .pick').first.click()
        box = pg.locator('#jd-view .detail .tailor')
        box.first.wait_for(timeout=5000)
        check(box.count() == 1 and 'Tailor your CV for this role' in box.inner_text(), f'{v}: the open role has tailoring notes')
    box.get_by_role('button', name='Copy notes').click()
    pg.wait_for_timeout(300)
    clip = pg.evaluate('navigator.clipboard.readText()')
    check(clip.startswith('Tailoring notes: '), f'Copy notes puts plain text on the clipboard ({clip[:40]!r})')
    phone = page_for(browser, errors, width=375, init="localStorage.setItem('jd.tour.done', '1')")
    phone.goto(base + '#scaleup', wait_until='networkidle')
    phone.set_input_files('#jd-cv-file', str(CV))
    wait_meaning(phone)
    for v in ('scaleup', 'transferable', 'ukjobs'):
        phone.goto(base + '#' + v, wait_until='networkidle')
        phone.wait_for_selector('#jd-view [data-jid]')
        notes = phone.locator('#jd-view [data-jid] details.tailor').first
        folded = notes.get_attribute('open') is None
        notes.locator('summary').click()
        check(folded and 'Copy notes' in notes.inner_text(), f'{v} on a phone: each role has folded tailoring notes that open')
    check(not errors, f'tailoring: no page errors {errors[:2]}')


EXTRA.append(tailor_checks)


def page_checks(browser, base):
    errors = []
    watch = "window.__csp = []; document.addEventListener('securitypolicyviolation', (e) => window.__csp.push(e.violatedDirective + ' ' + e.blockedURI));"
    for width in (375, 1280):
        pg = page_for(browser, errors, width=width, init=watch + " localStorage.setItem('jd.tour.done', '1')")
        pg.goto(base, wait_until='networkidle')
        pg.wait_for_selector('#jd-view [data-jid]')
        check(pg.evaluate('window.__csp') == [], f'{width}px: the structured data causes no security-policy violation ({pg.evaluate("window.__csp")[:2]})')
        pg.locator('footer a[href="privacy.html"]').click()
        pg.wait_for_load_state('networkidle')
        check(pg.url.endswith('/privacy.html') and pg.locator('h2').inner_text() == 'Privacy', f'{width}px: the footer opens the privacy page')
        styled = pg.evaluate("getComputedStyle(document.querySelector('main')).maxWidth")
        check(styled not in ('none', ''), f'{width}px: the privacy page uses the site styles ({styled})')
        check(no_hscroll(pg) and pg.evaluate('window.__csp') == [], f'{width}px: the privacy page fits the screen with no security-policy violations')
        pg.get_by_role('link', name='Back to the dashboard').click()
        pg.wait_for_selector('#jd-view [data-jid]')
        check(True, f'{width}px: the privacy page links back to the dashboard')
        pg.goto(base + '404.html', wait_until='networkidle')
        check(pg.locator('h2').inner_text() == "This page doesn't exist" and no_hscroll(pg), f'{width}px: the 404 page renders and fits the screen')
        check(pg.evaluate('window.__csp') == [], f'{width}px: the 404 page has no security-policy violations')
        pg.get_by_role('link', name='Europe and Gibraltar').click()
        pg.wait_for_selector('#jd-view [data-jid]')
        check(pg.url.endswith('#eu'), f'{width}px: the 404 page links into each dashboard')
    check(not errors, f'pages: no page errors {errors[:2]}')


EXTRA.append(page_checks)


def throttle(pg, mbps, latency, cdp=None):
    if cdp is None:
        cdp = pg.context.new_cdp_session(pg)
        cdp.send('Network.enable')
    cdp.send('Network.emulateNetworkConditions', {'offline': False, 'latency': latency, 'downloadThroughput': mbps * 125000, 'uploadThroughput': mbps * 62500})
    return cdp


def slow_network_checks(browser, base):
    errors = []
    pg = page_for(browser, errors, width=375, init="localStorage.setItem('jd.tour.done', '1')")
    cdp = throttle(pg, 1.6, 150)
    start = time.time()
    pg.goto(base, wait_until='commit')
    pg.wait_for_selector('#jd-view', state='attached')
    check(pg.inner_text('#jd-view').startswith('Loading jobs'), 'on Fast 3G the jobs area says it is loading instead of sitting blank')
    pg.wait_for_selector('#jd-view [data-jid]', timeout=60000)
    took = time.time() - start
    check(took < 20, f'on Fast 3G the first roles appear within 20s ({took:.1f}s, uncompressed)')
    throttle(pg, 25, 20, cdp)
    pg.set_input_files('#jd-cv-file', str(CV))
    seen = set()
    for _ in range(900):
        seen.add(pg.inner_text('#jd-cv-status'))
        if pg.evaluate("localStorage.getItem('jd.model.ready')"):
            break
        pg.wait_for_timeout(100)
    steps = sorted(int(m.group(1)) for m in (re.search(r'model: (\d+)%', t) for t in seen) if m)
    check(len(steps) >= 3 and all(n % 10 == 0 for n in steps), f'the model download shows progress in steps of 10% ({steps})')
    check(pg.locator('#jd-view [data-jid]').count() > 0, 'roles stay listed while the model downloads')
    check(bool(pg.evaluate("JSON.parse(localStorage.getItem('jd.cv') || '{}').fp")), 'the CV fingerprint is saved once the model is ready')
    check(not errors, f'slow network: no page errors {errors[:2]}')


EXTRA.append(slow_network_checks)


def closing_checks(browser, base):
    errors = []
    soon = [j for j in json.loads((ROOT / 'docs' / 'data' / 'transferable' / 'jobs.json').read_text()) if j.get('expires')]
    for width in (375, 1280):
        pg = page_for(browser, errors, width=width, init="localStorage.setItem('jd.tour.done', '1')")
        pg.goto(base + '#transferable', wait_until='networkidle')
        pg.wait_for_selector('#jd-view #jobs .job')
        pg.fill('#jd-view #q', 'NHS') if pg.locator('#jd-view #q').count() else None
        pg.wait_for_timeout(500)
        labels = pg.locator('#jd-view .badge.closes')
        texts = labels.all_inner_texts()
        if not soon:
            check(not texts, f'{width}px: no closing labels when no role has a closing date')
            continue
        check(all(re.fullmatch(r'Closes (today|tomorrow|in \d days|\d{1,2} [A-Z][a-z]{2})|Closing date passed', t) for t in texts), f'{width}px: closing labels read as words ({texts[:3]})')
        if texts:
            check(labels.first.is_visible(), f'{width}px: closing labels show in the list')
        urgent = pg.locator('#jd-view .badge.closes.warn').all_inner_texts()
        check(all(re.fullmatch(r'Closes (today|tomorrow|in [23] days)|Closing date passed', t) for t in urgent), f'{width}px: only roles closing within 3 days are highlighted ({urgent[:3]})')
    check(not errors, f'closing dates: no page errors {errors[:2]}')


EXTRA.append(closing_checks)


def notfor_menu_checks(browser, base):
    errors = []
    for width in (320, 375, 1280):
        pg = page_for(browser, errors, width=width, init="localStorage.setItem('jd.tour.done', '1')")
        pg.goto(base + '#transferable', wait_until='networkidle')
        pg.wait_for_selector('#jd-view #jobs .job')
        settled(pg, '#jd-view #jobs .job')
        for i in range(3):
            job = pg.locator('#jd-view #jobs .job').nth(i)
            job.scroll_into_view_if_needed()
            if width >= 1000:
                job.click()
                pg.wait_for_timeout(300)
            btn = pg.locator('#jd-view .notfor > summary:visible').first if width >= 1000 else job.locator('.notfor > summary')
            btn.scroll_into_view_if_needed()
            btn.click()
            pg.wait_for_timeout(150)
            r = pg.evaluate("(() => { const m = document.querySelector('.notfor[open] .notfor-menu').getBoundingClientRect(); return [m.left, m.right, innerWidth]; })()")
            check(r[0] >= 0 and r[1] <= r[2], f'{width}px: the Not for me menu stays on screen (role {i + 1}: {round(r[0])}-{round(r[1])} of {r[2]})')
            btn.click()
    check(not errors, f'Not for me menu: no page errors {errors[:2]}')


EXTRA.append(notfor_menu_checks)


def dashboard_polish_checks(browser, base):
    errors = []
    # A failed download says so and offers Try again, instead of blaming the daily update.
    pg = page_for(browser, errors, width=1280)
    blocked = {'on': True}
    pg.route('**/data/**', lambda r: r.abort() if blocked['on'] else r.continue_())
    pg.goto(base + '#scaleup')
    pg.wait_for_selector('#jd-view .notice')
    text = pg.inner_text('#jd-view')
    check('Couldn’t load the jobs' in text and 'daily update' not in text, f'a failed download says it couldn’t load ({text[:60]!r})')
    check('Couldn’t load' in pg.inner_text('.switch'), 'the tabs say the jobs couldn’t load, not "No data yet"')
    blocked['on'] = False
    pg.click('#jd-view .notice button:has-text("Try again")')
    pg.wait_for_selector('#jd-view #cards .card')
    check(pg.locator('#jd-view #cards .card').count() > 0, 'Try again loads the jobs once the connection is back')

    # Europe names each country once.
    pg.goto(base + '#eu', wait_until='networkidle')
    pg.wait_for_selector('#jd-view #cards .card')
    orgs = pg.locator('#jd-view #cards .card .org').all_inner_texts()
    dup = [o for o in orgs if re.search(r'\b(Netherlands|Germany|Finland|Ireland|Denmark|Gibraltar)\b.*\b\1\b', o)]
    check(not dup, f'Europe never repeats the country in a place ({dup[:2]})')

    # Transferable's tab counts role families; UK jobs counts openings.
    tabs = pg.inner_text('.switch [data-view=transferable] .n'), pg.inner_text('.switch [data-view=ukjobs] .n')
    check(tabs[0].endswith('role families') and tabs[1].endswith('roles'), f'Transferable and UK jobs tabs show different counts ({tabs})')

    # Every view uses the same search row and Filters button, which counts what is on.
    for view, sel, pick in [('scaleup', 'select[data-f=days]', '7'), ('transferable', '#f-days', '7'), ('ukjobs', '#uk-days', '7')]:
        pg.goto(base + '#' + view, wait_until='networkidle')
        pg.wait_for_selector(f'#jd-view[data-view={view}] .search-row button[aria-controls]')
        settled(pg, f'#jd-view[data-view={view}] .search-row button[aria-controls]')
        btn = pg.locator(f'#jd-view[data-view={view}] .search-row button[aria-controls]').first
        check(btn.inner_text() == 'Filters', f'{view}: one Filters button next to the search box')
        open_filters(pg)
        pg.select_option('#jd-view ' + sel, pick)
        pg.wait_for_timeout(300)
        check(btn.inner_text() == 'Filters (1)', f'{view}: the Filters button says one filter is on ({btn.inner_text()!r})')
        pg.click('#jd-view .filter-actions button:has-text("Reset")')
        pg.wait_for_timeout(300)
        check(btn.inner_text() == 'Filters', f'{view}: Reset clears the count')

    # An empty search fills the width instead of sitting in the narrow list column.
    pg.goto(base + '#scaleup', wait_until='networkidle')
    pg.wait_for_selector('#jd-view #cards .card')
    pg.fill('#jd-view #q', 'zzqqxx')
    pg.wait_for_timeout(500)
    box = pg.locator('#jd-view #cards .empty').bounding_box()
    check(box and box['width'] > 900, f'no-results message spans the list width ({box and round(box["width"])}px)')

    # Upload CV can be reached and opened from the keyboard.
    check(pg.get_attribute('#jd-cv-upload', 'tabindex') == '0' and pg.get_attribute('#jd-cv-upload', 'role') == 'button', 'Upload CV is a focusable button')
    with pg.expect_file_chooser(timeout=3000) as fc:
        pg.focus('#jd-cv-upload')
        pg.keyboard.press('Enter')
    check(fc.value is not None, 'Enter on Upload CV opens the file picker')

    # Phones: a first visit sees the full CV box; a returning visitor without a CV gets one line and jobs on the first screen.
    first = page_for(browser, errors, width=375)
    first.goto(base + '#scaleup', wait_until='networkidle')
    first.wait_for_selector('#jd-view #cards .card')
    check(first.is_visible('#jd-cv .samples') and not first.is_visible('#jd-cv-open'), 'phone, first visit: the full CV box with samples')
    first.reload(wait_until='networkidle')
    first.wait_for_selector('#jd-view #cards .card')
    check(first.is_visible('#jd-cv-open') and not first.is_visible('#jd-cv .samples'), 'phone, returning visitor: CV box shrinks to one line')
    top = first.locator('#jd-view #cards .card').first.bounding_box()['y']
    check(top < 900, f'phone, returning visitor: the first job starts on the first screen ({round(top)}px)')
    first.click('#jd-cv-open')
    check(first.is_visible('#jd-cv .samples'), 'Add CV opens the full CV box again')

    # The meaning checkbox is set before the data arrives, so it never flicks from off to on.
    slow = page_for(browser, errors, width=1280)
    slow.route('**/data/**', lambda r: (time.sleep(2), r.continue_()))
    slow.goto(base + '#scaleup', wait_until='commit')
    slow.wait_for_selector('#jd-view .skeleton')
    check(slow.locator('#jd-view .skeleton .sk-card').count() >= 3, 'placeholder cards show while the jobs download')
    check(slow.is_checked('#jd-smart'), 'Match by meaning shows its setting while the jobs download')
    check(not errors, f'dashboard polish: no page errors {errors[:2]}')


EXTRA.append(dashboard_polish_checks)

def main():
    base = sys.argv[1] if len(sys.argv) > 1 else None
    srv = None
    if not base:
        # Mirror GitHub Pages, which serves the site under /jobs-dashboard/.
        site = Path(tempfile.mkdtemp())
        (site / 'jobs-dashboard').symlink_to(ROOT / 'docs', target_is_directory=True)
        srv, root = serve(site)
        base = root + 'jobs-dashboard/'
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
        shell_checks(browser, base)
        carry_over_checks(browser, base)
        if srv:
            missing_data_checks(browser)
        only = os.environ.get('SMOKE_ONLY')
        for fn in EXTRA:
            if not only or fn.__name__ in only.split(','):
                fn(browser, base)
        browser.close()
    if srv:
        srv.shutdown()
    print(f'\n{len(failures)} failed' if failures else '\nall passed')
    sys.exit(1 if failures else 0)


if __name__ == '__main__':
    main()
