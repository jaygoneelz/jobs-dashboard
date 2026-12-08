"""Score every evaluation role against each sample CV with the old methods and the candidate models."""
import json, os, subprocess, sys, tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
ROOT = HERE.parents[1]
os.environ.setdefault('JD_DATA_DIR', tempfile.mkdtemp())
sys.path.insert(0, str(ROOT / 'scrapers' / 'transferable'))
sys.path.insert(0, str(HERE))
import update as TR
from embed import Embedder, MODELS, cv_chunks, job_text

CVS = {c: ROOT / 'samples' / f'{c}.txt' for c in ('cv_game_developer', 'cv_journalist', 'cv_hospitality_supervisor')}


def load_jobs():
    jobs = json.loads((HERE / 'cache' / 'jobs.json').read_text())
    for j in jobs:
        j['fam_id'] = TR.family_of(j['title'])
        j['su_family'] = j['family'] if j['site'] in ('scaleup', 'eu') else None
    return jobs


def old_scores(jobs):
    with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as f:
        json.dump(jobs, f)
    raw = json.loads(subprocess.check_output(['node', str(HERE / 'baseline.mjs'), f.name, *map(str, CVS.values())]))
    return {c: raw[str(p)] for c, p in CVS.items()}


def semantic_scores(jobs, model):
    e = Embedder(**MODELS[model])
    jv = e.embed([job_text(j) for j in jobs])
    out = {}
    for c, p in CVS.items():
        cv = e.embed(cv_chunks(p.read_text()), query=True)
        sims = jv @ cv.T
        out[c] = np.sort(sims, axis=1)[:, -2:].mean(1).tolist()
    return out, jv


if __name__ == '__main__':
    jobs = load_jobs()
    res = {'old': old_scores(jobs)}
    for m in MODELS:
        res[m], _ = semantic_scores(jobs, m)
    (HERE / 'cache' / 'scores.json').write_text(json.dumps({'ids': [j['id'] for j in jobs], **res}))
    print('scored', len(jobs), 'roles x', len(CVS), 'CVs')
