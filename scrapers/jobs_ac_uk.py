"""jobs.ac.uk search pages: it has no feed, so the scrapers read its server-rendered results. robots.txt allows /search/."""
import html, re, urllib.parse
from datetime import date, datetime

BASE = 'https://www.jobs.ac.uk'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
PAGE = 25
MAX_PAGES = 6
# Academic posts and leadership roles rather than the developer roles these sources are for.
SKIP_TITLE = re.compile(r'\b(lecturer|professor|ph\.?d|studentships?|technician|teaching fellow|head|director)\b|(?<!post-)(?<!post )\bdoctoral\b', re.I)


def search_url(keywords='', page=0, facet=None):
    q = {'keywords': keywords}
    if facet:
        q['locationFacet[]'] = facet
    q['startIndex'] = 1 + page * PAGE
    return f'{BASE}/search/?{urllib.parse.urlencode(q)}'


def _text(fragment):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', fragment or ''))).strip()


def parse_date(text, ref, after=False):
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


def cards(page, today):
    """Result cards on one search page, and whether the page says there are no results."""
    out = []
    for block in re.split(r'(?=<div class="j-search-result__result[ "])', page)[1:]:
        aid = re.search(r'data-advert-id="(\d+)"', block)
        link = re.search(r'<a href="(/job/[^"]+)"[^>]*>(.*?)</a>', block, re.S)
        if not (aid and link):
            continue

        def field(rx):
            m = re.search(rx, block, re.S)
            return _text(m.group(1)) if m else ''
        posted = parse_date(field(r'Date Placed:\s*</strong>(.*?)</div>'), today)
        closes = parse_date(field(r'j-search-result__date--blue[^>]*>(.*?)</span>'), date.fromisoformat(posted) if posted else today, after=True)
        out.append(dict(advert_id=aid.group(1), url=BASE + link.group(1), title=_text(link.group(2)),
                        employer=field(r'j-search-result__employer">\s*<b>(.*?)</b>'),
                        department=field(r'j-search-result__department">(.*?)</div>'),
                        location=field(r'<div>\s*Location:(.*?)</div>'),
                        salary=field(r'Salary:\s*</strong>(.*?)</div>'), posted=posted, closes=closes))
    return out, not out and 'No Results' in page
