"""Daily refresh: scrape sponsor job boards, check the sponsor register, write docs/data/<view>/*.json."""
import os, csv, io, json, re, sys, urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import scrape

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get('JD_DATA_DIR') or ROOT / 'docs' / 'data' / 'scaleup')
DATA.mkdir(parents=True, exist_ok=True)
REGISTER_PAGE = 'https://www.gov.uk/government/publications/register-of-licensed-sponsors-workers'
NOW = datetime.now(timezone.utc)
TODAY = NOW.date().isoformat()


def load(name, default):
    p = DATA / name
    return json.loads(p.read_text()) if p.exists() else default


def city_group(city):
    c = city.lower()
    if ';' in city:
        return 'Multiple / Remote (UK)'
    if 'london' in c:
        return 'London'
    if 'remote' in c or c in ('united kingdom', 'uk', ''):
        return 'Remote (UK)'
    return city.split(',')[0].strip()


def norm(s):
    return re.sub(r'[^a-z0-9]', '', s.lower())


def check_register():
    """Return (register_date, set of Scale-up sponsor names) from the latest GOV.UK register CSV."""
    page = scrape.fetch(REGISTER_PAGE, 'text/html')
    link = re.search(r'https://assets\.publishing\.service\.gov\.uk/[^"]+\.csv', page)
    if not link:
        raise RuntimeError('register CSV link not found')
    url = link.group(0)
    date = (re.search(r'(\d{4}-\d{2}-\d{2})', url) or [None, ''])[1]
    text = scrape.fetch(url, 'text/csv')
    rows = csv.DictReader(io.StringIO(text.lstrip('﻿')))
    names = {}
    for r in rows:
        if 'scale' in (r.get('Route') or '').lower():
            names[r['Organisation Name'].strip()] = (r.get('Town/City') or '').strip()
    return date, url, names


def main():
    prev_jobs = {j['Job ID']: j for j in load('jobs.json', [])}
    first_run = not prev_jobs
    scrape.KNOWN_ROWS.update({jid: j for jid, j in prev_jobs.items() if j.get('ATS') == 'Workday'})
    rows, status = scrape.run()
    failed = {s['Employer'] for s in status if s['Status'] != 'ok'}
    covered = {s['Employer'] for s in status if s['Status'] == 'ok'}
    base_names = [b['Sponsor'] for b in csv.DictReader(open(Path(__file__).parent / 'sponsors_base.csv'))]
    portal_rows, portal_status = scrape.portal_run(base_names, skip=covered)
    portal_ok = {p['Portal'] for p in portal_status if p['Status'] == 'ok'}
    portal_counts = {}
    for p in portal_status:
        portal_counts.setdefault(p['Employer'], {})[p['Portal']] = p['UK jobs']
    seen_keys = set()
    for r in rows:
        seen_keys.add((scrape._norm(r['Employer']), scrape._norm(r['Title']), city_group(r.get('City', ''))))
    for r in portal_rows:
        key = (scrape._norm(r['Employer']), scrape._norm(r['Title']), city_group(r.get('City', '')))
        if key not in seen_keys:
            seen_keys.add(key)
            rows.append(r)

    # keep last known roles for sources that failed this run
    cutoff = (NOW - timedelta(days=14)).date().isoformat()
    for j in prev_jobs.values():
        lost_portal = j.get('ATS') in ('Reed', 'Adzuna') and j['ATS'] not in portal_ok
        if (j['Employer'] in failed or lost_portal) and j['Job ID'] not in {r['Job ID'] for r in rows}:
            if (j.get('Last Seen') or TODAY) >= cutoff:
                rows.append(dict(j, Stale=True, **{'Last Seen': j.get('Last Seen') or TODAY}))

    out = []
    for r in rows:
        if 'Family' not in r:
            r['Family'], r['Skills'], r['Seniority'] = scrape.classify(r['Title'], r.get('JD Snippet', ''))
        for old in ('CV Fit', 'Matched Keyword', 'Function'):
            r.pop(old, None)
        if not r.get('City', '').strip() and r['Employer'] == 'Community Fibre Limited':
            r['City'] = 'London'
        r['City Group'] = city_group(r.get('City', ''))
        r['Source'] = r.get('ATS') if r.get('ATS') in ('Reed', 'Adzuna') else 'Company careers site'
        p = prev_jobs.get(r['Job ID'])
        r['First Seen'] = p.get('First Seen', '') if p else ('' if first_run else TODAY)
        if not r.get('Stale'):
            r['Stale'] = False
            r['Last Seen'] = TODAY
        out.append(r)
    seen = {r['Job ID'] for r in out}
    closed = [j for jid, j in prev_jobs.items() if jid not in seen]

    # sponsors: mapped base list plus anything new on the register
    base = list(csv.DictReader(open(Path(__file__).parent / 'sponsors_base.csv')))
    counts = {s['Employer']: s for s in status}
    reg_date, reg_url, reg_err = '', '', ''
    try:
        reg_date, reg_url, reg_names = check_register()
    except Exception as e:
        reg_names, reg_err = None, str(e)[:120]
    known = {norm(b['Sponsor']) for b in base}
    sponsors = []
    for b in base:
        s = counts.get(b['Sponsor'])
        b['UK jobs'] = s['UK jobs'] if s else 0
        pc = portal_counts.get(b['Sponsor'], {})
        via = [f'{n} on {p}' for p, n in pc.items() if n]
        if via:
            b['UK jobs'] = b['UK jobs'] + sum(pc.values())
            b['Notes'] = 'Roles found on job portals: ' + ', '.join(via)
        if s:
            b['Notes'] = 'Scraped' if s['Status'] == 'ok' else f"Last run failed ({s['Status'][:60]}); showing last known roles"
        if reg_names is not None and b['Sponsor'] not in reg_names and norm(b['Sponsor']) not in {norm(n) for n in reg_names}:
            b['Notes'] = 'No longer on the Scale-up register. ' + b['Notes']
        sponsors.append(b)
    if reg_names:
        for n, town in sorted(reg_names.items()):
            if norm(n) not in known:
                sponsors.append({'Sponsor': n, 'Town/City': town, 'Rating': 'Worker (A rating)', 'Route': 'Scale-up',
                                 'Sector': 'Unknown', 'In scope': 'New', 'ATS': 'Not mapped', 'Careers URL': '',
                                 'Notes': 'New on the register: careers page not mapped yet', 'UK jobs': 0})

    meta = {
        'updated_at': NOW.isoformat(timespec='minutes'),
        'register_date': reg_date, 'register_url': reg_url, 'register_error': reg_err,
        'roles': len(out), 'new_today': sum(1 for r in out if r['First Seen'] == TODAY),
        'closed_since_last_run': len(closed),
        'sources_ok': len(status) - len(failed), 'sources_failed': sorted(failed),
        'portals': sorted(portal_ok), 'portal_roles': len([r for r in out if r.get('Source') in ('Reed', 'Adzuna')]),
    }
    (DATA / 'jobs.json').write_text(json.dumps(out, ensure_ascii=False, indent=0))
    (DATA / 'sponsors.json').write_text(json.dumps(sponsors, ensure_ascii=False, indent=0))
    (DATA / 'meta.json').write_text(json.dumps(meta, indent=1))
    print(json.dumps(meta, indent=1))


if __name__ == '__main__':
    main()
