import json, re
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / 'docs'
INDEX = (DOCS / 'index.html').read_text(encoding='utf-8')
SITE = 'https://jaygoneelz.github.io/jobs-dashboard/'


def csp(page):
    m = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', page)
    return m.group(1) if m else ''


def ld_blocks(page):
    return [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)]


def test_structured_data_describes_the_site():
    blocks = ld_blocks(INDEX)
    assert len(blocks) == 1
    d = blocks[0]
    assert d['@context'] == 'https://schema.org' and d['@type'] == 'WebApplication'
    assert d['url'] == SITE and d['isAccessibleForFree'] is True
    assert d['offers']['price'] == '0' and d['author']['name'] == 'Jay Neelanarayanan'
    assert 'Denmark' in d['description']


def test_description_names_every_country():
    desc = re.search(r'<meta name="description" content="([^"]+)"', INDEX).group(1)
    for country in ('Germany', 'Ireland', 'Finland', 'the Netherlands', 'Denmark', 'Gibraltar'):
        assert country in desc


def test_sitemap_lists_real_pages_only():
    ns = {'s': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
    locs = [e.text for e in ET.parse(DOCS / 'sitemap.xml').getroot().findall('s:url/s:loc', ns)]
    assert locs == [SITE, SITE + 'privacy.html']
    for loc in locs:
        rel = loc[len(SITE):] or 'index.html'
        assert (DOCS / rel).exists(), rel


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for k in ('href', 'src'):
            if a.get(k):
                self.refs.append(a[k])


def refs(page):
    p = Links()
    p.feed(page)
    return p.refs


def test_404_page_works_from_any_missing_path():
    page = (DOCS / '404.html').read_text(encoding='utf-8')
    assert csp(page) and "'wasm-unsafe-eval'" not in csp(page)
    assert '<meta name="robots" content="noindex">' in page
    local = [r for r in refs(page) if not r.startswith(('http', 'mailto:', '#'))]
    assert local and all(r.startswith('/jobs-dashboard/') for r in local), local
    for v in ('scaleup', 'transferable', 'eu', 'ukjobs'):
        assert f'/jobs-dashboard/#{v}' in page


def test_privacy_page_is_linked_and_says_what_is_stored():
    page = (DOCS / 'privacy.html').read_text(encoding='utf-8')
    assert csp(page) and "'wasm-unsafe-eval'" not in csp(page)
    assert '<link rel="canonical" href="https://jaygoneelz.github.io/jobs-dashboard/privacy.html">' in page
    for phrase in ('No cookies', 'never leaves your device', 'Remove CV', 'GitHub Pages'):
        assert phrase in page, phrase
    assert 'href="privacy.html"' in INDEX


def test_service_worker_caches_the_privacy_page():
    assert "'privacy.html'" in (DOCS / 'sw.js').read_text()


def test_link_previews_use_the_wide_share_card():
    import struct
    m = re.search(r'<meta property="og:image" content="([^"]+)">', INDEX)
    assert m and m.group(1) == SITE + 'icons/share-card.png'
    png = (DOCS / 'icons' / 'share-card.png').read_bytes()
    assert png[:8] == b'\x89PNG\r\n\x1a\n' and struct.unpack('>II', png[16:24]) == (1200, 630)
    assert '<meta property="og:image:width" content="1200">' in INDEX and '<meta property="og:image:height" content="630">' in INDEX
    assert '<meta name="twitter:card" content="summary_large_image">' in INDEX
    assert re.search(r'<meta property="og:image:alt" content="[^"]{20,}">', INDEX)
