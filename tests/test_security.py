import json, re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / 'docs'
INDEX = (DOCS / 'index.html').read_text()


def csp():
    m = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)"', INDEX)
    assert m, 'index.html sets a Content-Security-Policy'
    return {d.split()[0]: d.split()[1:] for d in (x.strip() for x in m.group(1).split(';')) if d}


def test_csp_is_strict():
    p = csp()
    assert p['default-src'] == ["'self'"]
    assert p['script-src'] == ["'self'", "'wasm-unsafe-eval'"]
    assert p['object-src'] == ["'none'"]
    assert p['base-uri'] == ["'self'"]
    assert p['form-action'] == ["'none'"]
    assert 'upgrade-insecure-requests' in p
    flat = ' '.join(sum(p.values(), []))
    assert 'unsafe-inline' not in flat and "'unsafe-eval'" not in flat.split() and '*' not in flat.split()


def test_referrer_policy():
    assert '<meta name="referrer" content="strict-origin-when-cross-origin">' in INDEX


def test_no_inline_script_or_style():
    from html.parser import HTMLParser

    class Tags(HTMLParser):
        inline = []

        def handle_starttag(self, tag, attrs):
            # Structured data is a JSON block the browser never runs, so it is the one inline script allowed.
            if tag == 'script' and 'src' not in dict(attrs) and dict(attrs).get('type') != 'application/ld+json':
                self.inline.append(attrs)

    for page in [INDEX] + [(DOCS / f).read_text() for f in ('404.html', 'privacy.html')]:
        t = Tags()
        t.inline = []
        t.feed(page)
        assert t.inline == []
        assert ' style="' not in page and '<style' not in page
    for f in list((DOCS / 'views').glob('*.js')) + list((DOCS / 'lib').glob('*.js')) + [DOCS / 'app.js']:
        src = f.read_text()
        assert ' style="' not in src, f.name
        assert not re.search(r"[{,]\s*style:\s*[`'\"]", src), f'{f.name} sets a style attribute, which the CSP blocks; set element.style instead'


def test_pdfjs_has_the_font_injection_fix():
    v = re.search(r'pdfjsVersion\s*=\s*"(\d+)\.(\d+)\.(\d+)"|"(\d+)\.(\d+)\.(\d+)"', (DOCS / 'vendor' / 'pdf.min.mjs').read_text())
    nums = tuple(int(x) for x in (v.groups()[:3] if v.group(1) else v.groups()[3:]))
    assert nums >= (4, 2, 67), nums
    cv = (DOCS / 'lib' / 'cv.js').read_text()
    assert 'isEvalSupported: false' in cv


def test_no_untrusted_text_written_as_html():
    for f in list((DOCS / 'views').glob('*.js')) + [DOCS / 'app.js']:
        for line in f.read_text().splitlines():
            if 'innerHTML' in line:
                assert '.message' not in line and '${j' not in line and '${r' not in line, f'{f.name}: {line.strip()}'


def test_security_txt_and_policy():
    t = (DOCS / '.well-known' / 'security.txt').read_text()
    assert re.search(r'^Contact: https://', t, re.M)
    exp = re.search(r'^Expires: (\S+)', t, re.M).group(1)
    assert datetime.fromisoformat(exp.replace('Z', '+00:00')) > datetime.now(timezone.utc)
    assert (ROOT / 'SECURITY.md').exists()


def test_workflow_actions_pinned_and_dependabot():
    wf = (ROOT / '.github' / 'workflows' / 'update.yml').read_text()
    uses = re.findall(r'uses:\s*(\S+)', wf)
    assert uses and all(re.search(r'@[0-9a-f]{40}$', u) for u in uses), uses
    assert (ROOT / '.github' / 'dependabot.yml').exists()


def test_data_commit_survives_pushes_made_during_the_run():
    wf = (ROOT / '.github' / 'workflows' / 'update.yml').read_text()
    step = wf.split('- name: Commit new data', 1)[1].split('- name:', 1)[0]
    assert 'pull --rebase' in step and step.index('pull --rebase') < step.rindex('git push')


LAZY = {'lib/meaning.js', 'lib/wordpiece.js'}


def test_every_module_is_preloaded_except_the_opt_in_model():
    pre = set(re.findall(r'<link rel="modulepreload" href="([^"]+)">', INDEX))
    mods = {'app.js'} | {str(p.relative_to(DOCS)) for p in list((DOCS / 'lib').glob('*.js')) + list((DOCS / 'views').glob('*.js'))}
    assert pre == mods - LAZY, (mods - LAZY) ^ pre
