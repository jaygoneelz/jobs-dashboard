"""Reference implementation of the CV -> role-family matcher. The browser app ports this logic to JS.

Usage: python taxonomy/prototype_match.py samples/cv_game_developer.txt
"""
import json, pathlib, re, sys
from datetime import date

TAX = json.load(open(pathlib.Path(__file__).resolve().parents[3] / 'docs' / 'taxonomy' / 'taxonomy.json'))
CORE_W, SUPPORT_W, TITLE_BONUS = 0.75, 0.25, 0.15
BANDS = [(0.6, 'Strong'), (0.4, 'Moderate'), (0.2, 'Stretch')]
STRONG_CORE_MIN = 0.75  # Strong also needs most of the family's core skills
DATE_RANGE = re.compile(r'((?:19|20)\d{2})\s*(?:-|–|—|to)\s*(?:[a-z]{3,9}\s+)?((?:19|20)\d{2}|present|current|now)')
MONTHS = {m: i + 1 for i, m in enumerate('jan feb mar apr may jun jul aug sep oct nov dec'.split())}


def term_re(t):
    return re.compile(r'(?<![a-z0-9+#])' + re.escape(t.lower()) + r'(?![a-z0-9+#])')


def extract(text):
    low = text.lower()
    clusters = {}
    for c in TAX['clusters']:
        hits = [k for k in c['keywords'] if term_re(k).search(low)]
        if hits:
            clusters[c['id']] = hits
    return clusters, years_of_experience(low)


def years_of_experience(low):
    """Sum non-overlapping work date ranges; education lines are skipped."""
    spans = []
    pat = re.compile(r'(?:(\b[a-z]{3})[a-z]*\s+)?((?:19|20)\d{2})\s*(?:-|–|—|to)\s*(?:(\b[a-z]{3})[a-z]*\s+)?((?:19|20)\d{2}|present|current|now)')
    for line in low.splitlines():
        if re.search(r'\b(bsc|msc|ba|ma|phd|degree|university|college|school|a-levels|gcse|education)\b', line):
            continue
        for m1, y1, m2, y2 in pat.findall(line):
            start = int(y1) + (MONTHS.get(m1, 1) - 1) / 12
            if y2 in ('present', 'current', 'now'):
                end = date.today().year + (date.today().month - 1) / 12
            else:
                end = int(y2) + (MONTHS.get(m2, 12) - 1) / 12
            if end > start:
                spans.append((start, end))
    spans.sort()
    total, cur = 0.0, None
    for s, e in spans:
        if cur and s <= cur[1]:
            cur = (cur[0], max(cur[1], e))
        else:
            if cur:
                total += cur[1] - cur[0]
            cur = (s, e)
    if cur:
        total += cur[1] - cur[0]
    return round(total, 1)


def level(years):
    return 'Entry (0-2 yrs)' if years < 2 else 'Junior / mid (2-5 yrs)' if years < 5 else 'Experienced (5+ yrs)'


def title_lines(low):
    lines = [l for l in low.splitlines() if l.strip()]
    return '\n'.join(lines[:2] + [l for l in lines if DATE_RANGE.search(l)])


def score(clusters, text):
    low = text.lower()
    heads = title_lines(low)
    out = []
    for f in TAX['families']:
        cov = lambda ids: sum(min(len(clusters.get(i, [])), 2) / 2 for i in ids) / len(ids)
        title_hit = next((t for t in f['titles'] if term_re(t).search(heads)), None)
        s = CORE_W * cov(f['core']) + SUPPORT_W * cov(f['support']) + (TITLE_BONUS if title_hit else 0)
        band = next((b for th, b in BANDS if s >= th), None)
        if band == 'Strong' and cov(f['core']) < STRONG_CORE_MIN:
            band = 'Moderate'
        if not band:
            continue
        out.append(dict(
            family=f['name'], score=round(min(s, 1), 2), band=band, current_field=bool(title_hit),
            matched={c: clusters[c][:4] for c in f['core'] + f['support'] if c in clusters},
            gaps=[c for c in f['core'] if c not in clusters], nice_to_have=[c for c in f['support'] if c not in clusters],
            salary=f['salary']))
    return sorted(out, key=lambda r: -r['score'])


if __name__ == '__main__':
    text = open(sys.argv[1]).read()
    clusters, yrs = extract(text)
    names = {c['id']: c['name'] for c in TAX['clusters']}
    print(f'Skills found: {len(clusters)} groups | experience ~{yrs} yrs -> {level(yrs)}')
    for r in score(clusters, text):
        s = r['salary']
        pay = f"£{s['p25']:,} lower quartile" if s['p25'] else f"£{s['median']:,} median"
        print(f"\n[{r['band']:8}] {r['score']:.2f} {r['family']}{'  (your field)' if r['current_field'] else ''}  | {pay} (ASHE 2026)")
        print('   why:', '; '.join(f"{names[c]}: {', '.join(k)}" for c, k in r['matched'].items()))
        if r['gaps']:
            print('   gaps:', ', '.join(names[c] for c in r['gaps']))
