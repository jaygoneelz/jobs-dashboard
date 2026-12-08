"""Score ranking methods against the judged labels: good fits in the top 10 and NDCG@10."""
import json, math
from pathlib import Path

HERE = Path(__file__).parent
LABELS = {cv: {r['id']: r['grade'] for r in rows} for cv, rows in json.loads((HERE / 'labels.json').read_text()).items() if not cv.startswith('_')}


def ndcg(grades, ideal, k=10):
    dcg = sum((2 ** g - 1) / math.log2(i + 2) for i, g in enumerate(grades[:k]))
    idcg = sum((2 ** g - 1) / math.log2(i + 2) for i, g in enumerate(sorted(ideal, reverse=True)[:k]))
    return dcg / idcg if idcg else 0


def evaluate(ids, scores_by_cv, k=10):
    """scores_by_cv: {cv: [score per id]}. Returns per-CV and mean metrics; unjudged roles count as not a fit."""
    rows = {}
    for cv, lab in LABELS.items():
        seen, order = set(), []
        for i in sorted(range(len(ids)), key=lambda i: -scores_by_cv[cv][i]):
            if ids[i] not in seen:
                seen.add(ids[i])
                order.append(i)
            if len(order) == k:
                break
        top = [lab.get(ids[i]) for i in order]
        g = [x or 0 for x in top]
        rows[cv] = dict(good=sum(1 for x in g if x == 2), fit=sum(1 for x in g if x >= 1), ndcg=round(ndcg(g, list(lab.values()), k), 3),
                        unjudged=sum(1 for x in top if x is None))
    mean = {m: round(sum(r[m] for r in rows.values()) / len(rows), 2) for m in ('good', 'fit', 'ndcg')}
    return rows, mean


if __name__ == '__main__':
    S = json.loads((HERE / 'cache' / 'scores.json').read_text())
    ids = S['ids']
    methods = {
        'old: skills score': {cv: [r['skills'] for r in S['old'][cv]] for cv in S['old']},
        'old: family fit': {cv: [r['family'] for r in S['old'][cv]] for cv in S['old']},
        'MiniLM meaning': S['minilm'],
        'BGE meaning': S['bge'],
    }
    for name, sc in methods.items():
        rows, mean = evaluate(ids, sc)
        print(f"{name:20} mean: good {mean['good']}/10, any fit {mean['fit']}/10, NDCG {mean['ndcg']}   " +
              '  '.join(f"{cv.split('_')[1][:5]}: {r['good']}/{r['fit']} ({r['ndcg']})" for cv, r in rows.items()))


def combined(S, jobs, cv_years, w_family=0.15, w_gap=0.06):
    """Meaning similarity, nudged by family fit and docked per missing year of required experience."""
    import sys
    sys.path.insert(0, str(HERE.parents[1] / 'scrapers'))
    from requirements import requirements
    need = [requirements(jobs[i].get('text', '')).get('years') or 0 for i in S['ids']]
    out = {}
    for cv, sem in S['minilm'].items():
        fam = [r['family'] / 100 for r in S['old'][cv]]
        out[cv] = [s + w_family * f - w_gap * max(0, n - cv_years[cv]) for s, f, n in zip(sem, fam, need)]
    return out
