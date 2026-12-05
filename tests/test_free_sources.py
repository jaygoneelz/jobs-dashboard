import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_no_paid_job_board_remains():
    out = subprocess.run(['git', 'grep', '-il', 'adzuna', '--', '.', ':!docs/data', ':!tests/test_free_sources.py'],
                         cwd=ROOT, capture_output=True, text=True).stdout.split()
    assert out == []
