"""Strip API credentials from any text before it is logged or written to the site's data files."""
import base64, os

SECRETS = ('REED_API_KEY',)


def scrub(text):
    s = str(text)
    for name in SECRETS:
        v = os.environ.get(name) or ''
        if len(v) < 8:
            continue
        for form in (v, base64.b64encode(f'{v}:'.encode()).decode()):
            s = s.replace(form, '[redacted]')
    return s
