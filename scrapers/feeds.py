"""RSS 2.0 feeds of the newest roles on each dashboard, written after the daily refresh."""
import json, re
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape

SITE = 'https://jaygoneelz.github.io/jobs-dashboard/'
FEEDS = {
    'scaleup': ('scaleup', 'scaleup', 'New roles at UK Scale-up visa sponsors'),
    'uk': ('transferable', 'ukjobs', 'New UK roles, with and without visa sponsorship'),
    'europe': ('eu', 'eu', 'New roles in Germany, Ireland, Finland, the Netherlands, Denmark and Gibraltar'),
}


def _row(view, j):
    if view == 'transferable':
        return dict(id=j.get('id'), title=j.get('title'), employer=j.get('employer'), place=j.get('city'),
                    pay=j.get('salary'), url=j.get('url'), date=j.get('posted') or j.get('first_seen'),
                    note='Licensed sponsor' if j.get('sponsor') else '')
    place = ', '.join(x for x in (j.get('City'), j.get('Country')) if x)
    return dict(id=j.get('Job ID'), title=j.get('Title'), employer=j.get('Employer'), place=place,
                pay=j.get('Salary (GBP)') or j.get('Salary'), url=j.get('Apply URL'),
                date=j.get('Date Posted') or j.get('First Seen'), note=j.get('Visa') or '')


def _date(s):
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})', s or '')
    d = datetime(*map(int, m.groups()), tzinfo=timezone.utc) if m else datetime.now(timezone.utc)
    return format_datetime(d).replace('GMT', '+0000').replace('-0000', '+0000')


def build(view, hash_, title, jobs, limit=50):
    rows = [r for r in (_row(view, j) for j in jobs) if r['url'] and re.match(r'https?://', r['url']) and r['title']]
    rows.sort(key=lambda r: r['date'] or '', reverse=True)
    items = []
    for r in rows[:limit]:
        desc = ', '.join(x for x in (r['employer'], r['place'], r['pay'], r['note']) if x)
        items.append(
            f"<item><title>{escape(r['title'])} at {escape(r['employer'] or '')}</title>"
            f"<link>{escape(r['url'])}</link><guid isPermaLink=\"false\">{escape(str(r['id']))}</guid>"
            f"<description>{escape(desc)}</description><pubDate>{_date(r['date'])}</pubDate></item>")
    now = format_datetime(datetime.now(timezone.utc)).replace('GMT', '+0000').replace('-0000', '+0000')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>'
            f'<title>Jobs Dashboard: {escape(title)}</title><link>{SITE}#{hash_}</link>'
            f'<description>{escape(title)}. Updated every day. Every link opens the original advert.</description>'
            f'<language>en-gb</language><lastBuildDate>{now}</lastBuildDate><ttl>720</ttl>'
            + ''.join(items) + '</channel></rss>\n')


def write_all(root, limit=50):
    out = Path(root) / 'docs' / 'feeds'
    out.mkdir(parents=True, exist_ok=True)
    for name, (view, hash_, title) in FEEDS.items():
        src = Path(root) / 'docs' / 'data' / view / 'jobs.json'
        if src.exists():
            (out / f'{name}.xml').write_text(build(view, hash_, title, json.loads(src.read_text()), limit))
