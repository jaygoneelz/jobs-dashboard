"""Scrape UK roles from the ATS boards of UK Scale-up visa sponsors.

Usage: python3 scrape.py            (writes jobs.csv and sources.csv)
Batches of 10 sources, 5-10 s random delay between requests, errors skipped.
"""
import base64, csv, html, json, os, urllib.parse, random, re, sys, time, urllib.request, urllib.error
from datetime import datetime, timezone, timedelta

UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/131.0 Safari/537.36'

# (employer as on register, ATS, slug/url, careers page, sector)
SOURCES = [
    ('Revolut Ltd', 'Custom', 'live', 'https://www.revolut.com/careers/', 'Fintech'),
    ('Hyperexponential Ltd', 'Ashby', 'hyperexponential', 'https://www.hyperexponential.com/careers', 'Insurtech'),
    ('Plentific', 'Ashby', 'plentific', 'https://www.plentific.com/careers/', 'Proptech'),
    ('Chattermill Analytics Limited', 'Ashby', 'chattermill', 'https://chattermill.com/careers', 'AI / Analytics'),
    ('Wheely Technologies Ltd', 'Greenhouse', 'wheely', 'https://wheely.com/en/careers/open-roles', 'Mobility tech'),
    ('Hover, Inc Ltd', 'Greenhouse', 'hover', 'https://hover.to/careers/', '3D / Computer vision'),
    ('Veramed Limited', 'Greenhouse', 'veramed', 'https://veramed.com/careers/', 'Clinical data / Biostatistics'),
    ('Refeyn Limited', 'Greenhouse', 'refeyn', 'https://refeyn.com/careers', 'Scientific instruments'),
    ('Gymshark Ltd', 'Greenhouse', 'gymshark', 'https://www.gymshark.com/pages/careers', 'Ecommerce / Retail tech'),
    ('Sixfold Bioscience Limited', 'Greenhouse', 'sixfold', 'https://www.sixfold.bio/', 'Biotech'),
    ('Techary Limited', 'Greenhouse', 'techary', 'https://www.techary.com/careers/', 'IT services'),
    ('Godesic Limited T/A Cutover', 'Greenhouse', 'cutover', 'https://cutover.com/careers', 'SaaS'),
    ('Clear Junction Limited', 'Workable', 'clearjunction', 'https://clearjunction.com', 'Fintech'),
    ('Ember Core Ltd', 'Recruitee', 'ember', 'https://www.ember.to/careers/', 'Mobility tech'),
    ('Community Fibre Limited', 'Teamtailor', 'https://communityfibre.teamtailor.com/jobs.rss', 'https://communityfibre.co.uk/careers', 'Telecoms'),
    ('Breathe Battery Technologies Limited', 'Teamtailor', 'https://breathebatterytechnologies.teamtailor.com/jobs.rss', 'https://breathebatteries.com/careers', 'Battery software'),
    ('Revalue Nature Ltd', 'Teamtailor', 'https://revalue.teamtailor.com/jobs.rss', 'https://www.revalue.earth/', 'Climate tech'),
    ('Sano Genetics Limited', 'Teamtailor', 'https://careers.sanogenetics.com/jobs.rss', 'https://careers.sanogenetics.com/', 'Health tech'),
    ('Sharegain Ltd', 'Teamtailor', 'https://careers.sharegain.com/jobs.rss', 'https://careers.sharegain.com/', 'Fintech'),
    ('Vivacity Labs Limited', 'Pinpoint', 'vivacitylabs', 'https://vivacitylabs.com/', 'AI / Transport'),
    ('4site Consulting Limited', 'SmartRecruiters', '4siteconsulting', 'https://4siteconsulting.co.uk/job-openings', 'IT consulting'),
    ('Social Promotions Limited (T/A Popsa)', 'Custom', 'https://popsa.com/en-gb/careers/', 'https://popsa.com/en-gb/careers/', 'Consumer app'),
    ('TYTN Ltd', 'Custom', 'https://doubleword.ai/careers/', 'https://doubleword.ai/careers/', 'AI infrastructure'),
    ('Garrison Technology Ltd', 'Workday', 'https://evergreenix.wd1.myworkdayjobs.com|evergreenix|external-careers2', 'https://www.everfox.com/about/careers/', 'Cybersecurity'),
    ('Cognitive Credit Limited', 'Factorial', 'https://cognitive-credit.factorial.com/', 'https://cognitive-credit.factorial.com/', 'Fintech data'),
]

UK = re.compile(r'\b(united kingdom|uk|england|scotland|wales|northern ireland|london|manchester|edinburgh|glasgow|birmingham|bristol|leeds|cambridge|oxford|solihull|brighton|newcastle|liverpool|cardiff|belfast|warwick|reading|guildford|dundee|aberdeen|sheffield|nottingham|leicester|coventry|milton keynes|gb|great britain)\b', re.I)

VOCAB = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'docs', 'skills.json')))

def _pattern(term):
    return re.compile(r'(?<![a-z0-9+#])' + re.escape(term.lower()) + r'(?![a-z0-9+#])')

FAMILY_PATTERNS = [(fam, len(t), _pattern(t)) for fam, terms in VOCAB['families'].items() for t in terms]
SKILL_PATTERNS = [(skill, _pattern(a)) for skill, aliases in VOCAB['skills'].items() for a in aliases]
JUNIOR = re.compile(r'\b(graduate|grad|junior|jr\.?|entry[- ]level|intern|internship|trainee|apprentice|associate|early careers?)\b', re.I)
SENIOR = re.compile(r'\b(senior|sr\.?|staff|principal|lead|head|director|vp|chief|manager)\b', re.I)

def fetch(url, accept='application/json', tries=3, data=None, content_type=None):
    headers = {'User-Agent': UA, 'Accept': accept}
    if content_type:
        headers['Content-Type'] = content_type
    req = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode('utf-8', 'ignore')
    except urllib.error.HTTPError as e:
        if e.code == 429 and tries > 1:
            wait = int(e.headers.get('Retry-After') or 0) or (30 if tries == 3 else 90)
            time.sleep(min(wait, 120))
            return fetch(url, accept, tries - 1, data, content_type)
        raise

KNOWN_ROWS = {}

def strip(h):
    t = html.unescape(re.sub(r'<[^>]+>', ' ', html.unescape(h or '')))
    return re.sub(r'\s+', ' ', t).strip()

def salary_from(text):
    for m in re.finditer(r'£\s?\d[\d,]*(?:\.\d+)?\s?[kK]?(?:\s?(?:-|–|to)\s?£?\s?\d[\d,]*(?:\.\d+)?\s?[kK]?)?(?:\s?(?:per|/|a)\s?(?:year|annum|hour|day|yr|hr))?', text or ''):
        v = m.group(0)
        first = re.search(r'\d[\d,]*(?:\.\d+)?', v).group(0).replace(',', '')
        num = float(first) * (1000 if re.search(r'^\S*\d\s?[kK]', v.replace('£', '').strip()) else 1)
        ctx = (text[max(0, m.start() - 80):m.start()]).lower()
        hourly = re.search(r'hour|hr', v.lower())
        if (num >= 18000 or (hourly and num >= 10)) and not re.search(r'budget|allowance|stipend|bonus|referral|learning|credit|voucher|pension', ctx):
            return v.strip()
    return ''

def _unused_salary(text):
    m = re.search(r'£\s?\d[\d,]*(?:\.\d+)?\s?[kK]?(?:\s?(?:-|–|to)\s?£?\s?\d[\d,]*(?:\.\d+)?\s?[kK]?)?(?:\s?(?:per|/|a)\s?(?:year|annum|hour|day|yr|hr))?', text or '')
    return m.group(0).strip() if m else ''

def permit_signal(text):
    t = (text or '').lower()
    if re.search(r"(unable|not able|cannot|can't|do not|don't|won't|will not|no longer)\s+(to\s+)?(offer|provide|support)?\s*(visa\s+)?sponsor", t) or 'without sponsorship' in t or 'without the need for sponsorship' in t or 'no visa sponsorship' in t:
        return 'No sponsorship stated'
    if re.search(r'(we sponsor|visa sponsorship|sponsorship (is )?available|can sponsor|will sponsor|sponsor (your|a) visa|skilled worker visa|relocation and visa)', t):
        return 'Sponsorship mentioned'
    if re.search(r'right to work|authori[sz]ation to work|eligible to work', t):
        return 'Right-to-work required'
    return 'Licensed sponsor (not stated in ad)'

def classify(title, text):
    tl = title.lower()
    best = max(((n, fam) for fam, n, p in FAMILY_PATTERNS if p.search(tl)), default=(0, 'Other'))
    full = tl + ' ' + strip(text).lower()
    skills = sorted({skill for skill, p in SKILL_PATTERNS if p.search(full)})
    if JUNIOR.search(title):
        sen = 'Intern' if re.search(r'intern', title, re.I) else 'Graduate / Junior'
    elif SENIOR.search(title):
        sen = 'Senior / Lead'
    else:
        sen = 'Mid'
    return best[1], skills, sen

def norm_date(s):
    if not s:
        return ''
    try:
        if isinstance(s, (int, float)):
            return datetime.fromtimestamp(s / 1000, timezone.utc).date().isoformat()
        for fmt in ('%a, %d %b %Y %H:%M:%S %z',):
            try:
                return datetime.strptime(s, fmt).date().isoformat()
            except ValueError:
                pass
        return s[:10]
    except Exception:
        return ''

def job(emp, ats, jid, title, city, url, date, text, salary=''):
    family, skills, sen = classify(title, text)
    plain = strip(text)
    return {'Job ID': f'{ats}:{jid}', 'Title': title.strip(), 'Employer': emp, 'City': city, 'Salary (GBP)': salary or salary_from(plain),
            'Date Posted': date, 'Apply URL': url, 'JD Snippet': plain[:280], 'Family': family, 'Skills': skills,
            'Seniority': sen, 'Permit Signal': permit_signal(plain), 'ATS': ats}

def s_greenhouse(emp, slug):
    d = json.loads(fetch(f'https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true'))
    out = []
    for j in d['jobs']:
        loc = (j.get('location') or {}).get('name', '')
        if UK.search(loc):
            out.append(job(emp, 'Greenhouse', j['id'], j['title'], loc, j['absolute_url'], norm_date(j.get('first_published') or j.get('updated_at')), j.get('content', '')))
    return out

def s_ashby(emp, slug):
    d = json.loads(fetch(f'https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true'))
    out = []
    for j in d['jobs']:
        locs = [j.get('location', '')] + [s.get('location', '') for s in j.get('secondaryLocations', [])]
        addr = json.dumps(j.get('address') or {})
        if UK.search(' '.join(locs) + ' ' + addr):
            sal = (j.get('compensation') or {}).get('compensationTierSummary') or ''
            sal = sal if '£' in sal else ''
            out.append(job(emp, 'Ashby', j['id'], j['title'], j.get('location', ''), j['jobUrl'], norm_date(j.get('publishedAt')), j.get('descriptionHtml', ''), sal))
    return out

def s_workable(emp, slug):
    d = json.loads(fetch(f'https://apply.workable.com/api/v1/widget/accounts/{slug}?details=true'))
    out = []
    for j in d.get('jobs', []):
        loc = ' '.join(filter(None, [j.get('city'), j.get('state'), j.get('country')]))
        if UK.search(loc):
            out.append(job(emp, 'Workable', j['shortcode'], j['title'], j.get('city', ''), j['url'], norm_date(j.get('published_on')), j.get('description', '')))
    return out

def s_recruitee(emp, slug):
    d = json.loads(fetch(f'https://{slug}.recruitee.com/api/offers/'))
    out = []
    for j in d['offers']:
        loc = ' '.join([j.get('location', ''), j.get('city', ''), j.get('country', '')])
        if UK.search(loc):
            sal = ''
            s = j.get('salary') or {}
            if s.get('min') and (s.get('currency') == 'GBP'):
                sal = f"£{int(float(s['min'])):,} - £{int(float(s.get('max') or s['min'])):,} per {s.get('period', 'year')}"
            out.append(job(emp, 'Recruitee', j['id'], j['title'], j.get('city', ''), j['careers_url'], norm_date(j.get('published_at')), (j.get('description') or '') + (j.get('requirements') or ''), sal))
    return out

def s_teamtailor(emp, url):
    t = fetch(url, 'application/rss+xml')
    out = []
    for it in re.findall(r'<item>(.*?)</item>', t, re.S):
        g = lambda tag: (re.search(rf'<{tag}>(.*?)</{tag}>', it, re.S) or [None, ''])[1]
        locs = ' '.join(re.findall(r'<tt:(?:name|city|country)>(.*?)</tt:', it))
        title = html.unescape(g('title'))
        if 'talent community' in title.lower() or 'open application' in title.lower():
            continue
        if UK.search(locs) or (not locs and True):
            city = (re.search(r'<tt:city>(.*?)</tt:city>', it) or [None, ''])[1] or (re.search(r'<tt:name>(.*?)</tt:name>', it) or [None, ''])[1]
            out.append(job(emp, 'Teamtailor', g('guid'), title, city, g('link'), norm_date(g('pubDate')), g('description')))
    return out

def s_pinpoint(emp, slug):
    d = json.loads(fetch(f'https://{slug}.pinpointhq.com/postings.json'))
    out = []
    for j in d['data']:
        loc = j.get('location') or {}
        locs = ' '.join(str(v) for v in loc.values() if v)
        if UK.search(locs):
            sal = j.get('compensation') if j.get('compensation_currency') == 'GBP' and j.get('compensation_visible') else ''
            text = ' '.join(str(j.get(k) or '') for k in ('description', 'key_responsibilities', 'skills_knowledge_expertise'))
            out.append(job(emp, 'Pinpoint', j['id'], j['title'], loc.get('city') or loc.get('name', ''), j['url'], '', text, sal))
    return out

def s_smartrecruiters(emp, slug):
    d = json.loads(fetch(f'https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100'))
    out = []
    for j in d.get('content', []):
        loc = j.get('location') or {}
        if UK.search(' '.join(str(v) for v in loc.values())):
            time.sleep(random.uniform(5, 10))
            try:
                det = json.loads(fetch(f"https://api.smartrecruiters.com/v1/companies/{slug}/postings/{j['id']}"))
                secs = det.get('jobAd', {}).get('sections', {})
                text = ' '.join((secs.get(k) or {}).get('text', '') for k in ('jobDescription', 'qualifications', 'additionalInformation'))
            except Exception:
                text = ''
            out.append(job(emp, 'SmartRecruiters', j['id'], j['name'], loc.get('city', ''), f"https://jobs.smartrecruiters.com/{slug}/{j['id']}", norm_date(j.get('releasedDate')), text))
    return out

def revolut_positions():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=['--no-sandbox'], executable_path=os.environ.get('CHROME_PATH') or None)
        pg = b.new_page(user_agent=UA, locale='en-GB')
        pg.goto('https://www.revolut.com/careers/?city=London', wait_until='domcontentloaded', timeout=90000)
        raw = pg.evaluate("document.getElementById('__NEXT_DATA__')?.textContent || ''")
        b.close()
    positions = json.loads(raw)['props']['pageProps']['positions']
    rows = []
    for x in positions:
        uk = [l['name'] for l in x['locations'] if re.search(r'united kingdom|london|\buk\b', (l.get('country') or '') + ' ' + l['name'], re.I)]
        if uk:
            rows.append([x['id'], x['text'], x.get('team', ''), '/'.join(uk)])
    if not rows:
        raise RuntimeError('no Revolut UK positions parsed')
    return rows

def s_revolut(emp, _):
    out = []
    for jid, title, team, loc in revolut_positions():
        slug = re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')
        city = 'London' if 'London' in loc else 'UK - Remote'
        j = job(emp, 'Revolut', jid, title, city, f'https://www.revolut.com/careers/position/{slug}-{jid}/', '', f'Team: {team}. Location: {loc}.')
        j['JD Snippet'] = f'{team} team, {loc}. Full description on the Revolut careers page.'
        if team == 'Product & Design' and j['Family'] == 'Other':
            j['Family'] = 'Design & UX'
        out.append(j)
    return out

def s_popsa(emp, url):
    t = fetch(url, 'text/html')
    out = []
    for path in sorted(set(re.findall(r'href="(/en-gb/careers/[a-z0-9-]+/)"', t))):
        title = path.strip('/').split('/')[-1].replace('-', ' ').title().replace('Ai', 'AI')
        out.append(job(emp, 'Custom', path.strip('/').split('/')[-1], title, 'London', 'https://popsa.com' + path, '', 'Popsa photo-book app, London. Speculative / open role.'))
    return out

def s_doubleword(emp, url):
    t = fetch(url, 'text/html')
    out = []
    for path in sorted(set(re.findall(r'href="(/careers/[a-z0-9-]+/?)"', t))):
        slug = path.strip('/').split('/')[-1]
        m = re.search(r'href="' + re.escape(path) + r'"[^>]*>(.*?)</a>', t, re.S)
        title = strip(m.group(1))[:90] if m else slug.replace('-', ' ').title()
        out.append(job(emp, 'Custom', slug, title, 'London (Farringdon)', 'https://doubleword.ai' + path, '', 'Doubleword (TYTN Ltd), LLM inference platform. London, Farringdon office 2-3 days a week.'))
    return out

def _posted_days(text):
    t = (text or '').lower()
    if 'today' in t:
        return 0
    if 'yesterday' in t:
        return 1
    m = re.search(r'(\d+)\+?\s*days?', t)
    return int(m.group(1)) if m else None

def s_workday(emp, ref):
    host, tenant, site = ref.split('|')
    api = f'{host}/wday/cxs/{tenant}/{site}'
    out, offset = [], 0
    while True:
        d = json.loads(fetch(f'{api}/jobs', data=json.dumps({'appliedFacets': {}, 'limit': 20, 'offset': offset, 'searchText': ''}).encode(),
                             content_type='application/json'))
        posts = d.get('jobPostings', [])
        for j in posts:
            loc = j.get('locationsText', '')
            if not UK.search(loc.replace('_', ' ')):
                continue
            jid = j['externalPath'].rsplit('_', 1)[-1]
            known = KNOWN_ROWS.get(f'Workday:{jid}')
            if known:
                out.append({k: v for k, v in known.items() if k not in ('Stale', 'Last Seen', 'First Seen', 'City Group', 'Source', 'Sector')})
                continue
            time.sleep(random.uniform(5, 10))
            try:
                det = json.loads(fetch(api + j['externalPath'])).get('jobPostingInfo', {})
            except Exception:
                det = {}
            days = _posted_days(j.get('postedOn'))
            date = (datetime.now(timezone.utc).date() - timedelta(days=days)).isoformat() if days is not None else ''
            city = re.sub(r'^UK\s*-\s*', '', loc).strip() or 'UK'
            out.append(job(emp, 'Workday', jid, j['title'], city,
                           f"{host}/{site}{j['externalPath']}", date, det.get('jobDescription', '')))
        offset += len(posts)
        if not posts or offset >= d.get('total', 0):
            break
        time.sleep(random.uniform(5, 10))
    return out

def s_factorial(emp, url):
    t = fetch(url, 'text/html')
    out = []
    for m in re.finditer(r"data-job-postings-url='([^']+)'\s+data-location-key='([^']*)'.*?factorial__headingFontFamily\">([^<]+)<", t, re.S):
        link, loc, title = m.group(1), m.group(2), html.unescape(m.group(3)).strip()
        city = loc.split(':', 1)[-1].title() if loc.startswith('city:') else ('Remote (UK)' if loc == 'remote' else loc)
        if loc.startswith('city:') and not UK.search(city):
            continue
        out.append(job(emp, 'Factorial', link.rstrip('/').rsplit('-', 1)[-1], title, city, link, '', ''))
    return out

# Job portals with official APIs, searched by sponsor name. Keys come from env vars.

def clean_name(name):
    m = re.search(r'\bt/a\s+(.+?)\)?$', name, re.I) or re.search(r'\(([^)]+)\)', name)
    n = m.group(1) if m else name
    n = re.sub(r'\b(ltd|limited|llp|plc|inc|uk|holdings|group|services|private)\b\.?', '', n, flags=re.I)
    return re.sub(r'[^\w&\' ]', ' ', n).strip(' ,.')

STOP_WORDS = {'ltd', 'limited', 'llp', 'plc', 'inc', 'uk', 'holdings', 'group', 'services', 'private', 'the', 'company', 'co'}

def _norm(s):
    return ''.join(_tokens(s))

def _tokens(name):
    return [w for w in re.findall(r'[a-z0-9&]+', (name or '').lower()) if w not in STOP_WORDS]

def employer_matches(found, sponsor):
    f, s = _tokens(found), _tokens(clean_name(sponsor))
    if not f or not s:
        return False
    return f == s if len(s) == 1 else f[:len(s)] == s

def adzuna_jobs(sponsor, app_id, app_key):
    q = urllib.parse.urlencode({'app_id': app_id, 'app_key': app_key, 'what': clean_name(sponsor), 'results_per_page': 50, 'content-type': 'application/json'})
    d = json.loads(fetch(f'https://api.adzuna.com/v1/api/jobs/gb/search/1?{q}'))
    out = []
    for j in d.get('results', []):
        if not employer_matches((j.get('company') or {}).get('display_name'), sponsor):
            continue
        sal = ''
        if j.get('salary_min') and not int(j.get('salary_is_predicted', 0) or 0):
            lo, hi = int(j['salary_min']), int(j.get('salary_max') or j['salary_min'])
            sal = f'£{lo:,}' + (f' - £{hi:,}' if hi != lo else '')
        city = (j.get('location') or {}).get('display_name', '')
        r = job(sponsor, 'Adzuna', j['id'], j.get('title', ''), city, j.get('redirect_url', ''), (j.get('created') or '')[:10], j.get('description', ''), sal)
        out.append(r)
    return out

def reed_jobs(sponsor, key):
    q = urllib.parse.urlencode({'keywords': clean_name(sponsor), 'resultsToTake': 100})
    req = urllib.request.Request(f'https://www.reed.co.uk/api/1.0/search?{q}', headers={
        'User-Agent': UA, 'Accept': 'application/json',
        'Authorization': 'Basic ' + base64.b64encode(f'{key}:'.encode()).decode()})
    with urllib.request.urlopen(req, timeout=30) as resp:
        d = json.loads(resp.read())
    out = []
    for j in d.get('results', []):
        if not employer_matches(j.get('employerName'), sponsor):
            continue
        lo, hi = j.get('minimumSalary'), j.get('maximumSalary')
        sal = (f'£{int(lo):,}' + (f' - £{int(hi):,}' if hi and hi != lo else '')) if lo else ''
        date = ''
        if j.get('date'):
            try:
                date = datetime.strptime(j['date'], '%d/%m/%Y').date().isoformat()
            except ValueError:
                pass
        url = j.get('jobUrl') or f"https://www.reed.co.uk/jobs/{j.get('jobId')}"
        out.append(job(sponsor, 'Reed', j.get('jobId'), j.get('jobTitle', ''), j.get('locationName', ''), url, date, j.get('jobDescription', ''), sal))
    return out

def portal_run(sponsors, skip=()):
    """Search Reed and Adzuna for each sponsor. Returns (jobs, status). Portals without keys are skipped."""
    keys = {'Adzuna': (os.environ.get('ADZUNA_APP_ID'), os.environ.get('ADZUNA_APP_KEY')), 'Reed': os.environ.get('REED_API_KEY')}
    enabled = [p for p in ('Reed', 'Adzuna') if (all(keys[p]) if p == 'Adzuna' else keys[p])]
    jobs, status = [], []
    if not enabled:
        print('Portals: no API keys set, skipping Reed and Adzuna', flush=True)
        return jobs, status
    names = [s for s in sponsors if s not in skip]
    for b in range(0, len(names), 10):
        print(f'Portal batch {b // 10 + 1}: {len(names[b:b + 10])} sponsors', flush=True)
        for sponsor in names[b:b + 10]:
            for p in enabled:
                try:
                    found = reed_jobs(sponsor, keys['Reed']) if p == 'Reed' else adzuna_jobs(sponsor, *keys['Adzuna'])
                    jobs += found
                    status.append({'Employer': sponsor, 'Portal': p, 'UK jobs': len(found), 'Status': 'ok'})
                    if found:
                        print(f'  {sponsor} via {p}: {len(found)}', flush=True)
                except Exception as e:
                    status.append({'Employer': sponsor, 'Portal': p, 'UK jobs': 0, 'Status': f'error: {str(e)[:80]}'})
                time.sleep(random.uniform(1.5, 3))
    return jobs, status

HANDLERS = {'Workday': s_workday, 'Factorial': s_factorial, 'Greenhouse': s_greenhouse, 'Ashby': s_ashby, 'Workable': s_workable, 'Recruitee': s_recruitee, 'Teamtailor': s_teamtailor,
            'Pinpoint': s_pinpoint, 'SmartRecruiters': s_smartrecruiters}

def run():
    jobs, status = {}, []
    for b in range(0, len(SOURCES), 10):
        batch = SOURCES[b:b + 10]
        print(f'Batch {b // 10 + 1}: {len(batch)} sources', flush=True)
        for emp, ats, ref, careers, sector in batch:
            try:
                if emp.startswith('Revolut'):
                    found = s_revolut(emp, ref)
                elif 'popsa' in ref:
                    found = s_popsa(emp, ref)
                elif 'doubleword' in ref:
                    found = s_doubleword(emp, ref)
                else:
                    found = HANDLERS[ats](emp, ref)
                for j in found:
                    j['Sector'] = sector
                    jobs.setdefault(j['Job ID'], j)
                status.append({'Employer': emp, 'ATS': ats, 'Careers URL': careers, 'Sector': sector, 'UK jobs': len(found), 'Status': 'ok'})
                print(f'  {emp}: {len(found)} UK', flush=True)
            except Exception as e:
                status.append({'Employer': emp, 'ATS': ats, 'Careers URL': careers, 'Sector': sector, 'UK jobs': 0, 'Status': f'error: {str(e)[:80]}'})
                print(f'  {emp}: skipped ({e})', flush=True)
            time.sleep(random.uniform(5, 10))
    return list(jobs.values()), status

