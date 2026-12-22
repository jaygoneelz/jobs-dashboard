"""Daily refresh: read verified employer job boards and the Reed API, keep roles that map to a
role family in the taxonomy, flag licensed sponsors, and write docs/data/jobs.json and meta.json.

Run: python scraper/update.py
Env: REED_API_KEY (optional; Reed is skipped without it)
"""
import base64, csv, html, io, json, os, random, re, sys, threading, time, urllib.error, urllib.parse, urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scrub import scrub
from requirements import requirements
import fingerprints

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get('JD_DATA_DIR') or ROOT / 'docs' / 'data' / 'transferable')
TAX = json.load(open(ROOT / 'docs' / 'taxonomy' / 'taxonomy.json'))
BOARDS = json.load(open(Path(__file__).parent / 'boards.json'))
REGISTER_PAGE = 'https://www.gov.uk/government/publications/register-of-licensed-sponsors-workers'
UA = 'jobs-dashboard/1.0 (+https://github.com/jaygoneelz/jobs-dashboard)'
NOW = datetime.now(timezone.utc)
TODAY = NOW.date().isoformat()
GRACE_DAYS = 7          # keep last-known roles of a source that failed today for up to this long
SITE = dict(gh='Greenhouse', lever='Lever', levereu='Lever', ashby='Ashby', sr='SmartRecruiters', workable='Workable',
            tt='Teamtailor', rec='Recruitee', pin='Pinpoint', workday='Workday', reed='Reed',
            nhs='NHS Jobs', uni='University', acuk='jobs.ac.uk')

log = lambda *a: print(*a, flush=True)


def fetch(url, accept='application/json', data=None, headers=None, tries=2):
    h = {'User-Agent': UA, 'Accept': accept, **(headers or {})}
    if data is not None:
        h['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, data=data, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            body = r.read().decode('utf-8', 'ignore')
        return json.loads(body) if 'json' in accept else body
    except urllib.error.HTTPError as e:
        if e.code == 429 and tries > 1:
            time.sleep(30)
            return fetch(url, accept, data, headers, tries - 1)
        raise


def strip(h):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', html.unescape(h or '')))).strip()


def iso(v):
    if not v:
        return ''
    if isinstance(v, (int, float)):
        return datetime.fromtimestamp(v / 1000, timezone.utc).date().isoformat()
    for fmt in ('%a, %d %b %Y %H:%M:%S %z', '%a, %d %b %Y %H:%M:%S %Z', '%d/%m/%Y'):
        try:
            return datetime.strptime(v.strip(), fmt).date().isoformat()
        except ValueError:
            pass
    m = re.match(r'\d{4}-\d{2}-\d{2}', str(v))
    return m.group(0) if m else ''


# ---------- location ----------
UK_WORDS = re.compile(r'\b(united kingdom|uk|gb|gbr|great britain|england|scotland|wales|northern ireland|london|manchester|'
                      r'birmingham|leeds|glasgow|edinburgh|bristol|liverpool|sheffield|newcastle|nottingham|cambridge|oxford|'
                      r'brighton|guildford|leamington|cardiff|belfast|dundee|reading|milton keynes|southampton|coventry|leicester|'
                      r'york|warwick|derby|bath|exeter|norwich|aberdeen|swansea|sunderland|salford|stockport|croydon|farnborough|'
                      r'basingstoke|slough|watford|crawley|chester|plymouth|portsmouth|bournemouth|hull|preston|bradford|'
                      r'wolverhampton|ipswich|peterborough|northampton|luton|chelmsford|maidstone|canterbury|solihull|cheltenham)\b', re.I)
NON_UK = re.compile(r'\b(united states|usa|us|new york|san francisco|california|texas|canada|toronto|india|bangalore|bengaluru|'
                    r'hyderabad|pune|chennai|germany|berlin|munich|france|paris|spain|barcelona|madrid|poland|warsaw|netherlands|'
                    r'amsterdam|ireland|dublin|singapore|australia|sydney|new south wales|melbourne|japan|tokyo|china|shanghai|'
                    r'hong kong|dubai|uae|sweden|stockholm|finland|helsinki|denmark|copenhagen|portugal|lisbon|italy|milan|'
                    r'romania|ukraine|philippines|brazil|mexico|israel|south africa|czech|prague|serbia|cyprus|malta|estonia|'
                    r'latvia|lithuania|greece|austria|vienna|switzerland|zurich|belgium|brussels|norway|oslo|turkey|vietnam|malaysia)\b', re.I)
US_STATE = re.compile(r',\s*(AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|'
                      r'OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC)\b')


def primary(loc):
    return re.split(r'\s*[;|]\s*|\s+or\s+', loc or '')[0].strip()


# Reed often gives a full postcode as the location; its letters name the postcode area.
POSTCODE_AREA = dict(
    AB='Aberdeen', AL='St Albans', B='Birmingham', BA='Bath', BB='Blackburn', BD='Bradford', BH='Bournemouth', BL='Bolton',
    BN='Brighton', BR='Bromley', BS='Bristol', BT='Belfast', CA='Carlisle', CB='Cambridge', CF='Cardiff', CH='Chester',
    CM='Chelmsford', CO='Colchester', CR='Croydon', CT='Canterbury', CV='Coventry', CW='Crewe', DA='Dartford', DD='Dundee',
    DE='Derby', DG='Dumfries', DH='Durham', DL='Darlington', DN='Doncaster', DT='Dorchester', DY='Dudley', E='London',
    EC='London', EH='Edinburgh', EN='Enfield', EX='Exeter', FK='Falkirk', FY='Blackpool', G='Glasgow', GL='Gloucester',
    GU='Guildford', HA='Harrow', HD='Huddersfield', HG='Harrogate', HP='Hemel Hempstead', HR='Hereford', HS='Outer Hebrides',
    HU='Hull', HX='Halifax', IG='Ilford', IP='Ipswich', IV='Inverness', KA='Kilmarnock', KT='Kingston upon Thames',
    KW='Kirkwall', KY='Kirkcaldy', L='Liverpool', LA='Lancaster', LD='Llandrindod Wells', LE='Leicester', LL='Llandudno',
    LN='Lincoln', LS='Leeds', LU='Luton', M='Manchester', ME='Rochester', MK='Milton Keynes', ML='Motherwell', N='London',
    NE='Newcastle upon Tyne', NG='Nottingham', NN='Northampton', NP='Newport', NR='Norwich', NW='London', OL='Oldham',
    OX='Oxford', PA='Paisley', PE='Peterborough', PH='Perth', PL='Plymouth', PO='Portsmouth', PR='Preston', RG='Reading',
    RH='Redhill', RM='Romford', S='Sheffield', SA='Swansea', SE='London', SG='Stevenage', SK='Stockport', SL='Slough',
    SM='Sutton', SN='Swindon', SO='Southampton', SP='Salisbury', SR='Sunderland', SS='Southend-on-Sea', ST='Stoke-on-Trent',
    SW='London', SY='Shrewsbury', TA='Taunton', TD='Galashiels', TF='Telford', TN='Tonbridge', TQ='Torquay', TR='Truro',
    TS='Middlesbrough', TW='Twickenham', UB='Southall', W='London', WA='Warrington', WC='London', WD='Watford',
    WF='Wakefield', WN='Wigan', WR='Worcester', WS='Walsall', WV='Wolverhampton', YO='York', ZE='Lerwick',
)
POSTCODE = re.compile(r'([A-Z]{1,2})\d[A-Z\d]?\s*\d[A-Z]{2}', re.I)


def postcode_place(text):
    m = POSTCODE.fullmatch(text.strip())
    return POSTCODE_AREA.get(m.group(1).upper()) if m else None


def uk_city(loc):
    """Return a display city for a UK primary location, or None if the primary location is outside the UK."""
    p = primary(loc)
    if not p:
        return None
    if US_STATE.search(p):
        return None
    if NON_UK.search(p) and not re.search(r'united kingdom|\(gb\)|\(uk\)|,\s*uk\b|\bengland\b|\bscotland\b|\blondon\b', p, re.I):
        return None
    if not (UK_WORDS.search(p) or re.search(r'\((gb|uk|gbr)\)', p, re.I)):
        return None
    c = re.sub(r'\((gb|uk|gbr|united kingdom)\)', '', p, flags=re.I)
    c = re.sub(r',?\s*(united kingdom|uk|england|scotland|wales|great britain|gb)\b.*$', '', c, flags=re.I).strip(' ,-')
    if not c or re.fullmatch(r'remote|hybrid|anywhere|any|various|multiple locations', c, re.I):
        return 'Remote / UK-wide'
    if re.search(r'london', c, re.I):
        return 'London'
    place = postcode_place(c.split(',')[0])
    if place:
        return place
    return c.split(',')[0].strip().title() if c.isupper() or c.islower() else c.split(',')[0].strip()


# ---------- role family and seniority ----------
def _rx(t):
    return re.compile(r'(?<![a-z0-9+#])' + re.escape(t.lower()) + r'(?![a-z0-9+#])')


TITLE_RX = sorted(((len(t), f['id'], _rx(t), t) for f in TAX['families'] for t in f['titles']), key=lambda x: -x[0])
# generic titles only count in a job ad when the ad also names the sector
HOSP = r'restaurant|hotel|hospitality|\bbar\b|\bpub\b|cafe|café|kitchen|catering|\bvenue\b|food|guest|front of house|coffee'
SECTOR = {
    ('hosp-mgmt', 'assistant manager'): HOSP, ('hosp-mgmt', 'general manager'): HOSP, ('hosp-mgmt', 'operations manager'): HOSP,
    ('hosp-super', 'supervisor'): HOSP, ('hosp-super', 'team leader'): HOSP,
    ('retail-super', 'team leader'): r'retail|store|shop',
    ('office-admin', 'administrator'): r'^(?!.*\b(database|system|systems|network|cloud|platform|salesforce|sharepoint|servicenow|linux|it)\b)',
    ('broadcast', 'assistant producer'): r'video|tv|television|radio|podcast|audio|news|broadcast|film|documentar|content|commercial|digital|editorial',
    ('broadcast', 'producer'): r'video|tv|television|radio|podcast|audio|news|broadcast|film|documentar|content|commercial|digital|editorial',
    ('research-policy', 'researcher'): r'^(?!.*\b(ux|user|design|machine learning|ml|ai|data|scientist|clinical|market)\b)',
    ('content-writer', 'writer'): r'^(?!.*\b(technical|ux|code|software)\b)',
    ('logistics', 'planner'): r'supply|logistics|demand|production|transport|inventory|stock|warehouse|materials',
}
INTERN = re.compile(r'\b(intern|internship|placement|year in industry)\b', re.I)
JUNIOR = re.compile(r'\b(graduate|grad|junior|jr\.?|entry[- ]level|trainee|apprentice|apprenticeship|associate|assistant|early careers?)\b', re.I)
SENIOR = re.compile(r'\b(senior|sr\.?|staff|principal|lead|head|director|vp|vice president|chief|architect)\b', re.I)
MANAGER = re.compile(r'\bmanager\b', re.I)
NOT_ROLE = re.compile(r'\b(volunteer|unpaid|commission only|self[- ]employed franchise)\b', re.I)


def family_of(title):
    t = (title or '').lower()
    for _, fid, rx, term in TITLE_RX:
        if rx.search(t) and re.search(SECTOR.get((fid, term), ''), t):
            return fid
    return None


def seniority(title):
    if INTERN.search(title):
        return 'Intern / placement'
    if JUNIOR.search(title):
        return 'Entry / junior'
    if SENIOR.search(title):
        return 'Senior / lead'
    if MANAGER.search(title):
        return 'Manager'
    return 'Mid / unspecified'


# ---------- salary ----------
MONEY = re.compile(r'£\s?(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*(k)?', re.I)


def salary_text(lo, hi, period='year'):
    if not lo:
        return '', None
    lo, hi = float(lo), float(hi or lo)
    if period == 'hour' or lo < 200:
        s = f'£{lo:,.2f}' + (f'–£{hi:,.2f}' if hi != lo else '') + ' per hour'
        return s, round(lo * 37.5 * 52)
    if lo < 18000:
        return '', None
    s = f'£{lo:,.0f}' + (f'–£{hi:,.0f}' if hi != lo else '')
    return s, round(lo)


def salary_from_text(text):
    for m in re.finditer(r'[^.\n]{0,60}£[^.\n]{0,80}', text or ''):
        seg = m.group(0)
        if not re.search(r'salary|compensation|base pay|pay range|per annum|a year|per year|per hour|an hour|£\d+k', seg, re.I):
            continue
        if re.search(r'budget|allowance|stipend|bonus|learning|referral|equity|pension|relocation|voucher', seg, re.I):
            continue
        vals = [float(v.replace(',', '')) * (1000 if k else 1) for v, k in MONEY.findall(seg)]
        hourly = bool(re.search(r'hour|/hr|p/h', seg, re.I))
        vals = [v for v in vals if (5 <= v < 200 if hourly else 18000 <= v <= 400000)]
        if vals:
            return salary_text(min(vals), max(vals), 'hour' if hourly else 'year')
    return '', None


def public(r):
    return {k: v for k, v in r.items() if not k.startswith('_')}


def row(src, jid, title, employer, loc, url, posted, sal=('', None), board='', text=''):
    title = re.sub(r'\s+', ' ', html.unescape(title or '')).strip()
    city = uk_city(loc)
    fid = family_of(title)
    if not (city and fid and url and url.startswith('http')) or NOT_ROLE.search(title) or US_STATE.search(title):
        return None
    body = strip(text)
    req = {k: v for k, v in requirements(body).items() if v}
    r = {'id': f'{SITE[src]}:{jid}', 'title': title, 'employer': (employer or '').strip(), 'family': fid,
            'seniority': seniority(title), 'city': city, 'salary': sal[0], 'salary_min': sal[1], 'posted': posted,
            'url': url, 'site': SITE[src], 'board': board, '_text': body[:1500]}
    if req:
        r['req'] = req
    return r


# ---------- employer boards (public ATS endpoints) ----------
def b_gh(slug, emp):
    for j in fetch(f'https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true').get('jobs', []):
        yield row('gh', j['id'], j['title'], emp, (j.get('location') or {}).get('name', ''), j.get('absolute_url'),
                  iso(j.get('first_published') or j.get('updated_at')), salary_from_text(strip(j.get('content'))), 'Greenhouse',
                  j.get('content'))


def b_lever(slug, emp, host='api.lever.co', key='lever'):
    for j in fetch(f'https://{host}/v0/postings/{slug}?mode=json') or []:
        loc = (j.get('categories') or {}).get('location', '') + (f" ({j['country']})" if j.get('country') else '')
        sr = j.get('salaryRange') or {}
        sal = salary_text(sr.get('min'), sr.get('max'), 'hour' if 'hour' in (sr.get('interval') or '') else 'year') \
            if (sr.get('currency') or '').upper() == 'GBP' else ('', None)
        lists = ' '.join(f"{x.get('text', '')}: {x.get('content', '')}" for x in j.get('lists') or [])
        yield row(key, j['id'], j.get('text'), emp, loc, j.get('hostedUrl'), iso(j.get('createdAt')), sal, 'Lever',
                  f"{j.get('descriptionPlain') or ''} {lists}")


def b_levereu(slug, emp):
    return b_lever(slug, emp, 'api.eu.lever.co', 'levereu')


def b_ashby(slug, emp):
    for j in fetch(f'https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true').get('jobs', []):
        if j.get('isListed') is False:
            continue
        country = (((j.get('address') or {}).get('postalAddress') or {}).get('addressCountry') or '')
        comp = (j.get('compensation') or {}).get('compensationTierSummary') or ''
        sal = salary_from_text('salary ' + comp) if '£' in comp else ('', None)
        yield row('ashby', j['id'], j['title'], emp, f"{j.get('location', '')} ({country})" if country else j.get('location', ''),
                  j.get('jobUrl'), iso(j.get('publishedAt')), sal, 'Ashby', j.get('descriptionPlain') or j.get('descriptionHtml'))


def b_sr(slug, emp):
    off = 0
    while True:
        d = fetch(f'https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100&offset={off}&country=gb')
        for j in d.get('content', []):
            loc = j.get('location') or {}
            yield row('sr', j['id'], j['name'], emp, f"{loc.get('city', '')} ({loc.get('country', '')})",
                      f'https://jobs.smartrecruiters.com/{slug}/{j["id"]}', iso(j.get('releasedDate')), board='SmartRecruiters')
        off += 100
        if not d.get('content') or off >= d.get('totalFound', 0):
            break
        time.sleep(random.uniform(3, 6))


def b_workable(slug, emp):
    for j in fetch(f'https://apply.workable.com/api/v1/widget/accounts/{slug}').get('jobs', []):
        yield row('workable', j.get('shortcode'), j['title'], emp, f"{j.get('city', '')} ({j.get('country', '')})",
                  j.get('url') or j.get('application_url'), iso(j.get('published_on') or j.get('created_at')), board='Workable',
                  text=j.get('description') or '')


def b_tt(ref, emp):
    url = ref if ref.startswith('http') else f'https://{ref}.teamtailor.com/jobs.rss'
    for it in re.findall(r'<item>(.*?)</item>', fetch(url, 'application/rss+xml'), re.S):
        g = lambda tag: html.unescape((re.search(rf'<{tag}[^>]*>(.*?)</{tag}>', it, re.S) or [None, ''])[1]).strip()
        locs = re.findall(r'<tt:city>(.*?)</tt:city>.*?<tt:country>(.*?)</tt:country>', it, re.S)
        link = g('link')
        yield row('tt', g('guid') or link, g('title'), emp, '; '.join(f'{c} ({k})' for c, k in locs) or 'United Kingdom',
                  link, iso(g('pubDate')), board='Teamtailor', text=g('description'))


def b_rec(slug, emp):
    for j in fetch(f'https://{slug}.recruitee.com/api/offers/').get('offers', []):
        s = j.get('salary') or {}
        sal = salary_text(s.get('min'), s.get('max'), 'hour' if 'hour' in (s.get('period') or '') else 'year') \
            if s.get('currency') == 'GBP' else ('', None)
        yield row('rec', j['id'], j['title'], emp, f"{j.get('city', '')} ({j.get('country_code', '')})",
                  j.get('careers_url'), iso(j.get('published_at')), sal, 'Recruitee', (j.get('description') or '') + ' ' + (j.get('requirements') or ''))


def b_pin(slug, emp):
    for j in fetch(f'https://{slug}.pinpointhq.com/postings.json').get('data', []):
        sal = salary_text(j.get('compensation_minimum'), j.get('compensation_maximum'),
                          'hour' if 'hour' in (j.get('compensation_frequency') or '') else 'year') \
            if j.get('compensation_currency') == 'GBP' else ('', None)
        yield row('pin', j['id'], j['title'], emp, (j.get('location') or {}).get('name', ''), j.get('url'), '', sal, 'Pinpoint',
                  j.get('description') or '')


def b_workday(ref, emp):
    host, tenant, site = ref.split('|')
    api = f'{host}/wday/cxs/{tenant}/{site}'
    off = 0
    while True:
        d = fetch(f'{api}/jobs', data=json.dumps({'appliedFacets': {}, 'limit': 20, 'offset': off, 'searchText': ''}).encode())
        for j in d.get('jobPostings', []):
            days = re.search(r'(\d+)\+?\s*days?', (j.get('postedOn') or '').lower())
            posted = TODAY if 'today' in (j.get('postedOn') or '').lower() else \
                (NOW.date() - timedelta(days=int(days.group(1)))).isoformat() if days else ''
            loc = re.sub(r'^UK\s*-\s*', 'United Kingdom ', j.get('locationsText', ''))
            yield row('workday', j['externalPath'].rsplit('_', 1)[-1], j['title'], emp, loc, f"{host}/{site}{j['externalPath']}", posted,
                      board='Workday')
        off += len(d.get('jobPostings', []))
        if not d.get('jobPostings') or off >= d.get('total', 0):
            break
        time.sleep(random.uniform(3, 6))


BOARD_FN = dict(gh=b_gh, lever=b_lever, levereu=b_levereu, ashby=b_ashby, sr=b_sr, workable=b_workable, tt=b_tt,
                rec=b_rec, pin=b_pin, workday=b_workday)


def run_boards():
    """One thread per ATS host, sequential within a host with a random 3-6 s pause between requests."""
    jobs, status, lock = [], [], threading.Lock()
    by_ats = {}
    for b in BOARDS:
        by_ats.setdefault(b['ats'], []).append(b)

    def worker(items):
        for b in items:
            try:
                found = [r for r in BOARD_FN[b['ats']](b['ref'], b['employer']) if r]
                st = 'ok'
            except Exception as e:
                found, st = [], f'error: {scrub(e)[:80]}'
            with lock:
                jobs.extend(found)
                status.append({'employer': b['employer'], 'site': SITE[b['ats']], 'roles': len(found), 'status': st})
            time.sleep(random.uniform(3, 6))
        log(f'  {SITE[items[0]["ats"]]}: {len(items)} boards done')

    threads = [threading.Thread(target=worker, args=(v,)) for v in by_ats.values()]
    [t.start() for t in threads]
    [t.join() for t in threads]
    log(f'Boards: {len(BOARDS)} read, {sum(s["status"] != "ok" for s in status)} failed, {len(jobs)} matching roles')
    return jobs, status


# ---------- job portals with official APIs ----------
def portal_queries():
    """Two title searches per role family keep the daily call count low (27 families x 2)."""
    return [(f['id'], t) for f in TAX['families'] for t in f['titles'][:2]]


def run_reed(auth):
    jobs, calls = [], 0
    auth = {'Authorization': 'Basic ' + base64.b64encode(f'{auth}:'.encode()).decode()}
    for fid, q in portal_queries():
        qs = urllib.parse.urlencode({'keywords': q, 'resultsToTake': 100})
        for j in fetch(f'https://www.reed.co.uk/api/1.0/search?{qs}', headers=auth).get('results', []):
            sal = salary_text(j.get('minimumSalary'), j.get('maximumSalary'))
            r = row('reed', j.get('jobId'), j.get('jobTitle'), j.get('employerName'), (j.get('locationName') or '') + ' (UK)',
                    j.get('jobUrl') or f"https://www.reed.co.uk/jobs/{j.get('jobId')}", iso(j.get('date')), sal, 'Reed', j.get('jobDescription') or '')
            if r:
                r['expires'] = iso(j.get('expirationDate'))
                jobs.append(r)
        calls += 1
        time.sleep(random.uniform(1.5, 3))
    return jobs, calls


def is_open(j, today):
    return not j.get('expires') or j['expires'] >= today


def _title_key(t):
    return re.sub(r'[^a-z0-9]+', ' ', (t or '').lower()).strip()


def merge_copies(jobs):
    """One role per employer and title. Copies posted per town become one role listing every place.
    Employer boards win over Reed, so callers should pass boards first or rely on the sort here."""
    groups = {}
    for j in sorted(jobs, key=lambda j: j['site'] == 'Reed'):
        groups.setdefault((norm_name(j['employer']), _title_key(j['title'])), []).append(j)
    out = []
    for g in groups.values():
        head = dict(g[0])
        places = {}
        for j in g:
            places.setdefault(j['city'], j['url'])
        if len(places) > 1:
            head['places'] = sorted([c, u] for c, u in places.items())
        if len(g) > 1:
            head['also'] = [j['id'] for j in g[1:]]
        out.append(head)
    return out


STOP = {'ltd', 'limited', 'llp', 'plc', 'inc', 'uk', 'u', 'k', 'holdings', 'group', 'services', 'the', 'company', 'co',
        'gb', 'europe', 'international', 'llc', 'gmbh', 'branch', 'london'}


def norm_name(n):
    m = re.search(r'\b(?:t/a|trading as)\s+(.+)$', n or '', re.I)
    n = (m.group(1) if m else n or '').lower().replace('&', ' and ')
    return ' '.join(w for w in re.findall(r'[a-z0-9]+', n) if w not in STOP)


def register_rows(text):
    """Compact Skilled Worker / Scale-up register for the in-app sponsor search: [name, town, routes, rating]."""
    out = {}
    for r in csv.DictReader(io.StringIO(text.lstrip('\ufeff'))):
        route = (r.get('Route') or '').strip()
        if route not in ('Skilled Worker', 'Scale-up'):
            continue
        name = (r.get('Organisation Name') or '').strip()
        key = (name, (r.get('Town/City') or '').strip())
        e = out.setdefault(key, {'routes': set(), 'rating': ''})
        e['routes'].add('S' if route == 'Skilled Worker' else 'U')
        if 'A rating' in (r.get('Type & Rating') or ''):
            e['rating'] = 'A'
        elif not e['rating'] and 'B rating' in (r.get('Type & Rating') or ''):
            e['rating'] = 'B'
    return [[n, t, ''.join(sorted(e['routes'])), e['rating']] for (n, t), e in sorted(out.items(), key=lambda x: (x[0][0].lower(), x[0][1]))]


def load_register():
    page = fetch(REGISTER_PAGE, 'text/html')
    link = re.search(r'https://assets\.publishing\.service\.gov\.uk/[^"]+\.csv', page)
    if not link:
        raise RuntimeError('register CSV link not found on GOV.UK page')
    url = link.group(0)
    text = fetch(url, 'text/csv')
    names = {}
    for r in csv.DictReader(io.StringIO(text.lstrip('﻿'))):
        route = (r.get('Route') or '').strip()
        if route in ('Skilled Worker', 'Scale-up'):
            names.setdefault(norm_name(r['Organisation Name']), set()).add(route)
    date = (re.search(r'(\d{4}-\d{2}-\d{2})', url) or [None, ''])[1]
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / 'register.json').write_text(json.dumps(dict(date=date, url=url, rows=register_rows(text)), ensure_ascii=False, separators=(',', ':')))
    log(f'Register {date}: {len(names)} sponsor names on Skilled Worker / Scale-up routes')
    return dict(url=url, date=date), {k: sorted(v) for k, v in names.items() if k}


# ---------- main ----------
UNIVERSITIES = json.loads((Path(__file__).resolve().parent / 'universities.json').read_text())


def run_nhs(pages=2):
    """NHS Jobs' public search feed, which NHSBSA publishes for other sites to use. Same title searches as Reed."""
    import xml.etree.ElementTree as ET
    jobs, calls = [], 0
    for fid, q in portal_queries():
        for page in range(1, pages + 1):
            qs = urllib.parse.urlencode({'keyword': q, 'page': page})
            root = ET.fromstring(fetch(f'https://www.jobs.nhs.uk/api/v1/search_xml?{qs}', accept='application/xml'))
            calls += 1
            for v in root.iter('vacancyDetails'):
                t = lambda k: (v.findtext(k) or '').strip()
                loc = next((x.text for x in v.iter('location') if x.text), '')
                r = row('nhs', t('id'), t('title'), t('employer'), loc + ' (UK)', t('url'), iso(t('postDate')), salary_from_text(f"salary {t('salary')}"), 'NHS Jobs',
                        t('description'))
                if r:
                    r['expires'] = iso(t('closeDate'))
                    jobs.append(r)
            if page >= int(root.findtext('totalPages') or 1):
                break
            time.sleep(random.uniform(1, 2))
    return jobs, calls


def uni_feed(u):
    import xml.etree.ElementTree as ET
    host = urllib.parse.urlparse(u['feed']).netloc
    for item in ET.fromstring(fetch(u['feed'], accept='application/rss+xml')).iter('item'):
        link = (item.findtext('link') or '').strip()
        ref = urllib.parse.parse_qs(urllib.parse.urlparse(link).query).get('ref', [link])[0]
        title = re.sub(r'\s*\([A-Z0-9/-]{3,}\)\s*$', '', item.findtext('title') or '')
        if re.search(r'internal (only|applicants|candidates)', title, re.I):
            continue
        desc = re.sub(r'<[^>]+>', ' ', html.unescape(item.findtext('description') or ''))
        r = row('uni', f'{host}/{ref}', title, u['name'], u['city'] + ' (UK)', link, iso(item.findtext('pubDate')), salary_from_text(desc), 'University', desc)
        if r:
            yield r


ACUK = 'https://www.jobs.ac.uk'
ACUK_QUERIES = ['research software engineer', 'research software developer', 'realtime software developer', 'virtual reality',
                'augmented reality', 'immersive', 'unity developer', 'game developer', 'games technology', 'computer graphics',
                'visualisation developer', 'simulation software', 'digital twin', 'creative technologist']
ACUK_UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
ACUK_PAGE = 25
# Academic posts and leadership roles rather than the developer roles this source is for.
ACUK_SKIP_TITLE = re.compile(r'\b(lecturer|professor|ph\.?d|studentships?|technician|teaching fellow|head|director)\b|(?<!post-)(?<!post )\bdoctoral\b', re.I)
# UK universities' overseas campuses and partner institutions advertise here too.
ACUK_OVERSEAS = re.compile(r'\b(bahrain|manama|dubai|abu dhabi|sharjah|united arab emirates|uae|qatar|doha|saudi|riyadh|jeddah|oman|muscat|'
                           r'kuwait|egypt|cairo|china|beijing|shanghai|ningbo|suzhou|taicang|zhejiang|shenzhen|guangzhou|hong kong|macau|'
                           r'malaysia|kuala lumpur|selangor|semenyih|singapore|kazakhstan|astana|almaty|uzbekistan|tashkent|mauritius|'
                           r'sri lanka|vietnam|greece|cyprus|munster|dublin|cork|galway|limerick|(?<!northern )ireland)\b', re.I)


def _acuk_text(fragment):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', fragment or ''))).strip()


def acuk_date(text, ref, after=False):
    """'03 Dec' to an ISO date. Posted dates fall on or before ref (today); closing dates on or after ref (the posted date)."""
    m = re.match(r'\s*(\d{1,2})\s+([A-Za-z]{3})', text or '')
    if not m:
        return ''
    try:
        d = datetime.strptime(f'{m.group(1)} {m.group(2).title()} {ref.year}', '%d %b %Y').date()
    except ValueError:
        return ''
    if after and d < ref:
        d = d.replace(year=d.year + 1)
    elif not after and d > ref:
        d = d.replace(year=d.year - 1)
    return d.isoformat()


def acuk_cards(page, today):
    """Result cards on one search page, and whether the page says there are no results."""
    cards = []
    for block in re.split(r'(?=<div class="j-search-result__result[ "])', page)[1:]:
        aid = re.search(r'data-advert-id="(\d+)"', block)
        link = re.search(r'<a href="(/job/[^"]+)"[^>]*>(.*?)</a>', block, re.S)
        if not (aid and link):
            continue
        field = lambda rx: (lambda m: _acuk_text(m.group(1)) if m else '')(re.search(rx, block, re.S))
        posted = acuk_date(field(r'Date Placed:\s*</strong>(.*?)</div>'), today)
        closes = field(r'j-search-result__date--blue[^>]*>(.*?)</span>')
        cards.append(dict(advert_id=aid.group(1), url=ACUK + link.group(1), title=_acuk_text(link.group(2)),
                          employer=field(r'j-search-result__employer">\s*<b>(.*?)</b>'),
                          department=field(r'j-search-result__department">(.*?)</div>'),
                          location=field(r'<div>\s*Location:(.*?)</div>'),
                          salary=field(r'Salary:\s*</strong>(.*?)</div>'),
                          posted=posted, closes=acuk_date(closes, date.fromisoformat(posted) if posted else today, after=True)))
    return cards, not cards and 'No Results' in page


def acuk_rows(cards):
    rows = []
    for c in cards:
        place = re.sub(r'northern ireland', '', c['location'], flags=re.I)
        if ACUK_SKIP_TITLE.search(c['title']) or ACUK_OVERSEAS.search(place) or NON_UK.search(place):
            continue
        r = row('acuk', c['advert_id'], c['title'], c['employer'], f"{c['location']} (UK)", c['url'], c['posted'],
                salary_from_text(f"Salary: {c['salary']}"), 'jobs.ac.uk', f"{c['department']}. Salary: {c['salary']}")
        if r:
            r['id'] = f"jobs.ac.uk/{c['advert_id']}"
            r['expires'] = c['closes']
            rows.append(r)
    return rows


def run_acuk(pages=2, today=None):
    """jobs.ac.uk has no feed, so read its server-rendered search pages. Returns (jobs, calls, queries whose page didn't parse)."""
    today = today or NOW.date()
    jobs, seen, calls, broken = [], set(), 0, []
    for q in ACUK_QUERIES:
        for page in range(pages):
            if calls:
                time.sleep(random.uniform(1, 2))
            qs = urllib.parse.urlencode({'keywords': q, 'startIndex': 1 + page * ACUK_PAGE})
            body = fetch(f'{ACUK}/search/?{qs}', accept='text/html', headers={'User-Agent': ACUK_UA})
            calls += 1
            cards, empty = acuk_cards(body, today)
            if not cards and not empty:
                broken.append(q)
                break
            fresh = [c for c in cards if c['advert_id'] not in seen]
            seen.update(c['advert_id'] for c in cards)
            jobs += acuk_rows(fresh)
            if len(cards) < ACUK_PAGE:
                break
    return jobs, calls, broken


def run_feeds():
    """Sources that need no key: NHS Jobs and university job feeds. Returns (jobs, status rows, failed names)."""
    jobs, rows, failed = [], [], set()
    try:
        found, calls = run_nhs()
        jobs += found
        rows.append(dict(name='NHS Jobs', status='ok', roles=len(found), calls=calls))
        log(f'NHS Jobs: {len(found)} matching roles from {calls} searches')
    except Exception as e:
        failed.add('NHS Jobs')
        rows.append(dict(name='NHS Jobs', status=f'error: {scrub(e)[:80]}', roles=0))
        log(f'NHS Jobs: failed ({scrub(e)})')
    found, bad = [], []
    for u in UNIVERSITIES:
        try:
            found += list(uni_feed(u))
        except Exception as e:
            bad.append(u['name'])
            log(f"{u['name']}: feed failed ({scrub(e)})")
        time.sleep(random.uniform(0.5, 1.5))
    jobs += found
    rows.append(dict(name='Universities', status='ok' if len(bad) < len(UNIVERSITIES) else 'error: every feed failed', roles=len(found), feeds=len(UNIVERSITIES), failed=bad))
    log(f'Universities: {len(found)} matching roles from {len(UNIVERSITIES) - len(bad)} of {len(UNIVERSITIES)} feeds')
    if len(bad) == len(UNIVERSITIES):
        failed.add('Universities')
    try:
        found, calls, broken = run_acuk()
        jobs += found
        if broken:
            log(f'jobs.ac.uk: parse failure, no result cards on the page for {len(broken)} of {len(ACUK_QUERIES)} searches ({", ".join(broken)})')
        status = 'ok' if not broken else f'error: parse failure on {len(broken)} of {len(ACUK_QUERIES)} searches'
        rows.append(dict(name='jobs.ac.uk', status=status, roles=len(found), calls=calls))
        log(f'jobs.ac.uk: {len(found)} matching roles from {len(ACUK_QUERIES)} searches')
        if not found and broken:
            failed.add('jobs.ac.uk')
    except Exception as e:
        failed.add('jobs.ac.uk')
        rows.append(dict(name='jobs.ac.uk', status=f'error: {scrub(e)[:80]}', roles=0))
        log(f'jobs.ac.uk: failed ({scrub(e)})')
    return jobs, rows, failed


def run_portals(reed_auth):
    """Job-board APIs. Returns (jobs, portal status rows, names of portals that failed)."""
    jobs, portals, failed = [], [], set()
    if not reed_auth:
        log('Reed: no API key set, skipped')
        return jobs, [dict(name='Reed', status='skipped (no key)', roles=0)], failed
    try:
        found, calls = run_reed(reed_auth)
        jobs += found
        portals.append(dict(name='Reed', status='ok', roles=len(found), calls=calls))
        log(f'Reed: {len(found)} matching roles from {calls} searches')
    except Exception as e:
        failed.add('Reed')
        portals.append(dict(name='Reed', status=f'error: {scrub(e)[:80]}', roles=0))
        log(f'Reed: failed ({scrub(e)})')
    return jobs, portals, failed


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    prev = {j['id']: j for j in json.loads((DATA / 'jobs.json').read_text())} if (DATA / 'jobs.json').exists() else {}

    jobs, board_status = run_boards()
    found, portals, failed_sites = run_portals(os.environ.get('REED_API_KEY'))
    jobs += found
    found, feed_rows, feed_failed = run_feeds()
    jobs += found
    portals += feed_rows
    failed_sites |= feed_failed

    register_meta, register = {}, {}
    try:
        register_meta, register = load_register()
    except Exception as e:
        log(f'Register: failed ({scrub(e)}); sponsor flags keep their previous values')

    # dedupe: same id, then one role per employer + title (copies posted per town are merged; boards win over Reed)
    by_id = {}
    for j in jobs:
        if is_open(j, TODAY):
            by_id.setdefault(j['id'], j)
    merged = merge_copies(list(by_id.values()))
    out = {j['id']: j for j in merged}
    absorbed = {a for j in merged for a in j.get('also', [])}
    log(f'Merged {len(by_id) - len(merged)} copies of the same role posted in several places')

    failed_employers = {s['employer'] for s in board_status if s['status'] != 'ok'}
    grace = (NOW - timedelta(days=GRACE_DAYS)).date().isoformat()
    for j in prev.values():
        lost = j['employer'] in failed_employers or j['site'] in failed_sites
        if lost and j['id'] not in out and j['id'] not in absorbed and is_open(j, TODAY) and j.get('last_seen', TODAY) >= grace:
            out[j['id']] = j

    live = {x['id'] for x in jobs if is_open(x, TODAY)}
    final = []
    for j in out.values():
        old = prev.get(j['id'], {})
        j['first_seen'] = old.get('first_seen', TODAY)
        j.setdefault('last_seen', TODAY)
        if j['id'] in live:
            j['last_seen'] = TODAY
        if register:
            routes = register.get(norm_name(j['employer']), [])
            j['sponsor'] = ' + '.join(routes)
        else:
            j['sponsor'] = old.get('sponsor', '')
        if j['last_seen'] >= grace:
            final.append(j)
    final.sort(key=lambda j: (j['posted'] or j['first_seen']), reverse=True)

    (DATA / 'jobs.json').write_text(json.dumps([public(j) for j in final], ensure_ascii=False, separators=(',', ':')))
    try:
        n = fingerprints.update(DATA, [(j['id'], fingerprints.job_text(j['title'], j['family'], j.get('_text', ''))) for j in final])
        fp_status = 'ok'
        log(f'Fingerprinted {n} new roles')
    except Exception as e:
        fp_status = f'failed: {type(e).__name__}'
        log(f'Fingerprints {fp_status}')
    meta = dict(updated=NOW.isoformat(timespec='minutes'), roles=len(final),
                sponsor_roles=sum(bool(j['sponsor']) for j in final),
                boards=dict(total=len(BOARDS), ok=sum(s['status'] == 'ok' for s in board_status),
                            failed=sorted({s['employer'] for s in board_status if s['status'] != 'ok'})),
                portals=portals, register=register_meta, taxonomy_version=TAX['meta']['version'], fingerprints=fp_status)
    (DATA / 'meta.json').write_text(json.dumps(meta, indent=1))
    log(f'Wrote {len(final)} roles ({meta["sponsor_roles"]} at licensed sponsors)')


if __name__ == '__main__':
    main()
