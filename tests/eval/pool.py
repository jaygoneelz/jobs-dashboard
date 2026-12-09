"""Build the pool of roles to judge per CV: top 15 from each method plus 8 random, shown without saying which method found them."""
import json, random
from pathlib import Path

HERE = Path(__file__).parent
jobs = {j['id']: j for j in json.loads((HERE / 'cache' / 'jobs.json').read_text())}
S = json.loads((HERE / 'cache' / 'scores.json').read_text())
ids = S['ids']
random.seed(7)
pool = {}
for cv in S['old']:
    methods = {
        'old_skills': [r['skills'] for r in S['old'][cv]],
        'old_family': [r['family'] for r in S['old'][cv]],
        'minilm': S['minilm'][cv],
        'bge': S['bge'][cv],
    }
    picked = set()
    for vals in methods.values():
        order = sorted(range(len(ids)), key=lambda i: -vals[i])
        picked |= {ids[i] for i in order[:15]}
    picked |= set(random.sample(ids, 8))
    pool[cv] = sorted(picked, key=lambda x: random.random())
(HERE / 'cache' / 'pool.json').write_text(json.dumps(pool))
lines = []
for cv, p in pool.items():
    lines.append(f'\n##### {cv} ({len(p)} roles)')
    for k, i in enumerate(p):
        j = jobs[i]
        lines.append(f"[{k}] {j['title']} | {j['employer']} | {j['city']} | {j['site']} :: {j['text'][:220]}")
(HERE / 'cache' / 'pool.txt').write_text('\n'.join(lines))
