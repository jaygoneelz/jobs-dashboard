"""Daily refresh: fetch roles, check the Dutch and Irish sponsor registers, write docs/data/<view>/*.json."""
import io, json, os, re, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import scrape

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get('JD_DATA_DIR') or ROOT / 'docs' / 'data' / 'eu')
DATA.mkdir(parents=True, exist_ok=True)
NOW = datetime.now(timezone.utc)
TODAY = NOW.date().isoformat()
THRESHOLDS = json.load(open(Path(__file__).parent / 'thresholds.json'))

IND_URL = 'https://ind.nl/en/public-register-recognised-sponsors/public-register-work'
DETE_PAGE = 'https://enterprise.gov.ie/en/publications/employment-permit-statistics-{year}.html'
DETE_BASE = 'https://enterprise.gov.ie'

LEGAL = {'bv', 'b', 'v', 'nv', 'gmbh', 'ag', 'kg', 'se', 'ug', 'co', 'mbh', 'ltd', 'limited', 'unlimited', 'company', 'dac', 'plc', 'inc',
         'oy', 'oyj', 'ab', 'holding', 'holdings', 'group', 'the', 'and', 'international', 'nederland', 'netherlands', 'ireland', 'europe', 'emea'}


def name_words(name):
    n = re.sub(r'\(.*?\)', ' ', (name or '').lower())
    return [w for w in re.findall(r'[a-z0-9]+', n) if w not in LEGAL]


def build_index(names):
    idx = {}
    for n in names:
        t = name_words(n)
        if t:
            idx.setdefault(t[0], []).append((t, n))
    return idx


def lookup(idx, name):
    t = name_words(name)
    if not t:
        return None
    for cand, orig in idx.get(t[0], []):
        k = min(len(t), len(cand), 2)
        if cand[:k] == t[:k] and (len(t) == 1 and len(cand) <= 2 or k >= 2 or len(cand) == 1):
            return orig
    return None


def ind_register():
    page = scrape.fetch(IND_URL, 'text/html')
    names = [scrape.strip(n) for n in re.findall(r'<th scope="row">(.*?)</th>', page, re.S)]
    if len(names) < 1000:
        raise RuntimeError(f'IND register parse gave {len(names)} names')
    return names


def dete_register():
    import openpyxl
    for year in (NOW.year, NOW.year - 1):
        try:
            page = scrape.fetch(DETE_PAGE.format(year=year), 'text/html')
        except Exception:
            continue
        m = re.search(r'href="([^"]*employment-permits-issued-to-companies-\d{4}\.xlsx)"', page)
        if not m:
            continue
        url = m.group(1) if m.group(1).startswith('http') else DETE_BASE + m.group(1)
        req = scrape.urllib.request.Request(url, headers={'User-Agent': scrape.UA})
        raw = scrape.urllib.request.urlopen(req, timeout=60).read()
        ws = openpyxl.load_workbook(io.BytesIO(raw), read_only=True).active
        counts = {}
        for r in list(ws.iter_rows(values_only=True))[1:]:
            if r and r[0]:
                counts[str(r[0]).strip()] = r[-1] or 0
        return year, url, counts
    raise RuntimeError('DETE permits file not found')


def threshold_check(j):
    t = THRESHOLDS['countries'].get(j['Country'])
    sal = j.get('Salary EUR (annual min)')
    if not t or not (t.get('annual_eur') or t.get('monthly_eur')):
        return ''
    floor = t.get('annual_eur') or t['monthly_eur'] * 12
    if not sal:
        return 'No salary in ad'
    if sal >= floor:
        return 'Meets threshold'
    if sal >= floor * 0.92:
        return 'Borderline'
    return 'Below threshold'


def visa_signal(j, ind, dete, dete_year):
    c = j['Country']
    if c == 'Netherlands':
        if ind is None:
            return 'IND register not checked today'
        hit = lookup(ind, j['Employer'])
        return 'IND recognised sponsor' if hit else 'Not on IND sponsor register'
    if c == 'Ireland':
        if dete is None:
            return 'Irish permit list not checked today'
        hit = lookup(dete[0], j['Employer'])
        return permits(dete[1][hit], dete_year) if hit else f'No Irish permits found for {dete_year}'
    if c == 'Gibraltar':
        return 'Employer applies for a Gibraltar work permit'
    if c == 'Denmark':
        return scrape.DK_CONFIRMED if j.get('Visa') == scrape.DK_CONFIRMED else scrape.DK_UNCONFIRMED
    return 'No national register (Blue Card open to any employer)' if c == 'Germany' else 'No national register'


CITIES = {
    'Berlin': 'berlin|potsdam', 'Munich': r'munich|münchen|muenchen|ismaning|garching', 'Hamburg': 'hamburg', 'Cologne': r'cologne|köln|koeln',
    'Frankfurt': 'frankfurt', 'Stuttgart': 'stuttgart', 'Düsseldorf': r'düsseldorf|duesseldorf', 'Leipzig': 'leipzig', 'Dresden': 'dresden',
    'Karlsruhe': 'karlsruhe', 'Bremen': 'bremen', 'Hanover': r'hanover|hannover', 'Nuremberg': r'nuremberg|nürnberg|nuernberg',
    'Amsterdam': r'amsterdam|amstelveen|diemen|hoofddorp|schiphol', 'Rotterdam': 'rotterdam', 'Utrecht': 'utrecht', 'The Hague': r'the hague|den haag',
    'Eindhoven': 'eindhoven', 'Delft': 'delft', 'Leiden': 'leiden', 'Groningen': 'groningen',
    'Dublin': 'dublin', 'Cork': 'cork', 'Galway': 'galway', 'Limerick': 'limerick',
    'Helsinki': r'helsinki|espoo|vantaa', 'Tampere': 'tampere', 'Oulu': 'oulu', 'Turku': 'turku',
    'Gibraltar': 'gibraltar',
    'Copenhagen': r'copenhagen|københavn|kobenhavn|frederiksberg|lyngby|hellerup|valby', 'Aarhus': r'aarhus|århus', 'Odense': 'odense', 'Aalborg': 'aalborg',
}
CITY_RE = [(c, re.compile(r'(?<![a-zà-ÿ])(' + t + r')(?![a-zà-ÿ])', re.I)) for c, t in CITIES.items()]


def city_group(j):
    city = j.get('City') or ''
    hits = [c for c, rx in CITY_RE if rx.search(city)]
    if len(hits) == 1:
        return hits[0]
    if len(hits) > 1:
        return f"{j['Country']} (several cities)"
    return f"{j['Country']} (remote / other)"


KEEP = {'Media & Communications', 'Marketing & Content', 'Game Development', 'Software Engineering', 'Data & AI', 'Design & UX', 'QA & Testing', 'DevOps & Infrastructure', 'Security', 'Product', 'Hardware & Science'}


POOL = re.compile(r'talent (community|pool|network)|general application|open application|speculative application|initiativbewerbung', re.I)


def in_scope(r):
    if POOL.search(r.get('Title') or ''):
        return False
    # Gibraltar's market is mostly iGaming, so every role there is in scope.
    if r.get('Country') == 'Gibraltar':
        return True
    return r['Family'] in KEEP or (r['Family'] == 'Other' and r.get('Type') == 'Games studio')


def permits(n, year):
    return f"{n} Irish permit{'s' if n != 1 else ''} in {year}"


def load(name, default):
    p = DATA / name
    return json.loads(p.read_text()) if p.exists() else default


def carried_over(prev, status, rows):
    """Roles from boards that failed this run, kept for up to 14 days. jobs.ac.uk lists many employers, so its rows go by source."""
    failed = {s['Employer'] for s in status if s['Status'] != 'ok'}
    listing_failed = any(s['ATS'] == 'JobsAcUk' and s['Status'] != 'ok' for s in status)
    cutoff = (NOW - timedelta(days=14)).date().isoformat()
    ids = {r['Job ID'] for r in rows}
    return [dict(j, Stale=True) for j in prev.values()
            if (j['Employer'] in failed or (listing_failed and j.get('ATS') == 'jobs.ac.uk'))
            and j['Job ID'] not in ids and (j.get('Last Seen') or TODAY) >= cutoff]


def source_label(r):
    return 'jobs.ac.uk' if r.get('ATS') == 'jobs.ac.uk' else 'Company careers site'


def main():
    prev = {j['Job ID']: j for j in load('jobs.json', [])}
    first_run = not prev

    rows, status = scrape.run()
    failed = {s['Employer'] for s in status if s['Status'] != 'ok'}

    errors = {}
    try:
        ind = build_index(ind_register())
    except Exception as e:
        ind, errors['IND'] = None, str(e)[:120]
    try:
        dete_year, dete_url, counts = dete_register()
        dete = (build_index(counts), counts)
    except Exception as e:
        dete, dete_year, dete_url, errors['DETE'] = None, '', '', str(e)[:120]

    rows += carried_over(prev, status, rows)

    out = []
    for r in rows:
        if not in_scope(r):
            continue
        r['Visa'] = visa_signal(r, ind, dete, dete_year)
        r['Threshold'] = threshold_check(r)
        r['City Group'] = city_group(r)
        r['Source'] = source_label(r)
        p = prev.get(r['Job ID'])
        r['First Seen'] = p.get('First Seen', '') if p else ('' if first_run else TODAY)
        if not r.get('Stale'):
            r['Stale'] = False
            r['Last Seen'] = TODAY
        out.append(r)
    closed = len([k for k in prev if k not in {r['Job ID'] for r in out}])

    employers = []
    for s in status:
        e = dict(s)
        if s['ATS'] == 'JobsAcUk':
            e['Register'] = ''
        elif s['Country'] == 'Netherlands' and ind is not None:
            e['Register'] = 'IND recognised sponsor' if lookup(ind, s['Employer']) else 'Not on IND register'
        elif s['Country'] == 'Ireland' and dete is not None:
            hit = lookup(dete[0], s['Employer'])
            e['Register'] = permits(dete[1][hit], dete_year) if hit else f'No Irish permits in {dete_year}'
        else:
            e['Register'] = ''
        employers.append(e)

    meta = {
        'updated_at': NOW.isoformat(timespec='minutes'),
        'roles': len(out), 'out_of_scope_skipped': len(rows) - len(out), 'new_today': sum(1 for r in out if r['First Seen'] == TODAY), 'closed_since_last_run': closed,
        'boards_ok': len(status) - len(failed), 'boards_failed': sorted(failed),
        'ind_register': IND_URL if ind is not None else '', 'dete_register': dete_url, 'register_errors': errors,
        'by_country': {c: sum(1 for r in out if r['Country'] == c) for c in THRESHOLDS['countries']},
    }
    (DATA / 'jobs.json').write_text(json.dumps(out, ensure_ascii=False, indent=0))
    (DATA / 'employers.json').write_text(json.dumps(employers, ensure_ascii=False, indent=0))
    (DATA / 'thresholds.json').write_text(json.dumps(THRESHOLDS, ensure_ascii=False, indent=1))
    (DATA / 'meta.json').write_text(json.dumps(meta, indent=1))
    print(json.dumps(meta, indent=1))


if __name__ == '__main__':
    main()
