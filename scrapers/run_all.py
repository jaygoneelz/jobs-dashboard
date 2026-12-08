"""Refresh every dashboard's data. Each scraper runs in its own process, so one failing leaves the others
(and its own previous data) untouched. Writes docs/data/status.json."""
import json, os, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

import fingerprints

ROOT = Path(__file__).resolve().parent.parent
VIEWS = ['scaleup', 'transferable', 'eu']
TIMEOUT = 40 * 60


def now():
    return datetime.now(timezone.utc).isoformat(timespec='minutes')


def main(views=VIEWS, root=ROOT):
    status_file = root / 'docs' / 'data' / 'status.json'
    try:
        prev = json.loads(status_file.read_text())['views']
    except (OSError, ValueError, KeyError):
        prev = {}
    out = {'updated_at': now(), 'views': {k: v for k, v in prev.items() if k not in views}}
    for v in views:
        data = root / 'docs' / 'data' / v
        data.mkdir(parents=True, exist_ok=True)
        env = {**os.environ, 'JD_DATA_DIR': str(data)}
        print(f'== {v}', flush=True)
        try:
            r = subprocess.run([sys.executable, str(root / 'scrapers' / v / 'update.py')], cwd=root, env=env, timeout=TIMEOUT)
            error = '' if r.returncode == 0 else f'exit {r.returncode}'
        except subprocess.TimeoutExpired:
            error = 'timed out'
        ok = not error
        out['views'][v] = {'ok': ok, 'refreshed_at': now() if ok else prev.get(v, {}).get('refreshed_at'), 'error': error}
    status_file.write_text(json.dumps(out, indent=1))
    return out


def fingerprint_views(root=ROOT, views=('scaleup', 'eu')):
    """The UK sweep fingerprints its own roles while it still has the full advert; these two use the snippet."""
    errors = {}
    for v in views:
        d = root / 'docs' / 'data' / v
        try:
            jobs = json.loads((d / 'jobs.json').read_text())
            fingerprints.update(d, [(j['Job ID'], fingerprints.job_text(j['Title'], j.get('Family', ''), j.get('JD Snippet') or '')) for j in jobs])
        except Exception as e:
            errors[v] = f'failed: {type(e).__name__}'
    return errors


NAMES = {'scaleup': 'Scale-up', 'transferable': 'Transferable and UK jobs', 'eu': 'Europe'}
TOO_MANY = 0.25


def _meta(root, view):
    try:
        return json.loads((root / 'docs' / 'data' / view / 'meta.json').read_text())
    except (OSError, ValueError):
        return {}


def problems(status, root=ROOT):
    """Things worth an email: a dashboard that didn't refresh, Reed failing, the register missing,
    or more than a quarter of a dashboard's employer boards failing. A few failing boards is normal."""
    out = []
    for v, s in status['views'].items():
        if not s.get('ok'):
            out.append(f"{NAMES.get(v, v)} didn't refresh ({s.get('error') or 'unknown error'}); it still shows the previous data")
    t = _meta(root, 'transferable')
    for p in t.get('portals', []):
        if p.get('status') != 'ok':
            out.append(f"{p.get('name')} listings weren't fetched: {p.get('status')}")
    if t and not (t.get('register') or {}).get('url'):
        out.append("The Home Office sponsor register couldn't be downloaded; sponsor flags kept yesterday's values")
    fp = dict(status.get('fingerprint_errors') or {})
    if str(t.get('fingerprints', 'ok')) != 'ok':
        fp['transferable'] = t['fingerprints']
    for v, err in fp.items():
        out.append(f"{NAMES.get(v, v)}: CV match fingerprints {err}; matching falls back to skills for new roles")
    counts = {
        'transferable': ((t.get('boards') or {}).get('total', 0), len((t.get('boards') or {}).get('failed', []))),
        'eu': (lambda m: (m.get('boards_ok', 0) + len(m.get('boards_failed', [])), len(m.get('boards_failed', []))))(_meta(root, 'eu')),
        'scaleup': (lambda m: (m.get('sources_ok', 0) + len(m.get('sources_failed', [])), len(m.get('sources_failed', []))))(_meta(root, 'scaleup')),
    }
    for v, (total, failed) in counts.items():
        if total and failed / total > TOO_MANY:
            out.append(f"{NAMES[v]}: {failed} of {total} employer boards failed")
    return out


if __name__ == '__main__':
    status = main()
    status['fingerprint_errors'] = fingerprint_views()
    try:
        import feeds
        feeds.write_all(ROOT)
    except Exception as e:
        status.setdefault('feeds_error', str(e)[:120])
    found = problems(status)
    status['problems'] = found
    (ROOT / 'docs' / 'data' / 'status.json').write_text(json.dumps(status, indent=1))
    print(json.dumps(status, indent=1))
    if found:
        print('::error::' + ' | '.join(found))
        sys.exit(1)
