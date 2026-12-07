import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scrapers'))
import feeds


def test_feed_lists_newest_roles_first_with_links_back_to_the_site(tmp_path):
    data = tmp_path / 'docs' / 'data' / 'transferable'
    data.mkdir(parents=True)
    rows = [dict(id=f'Reed:{i}', title=f'Role {i}', employer='Acme & Co', city='Leeds', salary='£30,000', url=f'https://x/{i}',
                 posted=f'2026-12-0{i}', first_seen=f'2026-12-0{i}', sponsor=i % 2 == 1) for i in range(1, 6)]
    (data / 'jobs.json').write_text(__import__('json').dumps(rows))
    feeds.write_all(tmp_path, limit=3)
    root = ET.parse(tmp_path / 'docs' / 'feeds' / 'uk.xml').getroot()
    items = root.findall('./channel/item')
    assert [i.findtext('title') for i in items] == ['Role 5 at Acme & Co', 'Role 4 at Acme & Co', 'Role 3 at Acme & Co']
    first = items[0]
    assert first.findtext('link') == 'https://x/5'
    assert first.findtext('guid') == 'Reed:5'
    assert 'Leeds' in first.findtext('description') and 'Licensed sponsor' in first.findtext('description')
    assert root.find('./channel/link').text == 'https://jaygoneelz.github.io/jobs-dashboard/#ukjobs'
    assert first.findtext('pubDate').endswith('+0000')


def test_unsafe_links_are_left_out(tmp_path):
    data = tmp_path / 'docs' / 'data' / 'scaleup'
    data.mkdir(parents=True)
    (data / 'jobs.json').write_text('[{"Job ID": "a", "Title": "T", "Employer": "E", "City": "London", "Apply URL": "javascript:alert(1)", "First Seen": "2026-12-01"}]')
    feeds.write_all(tmp_path)
    root = ET.parse(tmp_path / 'docs' / 'feeds' / 'scaleup.xml').getroot()
    assert root.findall('./channel/item') == []
