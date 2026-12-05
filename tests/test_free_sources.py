import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_no_paid_job_board_remains():
    out = subprocess.run(['git', 'grep', '-il', 'adzuna', '--', '.', ':!docs/data', ':!tests/test_free_sources.py'],
                         cwd=ROOT, capture_output=True, text=True).stdout.split()
    assert out == []


def test_no_links_to_deleted_repos():
    out = subprocess.run(['git', 'grep', '-lE', r'github\.com/jaygoneelz/(uk-scaleup-jobs|uk-transferable-jobs|eu-games-tech-jobs)',
                          '--', '.', ':!docs/superpowers', ':!docs/data'], cwd=ROOT, capture_output=True, text=True).stdout.split()
    assert out == []
