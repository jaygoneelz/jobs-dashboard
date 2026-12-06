import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scrapers'))
import scrub


def test_api_key_is_removed_from_messages(monkeypatch):
    monkeypatch.setenv('REED_API_KEY', 'abcd-1234-efgh-5678')
    assert scrub.scrub('HTTP 401 for key abcd-1234-efgh-5678') == 'HTTP 401 for key [redacted]'


def test_basic_auth_form_of_the_key_is_removed(monkeypatch):
    import base64
    monkeypatch.setenv('REED_API_KEY', 'abcd-1234-efgh-5678')
    b64 = base64.b64encode(b'abcd-1234-efgh-5678:').decode()
    assert b64 not in scrub.scrub(f'Authorization: Basic {b64}')


def test_messages_without_secrets_pass_through(monkeypatch):
    monkeypatch.delenv('REED_API_KEY', raising=False)
    assert scrub.scrub(RuntimeError('rate limited')) == 'rate limited'
