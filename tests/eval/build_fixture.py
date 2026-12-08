"""Collect live roles with advert text for the matching evaluation. Writes tests/eval/cache/jobs.json (not committed:
it holds employers' advert text). Reed is skipped here because its key only exists on GitHub."""
import json, os, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault('JD_DATA_DIR', tempfile.mkdtemp())
sys.path.insert(0, str(ROOT / 'scrapers' / 'transferable'))
import update as TR

jobs = []
boards, _ = TR.run_boards()
jobs += boards
feeds, _, _ = TR.run_feeds()
jobs += feeds
keep = [dict(id=j['id'], title=j['title'], employer=j['employer'], family=j['family'], seniority=j['seniority'], city=j['city'],
             site=j['site'], text=j.get('_text', ''), req=j.get('req', {})) for j in jobs if j]
for view in ('scaleup', 'eu'):
    for j in json.loads((ROOT / 'docs' / 'data' / view / 'jobs.json').read_text()):
        keep.append(dict(id=f"{view}:{j['Job ID']}", title=j['Title'], employer=j['Employer'], family=j['Family'], seniority=j['Seniority'],
                         city=j.get('City', ''), site=view, text=j.get('JD Snippet') or ''))
out = Path(__file__).parent / 'cache'
out.mkdir(exist_ok=True)
(out / (sys.argv[1] if len(sys.argv) > 1 else 'jobs.json')).write_text(json.dumps(keep, ensure_ascii=False))
print(len(keep), 'roles;', sum(1 for k in keep if len(k['text']) > 300), 'with 300+ chars of advert text')
