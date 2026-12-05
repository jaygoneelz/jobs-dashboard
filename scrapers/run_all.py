"""Refresh every dashboard's data. Each scraper runs in its own process, so one failing leaves the others
(and its own previous data) untouched. Writes docs/data/status.json."""
import json, os, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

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


if __name__ == '__main__':
    print(json.dumps(main(), indent=1))
