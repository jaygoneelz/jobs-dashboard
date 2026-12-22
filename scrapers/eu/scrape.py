"""Fetch roles in Germany, Ireland, Finland, the Netherlands, Denmark and Gibraltar from public ATS job boards.

Only public JSON/XML/RSS endpoints that the boards publish for their own careers pages are used.
Sources come from sources.csv. 3-6 s random delay between boards, errors skipped.
"""
import csv, html, json, os, random, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scrub import scrub
import jobs_ac_uk as acuk

HERE = Path(__file__).resolve().parent
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36'

COUNTRY_TERMS = {
    'Germany': 'germany|deutschland|berlin|munich|münchen|muenchen|hamburg|cologne|köln|koeln|frankfurt|stuttgart|düsseldorf|duesseldorf|leipzig|dresden|karlsruhe|bremen|hanover|hannover|nuremberg|nürnberg|nuernberg|mainz|bonn|essen|dortmund|aachen|münster|muenster|freiburg|heidelberg|mannheim|potsdam|ismaning|burglengenfeld|regensburg|kiel|bochum|darmstadt',
    'Netherlands': 'netherlands|nederland|holland|amsterdam|rotterdam|utrecht|the hague|den haag|eindhoven|delft|leiden|haarlem|groningen|amersfoort|hilversum|breda|nijmegen|enschede|tilburg|zwolle|arnhem|almere|hoofddorp|schiphol|amstelveen|diemen',
    'Ireland': '(?<!northern )ireland|éire|dublin|cork|galway|limerick|waterford|kilkenny|athlone|sligo|dundalk|maynooth',
    'Finland': 'finland|suomi|helsinki|espoo|tampere|oulu|turku|vantaa|jyväskylä|jyvaskyla|kuopio|lahti|joensuu',
    'Gibraltar': 'gibraltar',
    'Denmark': 'denmark|danmark|copenhagen|københavn|kobenhavn|aarhus|århus|odense|aalborg|lyngby|frederiksberg',
}
COUNTRY_RE = {c: re.compile(r'(?<![a-zà-ÿ])(' + t + r')(?![a-zà-ÿ])', re.I) for c, t in COUNTRY_TERMS.items()}
CODES = {'de': 'Germany', 'nl': 'Netherlands', 'ie': 'Ireland', 'fi': 'Finland', 'gi': 'Gibraltar', 'dk': 'Denmark'}
CODE_OF = {v: k for k, v in CODES.items()}

VOCAB = json.load(open(HERE.parents[1] / 'docs' / 'skills.json'))
DKK_PER_EUR = json.load(open(HERE / 'thresholds.json'))['countries']['Denmark']['eur_rate']


def _pattern(term):
    return re.compile(r'(?<![a-z0-9+#])' + re.escape(term.lower()) + r'(?![a-z0-9+#])')


FAMILY_PATTERNS = [(fam, len(t), _pattern(t)) for fam, terms in VOCAB['families'].items() for t in terms]
SKILL_PATTERNS = [(skill, _pattern(a)) for skill, aliases in VOCAB['skills'].items() for a in aliases]
JUNIOR = re.compile(r'\b(graduate|grad|junior|jr\.?|entry[- ]level|intern|internship|praktikum|praktikant(in)?|werkstudent(in)?|working student|trainee|apprentice|ausbildung|associate|early careers?|stage|stagiair)\b', re.I)
SENIOR = re.compile(r'\b(senior|sr\.?|staff|principal|lead|head|director|vp|chief|manager|leiter(in)?)\b', re.I)


def fetch(url, accept='application/json', tries=3, data=None, content_type=None, headers=None):
    extra, headers = headers, {'User-Agent': UA, 'Accept': accept, **(headers or {})}
    if content_type:
        headers['Content-Type'] = content_type
    req = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.read().decode('utf-8', 'ignore')
    except urllib.error.HTTPError as e:
        body = e.read(4000).decode('utf-8', 'ignore').lower()
        if re.search(r'captcha|cloudflare|are you a robot|bot detection', body):
            raise RuntimeError('bot check: not read') from None
        if e.code in (429, 503) and tries > 1:
            wait = int(e.headers.get('Retry-After') or 0) or (30 if tries == 3 else 90)
            time.sleep(min(wait, 120))
            return fetch(url, accept, tries - 1, data, content_type, extra)
        raise


def strip(h):
    t = html.unescape(re.sub(r'<[^>]+>', ' ', html.unescape(h or '')))
    return re.sub(r'\s+', ' ', t).strip()


def country_of(*parts):
    text = ' '.join(p for p in parts if p)
    hits = [c for c, rx in COUNTRY_RE.items() if rx.search(text)]
    return hits[0] if len(hits) == 1 else (hits[0] if hits else '')


NUM = r'\d{1,3}(?:[.,\s]\d{3})*(?:[.,]\d+)?\s?[kK]?'
EUR = re.compile(r'(?:€|EUR)\s?(' + NUM + r')(?:\s?(?:-|–|to|bis)\s?(?:€|EUR)?\s?(' + NUM + r'))?|(' + NUM + r')(?:\s?(?:-|–|to|bis)\s?(' + NUM + r'))?\s?(?:€|EUR|euro)', re.I)


def _to_num(s):
    s = s.strip()
    k = s[-1:] in 'kK'
    s = s.rstrip('kK ').replace(' ', '')
    if re.search(r'[.,]\d{3}$', s) or re.search(r'[.,]\d{3}[.,]', s):
        s = re.sub(r'[.,](?=\d{3}(\D|$))', '', s)
    s = s.replace(',', '.')
    try:
        v = float(s)
    except ValueError:
        return None
    return v * 1000 if k else v


def salary_eur(text):
    """First plausible EUR salary in the text: (label, annual_min) or ('', None)."""
    for m in EUR.finditer(text or ''):
        a, b = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        lo = _to_num(a)
        if lo is None:
            continue
        hi = _to_num(b) if b else None
        after = (text[m.end():m.end() + 40]).lower()
        before = (text[max(0, m.start() - 80):m.start()]).lower()
        if re.search(r'budget|allowance|bonus|referral|learning|voucher|pension|fee|funding|revenue|raised|million|billion|series', before[-40:] + after[:14]):
            continue
        monthly = bool(re.search(r'month|monat|maand|kuukau|/\s?mo|p\.?m\.?', after))
        hourly = bool(re.search(r'hour|stunde|uur|/\s?h\b', after))
        if hourly or lo < 1000:
            continue
        annual = lo * 12 if (monthly or lo < 12000) else lo
        if not 15000 <= annual <= 400000:
            continue
        return m.group(0).strip() + (' per month' if monthly and 'month' not in m.group(0).lower() else ''), round(annual)
    return '', None


DKK = re.compile(r'(?<![a-zæøå])(?:DKK|kr\.?)\s?(' + NUM + r')(?:\s?(?:-|–|to|til)\s?(?:DKK|kr\.?)?\s?(' + NUM + r'))?'
                 r'|(' + NUM + r')(?:\s?(?:-|–|to|til)\s?(' + NUM + r'))?\s?(?:DKK|kroner|kr\b\.?)', re.I)


def salary_dkk(text):
    """First plausible DKK salary in the text: (label, annual minimum in EUR) or ('', None)."""
    for m in DKK.finditer(text or ''):
        a, b = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        lo = _to_num(a)
        if lo is None or lo < 1000:
            continue
        after = (text[m.end():m.end() + 40]).lower()
        before = (text[max(0, m.start() - 80):m.start()]).lower()
        if re.search(r'budget|allowance|bonus|referral|learning|voucher|pension|fee|funding|revenue|raised|million|mio|billion|mia|series', before[-40:] + after[:14]):
            continue
        if re.search(r'hour|time\b|timen|/\s?t\b|/\s?h\b', after):
            continue
        monthly = bool(re.search(r'month|måned|md\b|/\s?mo', after))
        annual = lo * 12 if (monthly or lo < 150000) else lo
        if not 150000 <= annual <= 3000000:
            continue
        return m.group(0).strip() + (' per month' if monthly and not re.search(r'month|måned', m.group(0), re.I) else ''), round(annual / DKK_PER_EUR)
    return '', None


# Denmark has no public sponsor register, so only the ad's own words can point to the Collective Agreement Scheme.
DK_CONFIRMED = 'Ad mentions a collective agreement or SIRI certification'
DK_UNCONFIRMED = 'Certification unconfirmed'
DK_CUES = re.compile(r'collective (bargaining )?agreement|overenskomst|\bsiri\b|certified employer|(siri|employer|company)[- ]certified|certificeret virksomhed', re.I)


def dk_signal(text):
    return DK_CONFIRMED if DK_CUES.search(text or '') else DK_UNCONFIRMED


def ad_signal(text):
    t = (text or '').lower()
    if re.search(r"(unable|not able|cannot|can't|do not|don't|won't|will not|no longer)\s+(to\s+)?(offer|provide|support)?\s*(visa\s+)?(sponsor|relocation)", t) \
            or re.search(r'without (the need for )?(visa )?sponsorship|no (visa )?sponsorship|must (already )?(have|hold) (a )?(valid )?(eu|eea) (work|residence)', t) \
            or re.search(r'(eu|eea) (citizens?|nationals?) only|existing (eu )?work permit (is )?required', t):
        return 'Ad says no sponsorship'
    if re.search(r'visa sponsorship|sponsor (your|a|the) (work )?(visa|permit)|we (can |will )?sponsor|relocation (support|package|assistance|bonus)|help with (your )?(visa|relocation)|blue card|work permit support|visa support|relocate', t):
        return 'Ad mentions visa or relocation help'
    if re.search(r'right to work|authori[sz]ation to work|eligible to work|work permit', t):
        return 'Ad asks for right to work'
    return 'Not stated in ad'


def language_flag(text):
    t = (text or '').lower()
    for lang, words in (('German', r'german|deutsch'), ('Dutch', r'dutch|nederlands'), ('Finnish', r'finnish|suomi|suomen'), ('Danish', r'danish|dansk\b')):
        if re.search(r'(fluent|native|business[- ]level|very good|excellent|strong|good|proficien\w*|c1|c2|b2)\W+(\w+\W+){0,3}(' + words + r')', t) \
                or re.search(r'(' + words + r')\W+(\w+\W+){0,3}(is |are )?(required|essential|mandatory|a must|c1|c2|b2)', t) \
                or re.search(r'(sehr gute|gute|fließend\w*|verhandlungssicher\w*)\s+deutsch', t):
            return lang + ' required'
    if re.search(r'(flydende|godt|gode|perfekt|taler|skriver)\s+(\w+\s+){0,3}dansk\b|dansk\s+(er )?(et krav|påkrævet|på modersmålsniveau)', t):
        return 'Danish required'
    if re.search(r'^(wir|sie|du|ihre|deine|unser)\b|\b(aufgaben|anforderungen|dein profil|ihr profil|wir bieten)\b', t[:600]):
        return 'Ad in German'
    if re.search(r'\b(wij zoeken|jouw|functie-eisen|wat bieden wij)\b', t[:600]):
        return 'Ad in Dutch'
    if re.search(r'\b(vi søger|dine opgaver|dine arbejdsopgaver|vi tilbyder|ansøgningsfrist|kvalifikationer)\b', t[:600]):
        return 'Ad in Danish'
    return ''


def classify(title, text):
    tl = title.lower()
    best = max(((n, fam) for fam, n, p in FAMILY_PATTERNS if p.search(tl)), default=(0, 'Other'))
    full = tl + ' ' + strip(text).lower()
    skills = sorted({skill for skill, p in SKILL_PATTERNS if p.search(full)})
    if JUNIOR.search(title):
        sen = 'Intern' if re.search(r'intern|praktik|werkstudent|working student|stage', title, re.I) else 'Graduate / Junior'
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
        try:
            return datetime.strptime(s, '%a, %d %b %Y %H:%M:%S %z').date().isoformat()
        except ValueError:
            return s[:10]
    except Exception:
        return ''


def job(src, ats, jid, title, city, country, url, date, text, salary_label='', salary_annual=None):
    family, skills, sen = classify(title, text)
    plain = strip(text)
    if not salary_label and country == 'Denmark':
        salary_label, salary_annual = salary_dkk(plain)
    if not salary_label:
        salary_label, salary_annual = salary_eur(plain)
    rec = {'Job ID': f'{ats}:{jid}', 'Title': strip(title), 'Employer': src['employer'], 'City': strip(city), 'Country': country,
            'Salary': salary_label, 'Salary EUR (annual min)': salary_annual, 'Date Posted': date, 'Apply URL': url,
            'JD Snippet': plain[:280], 'Family': family, 'Skills': skills, 'Seniority': sen,
            'Ad Signal': ad_signal(plain), 'Language': language_flag(plain), 'ATS': ats, 'Type': src.get('type', '')}
    if country == 'Denmark':
        rec['Visa'] = dk_signal(plain)
    return rec


def _range(lo, hi, cur, period):
    cur = (cur or '').upper()
    if not lo or cur not in ('EUR', 'DKK'):
        return '', None
    lo, hi = float(lo), float(hi or lo)
    per = (period or 'year').lower()
    monthly = per.startswith('month')
    if per.startswith('hour') or per.startswith('day'):
        return '', None
    sym = '€' if cur == 'EUR' else 'DKK '
    lab = f'{sym}{int(lo):,}' + (f' – {sym}{int(hi):,}' if hi != lo else '') + (' per month' if monthly else ' per year')
    annual = lo * 12 if monthly else lo
    return lab, round(annual if cur == 'EUR' else annual / DKK_PER_EUR)


def s_greenhouse(src):
    d = json.loads(fetch(f"https://boards-api.greenhouse.io/v1/boards/{src['ats_slug']}/jobs?content=true"))
    out = []
    for j in d['jobs']:
        loc = (j.get('location') or {}).get('name', '')
        offices = ' '.join(o.get('name', '') + ' ' + (o.get('location') or '') for o in j.get('offices', []))
        c = country_of(loc) or country_of(offices)
        # Boards that post one copy per office list every office on each copy: a London copy isn't a Danish role.
        if c == 'Denmark' and loc and not country_of(loc) and not re.search(r'remote|hybrid|europe|emea|nordic|scandinavia', loc, re.I):
            continue
        if c:
            out.append(job(src, 'Greenhouse', j['id'], j['title'], loc, c, j['absolute_url'], norm_date(j.get('first_published') or j.get('updated_at')), j.get('content', '')))
    return out


def s_lever(src):
    d = json.loads(fetch(f"https://api.lever.co/v0/postings/{src['ats_slug']}?mode=json"))
    out = []
    for j in d:
        cat = j.get('categories') or {}
        locs = [cat.get('location', '')] + (cat.get('allLocations') or [])
        c = CODES.get((j.get('country') or '').lower()) or country_of(*locs)
        if c:
            sr = j.get('salaryRange') or {}
            lab, ann = _range(sr.get('min'), sr.get('max'), sr.get('currency'), (sr.get('interval') or '').replace('per-', ''))
            text = (j.get('descriptionPlain') or '') + ' ' + ' '.join(strip(l.get('content', '')) for l in j.get('lists', []))
            out.append(job(src, 'Lever', j['id'], j['text'], cat.get('location', ''), c, j['hostedUrl'], norm_date(j.get('createdAt')), text, lab, ann))
    return out


def s_ashby(src):
    d = json.loads(fetch(f"https://api.ashbyhq.com/posting-api/job-board/{src['ats_slug']}?includeCompensation=true"))
    out = []
    for j in d['jobs']:
        locs = [j.get('location', '')] + [s.get('location', '') for s in j.get('secondaryLocations', [])]
        addr = ((j.get('address') or {}).get('postalAddress') or {})
        c = CODES.get((addr.get('addressCountry') or '').lower()) or country_of(addr.get('addressCountry', ''), *locs)
        if c:
            sal = (j.get('compensation') or {}).get('compensationTierSummary') or ''
            lab, ann = salary_eur(sal) if '€' in sal or 'EUR' in sal else salary_dkk(sal) if 'DKK' in sal or (c == 'Denmark' and 'kr' in sal) else ('', None)
            out.append(job(src, 'Ashby', j['id'], j['title'], j.get('location', ''), c, j['jobUrl'], norm_date(j.get('publishedAt')), j.get('descriptionHtml', ''), lab, ann))
    return out


def s_workable(src):
    d = json.loads(fetch(f"https://apply.workable.com/api/v1/widget/accounts/{src['ats_slug']}?details=true"))
    out = []
    for j in d.get('jobs', []):
        c = country_of(j.get('country', '')) or country_of(j.get('city', ''))
        if c:
            out.append(job(src, 'Workable', j['shortcode'], j['title'], j.get('city', ''), c, j['url'], norm_date(j.get('published_on')), j.get('description', '')))
    return out


def s_recruitee(src):
    d = json.loads(fetch(f"https://{src['ats_slug']}.recruitee.com/api/offers/"))
    out = []
    for j in d['offers']:
        c = CODES.get((j.get('country_code') or '').lower()) or country_of(j.get('location', ''), j.get('city', ''))
        if c:
            s = j.get('salary') or {}
            lab, ann = _range(s.get('min'), s.get('max'), s.get('currency'), s.get('period'))
            out.append(job(src, 'Recruitee', j['id'], j['title'], j.get('city', ''), c, j['careers_url'], norm_date(j.get('published_at')),
                           (j.get('description') or '') + (j.get('requirements') or ''), lab, ann))
    return out


def s_teamtailor(src):
    t = fetch(f"https://{src['ats_slug']}.teamtailor.com/jobs.rss", 'application/rss+xml')
    out = []
    for it in re.findall(r'<item>(.*?)</item>', t, re.S):
        g = lambda tag: (re.search(rf'<{tag}>(.*?)</{tag}>', it, re.S) or [None, ''])[1]
        title = html.unescape(g('title'))
        if re.search(r'talent (community|pool)|open application|spontaneous', title, re.I):
            continue
        locs = re.findall(r'<tt:(?:name|city|country)>(.*?)</tt:', it)
        c = country_of(*locs)
        if c:
            city = (re.search(r'<tt:city>(.*?)</tt:city>', it) or [None, ''])[1] or (locs[0] if locs else '')
            out.append(job(src, 'Teamtailor', g('guid'), title, city, c, g('link'), norm_date(g('pubDate')), g('description')))
    return out


def s_personio(src):
    host = urllib.parse.urlparse(src['board_url']).netloc or f"{src['ats_slug']}.jobs.personio.de"
    t = fetch(f'https://{host}/xml?language=en', 'application/xml')
    out = []
    for p in re.findall(r'<position>(.*?)</position>', t, re.S):
        g = lambda tag: html.unescape((re.search(rf'<{tag}>(.*?)</{tag}>', p, re.S) or [None, ''])[1]).strip()
        offices = re.findall(r'<office>(.*?)</office>', p)
        c = country_of(*offices) or (src['country'] if not offices or all(o.lower() == 'remote' for o in offices) else '')
        if not c:
            continue
        body = ' '.join(re.sub(r'<!\[CDATA\[|\]\]>', '', v) for v in re.findall(r'<value>(.*?)</value>', p, re.S))
        jid = g('id')
        out.append(job(src, 'Personio', f"{host.split('.')[0]}-{jid}", g('name'), ', '.join(offices), c, f'https://{host}/job/{jid}', norm_date(g('createdAt')), body))
    return out


def s_smartrecruiters(src):
    slug = src['ats_slug']
    # Big employers list hundreds of roles; ask only for the country this source is for.
    only = f"&country={CODE_OF[src['country']]}" if src.get('country') == 'Gibraltar' else ''
    d = json.loads(fetch(f'https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100{only}'))
    out = []
    for j in d.get('content', []):
        loc = j.get('location') or {}
        c = CODES.get((loc.get('country') or '').lower())
        if not c:
            continue
        time.sleep(random.uniform(2, 4))
        try:
            det = json.loads(fetch(f"https://api.smartrecruiters.com/v1/companies/{slug}/postings/{j['id']}"))
            secs = det.get('jobAd', {}).get('sections', {})
            text = ' '.join((secs.get(k) or {}).get('text', '') for k in ('jobDescription', 'qualifications', 'additionalInformation'))
        except Exception:
            text = ''
        out.append(job(src, 'SmartRecruiters', j['id'], j['name'], loc.get('city', ''), c, f"https://jobs.smartrecruiters.com/{slug}/{j['id']}", norm_date(j.get('releasedDate')), text))
    return out


NI = re.compile(r'northern ireland|belfast|derry|londonderry|coleraine|jordanstown|newry|lisburn', re.I)


def s_jobsacuk(src):
    """jobs.ac.uk listings filtered to one country (the Irish universities and institutes that advertise there)."""
    out, today = [], datetime.now(timezone.utc).date()
    for page in range(acuk.MAX_PAGES):
        if page:
            time.sleep(random.uniform(1, 2))
        body = fetch(acuk.search_url(facet=src['ats_slug'], page=page), accept='text/html', headers={'User-Agent': acuk.UA})
        cards, empty = acuk.cards(body, today)
        if not cards:
            if empty:
                break
            raise RuntimeError('parse failure: no result cards on the page')
        for c in cards:
            if acuk.SKIP_TITLE.search(c['title']) or NI.search(c['location']):
                continue
            city = re.sub(r',?\s*(hybrid|remote)\b', '', c['location'], flags=re.I).strip(' ,')
            out.append(job(dict(src, employer=c['employer'], type='University'), 'jobs.ac.uk', c['advert_id'], c['title'], city,
                           src['country'], c['url'], c['posted'], f"{c['department']}. Salary: {c['salary']}"))
        if len(cards) < acuk.PAGE:
            break
    return out


HANDLERS = {'JobsAcUk': s_jobsacuk, 'Greenhouse': s_greenhouse, 'Lever': s_lever, 'Ashby': s_ashby, 'Workable': s_workable, 'Recruitee': s_recruitee,
            'Teamtailor': s_teamtailor, 'Personio': s_personio, 'SmartRecruiters': s_smartrecruiters}


def load_sources():
    return list(csv.DictReader(open(HERE / 'sources.csv', encoding='utf-8')))


def run(sources=None, delay=(2, 4)):
    sources = sources or load_sources()
    jobs, status = {}, []
    for i, src in enumerate(sources, 1):
        try:
            found = HANDLERS[src['ats']](src)
            for j in found:
                jobs.setdefault(j['Job ID'], j)
            status.append({'Employer': src['employer'], 'Country': src['country'], 'ATS': src['ats'], 'Board': src['board_url'], 'Roles': len(found), 'Status': 'ok'})
            print(f"[{i}/{len(sources)}] {src['employer']}: {len(found)}", flush=True)
        except Exception as e:
            status.append({'Employer': src['employer'], 'Country': src['country'], 'ATS': src['ats'], 'Board': src['board_url'], 'Roles': 0, 'Status': f'error: {scrub(e)[:80]}'})
            print(f"[{i}/{len(sources)}] {src['employer']}: skipped ({scrub(e)})", flush=True)
        time.sleep(random.uniform(*delay))
    return list(jobs.values()), status
