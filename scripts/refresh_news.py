#!/usr/bin/env python3
"""Refresh past event wording and recent DOI-linked publication announcements."""
import calendar
import json
from html import escape
from urllib.parse import unquote, urlsplit
from pypdf import PdfReader
from publications import fetch
from datetime import date,datetime
from pathlib import Path
import re
from zoneinfo import ZoneInfo
from bs4 import BeautifulSoup

ROOT=Path(__file__).resolve().parent.parent
PAST_FORMS={
    'I will be attending ': 'I attended ',
    'I plan to attend ': 'I attended ',
    'I planned to attend ': 'I attended ',
    'I will attend ': 'I attended ',
    'I am attending ': 'I attended ',
    'I will be presenting ': 'I presented ',
    'I will present ': 'I presented ',
}


def event_end(time):
    value=time['datetime']
    if re.fullmatch(r'\d{4}-\d{2}',value):
        year,month=map(int,value.split('-'))
        return date(year,month,calendar.monthrange(year,month)[1])
    start=date.fromisoformat(value)
    if time.get('data-end-date'):
        return date.fromisoformat(time['data-end-date'])
    label=time.get_text(' ',strip=True)
    same_month=re.fullmatch(r'[A-Za-z]+\s+\d+\s*[-–]\s*(\d+)',label)
    if same_month:
        end=start.replace(day=int(same_month.group(1)))
        if end>=start:
            return end
    cross_month=re.fullmatch(r'[A-Za-z]+\s+\d+\s*[-–]\s*([A-Za-z]+)\s+(\d+)',label)
    if cross_month:
        months={name.lower():number for number,name in enumerate(calendar.month_abbr) if name}
        month=months.get(cross_month.group(1)[:3].lower())
        if month:
            year=start.year+(month<start.month)
            return date(year,month,int(cross_month.group(2)))
    return start


def refresh(source,today):
    def update(match):
        raw=match.group(0)
        time=BeautifulSoup(raw,'html.parser').select_one('time[datetime]')
        if not time or event_end(time)>=today:
            return raw
        for present,past in PAST_FORMS.items():
            raw=raw.replace(present,past,1)
        return raw
    return re.sub(r'<p(?:\s[^>]*)?>\s*<time\b.*?</p>',update,source,flags=re.S)


# Only query identifiers already linked from Ray's CV or publication catalog.
DOI = re.compile(r'10\.\d{4,9}/[a-z0-9._-]+(?:/[a-z0-9._-]+)*', re.I)


def publication_dois():
    records = json.loads((ROOT/'data/publications.json').read_text())['publications']
    urls = {paper['url'] for paper in records}
    for page in PdfReader(ROOT/'assets/pdfs/Resume.pdf').pages[:2]:
        for annotation in page.get('/Annots', []):
            action = annotation.get_object().get('/A')
            if action:
                urls.add(str(action.get_object().get('/URI', '')))
    for url in urls:
        path = unquote(urlsplit(url).path)
        if urlsplit(url).hostname in ('www.biorxiv.org', 'www.medrxiv.org'):
            path = re.sub(r'v\d+(?:\.full(?:\.pdf)?|\.abstract)?$', '', path)
        if urlsplit(url).hostname == 'pubs.acs.org':
            path = re.sub(r'(/10\.1021/[^/]+)/.*', r'\1', path)
        if urlsplit(url).hostname == 'academic.oup.com':
            path = re.sub(r'/[0-9]{6,}$', '', path)
        match = DOI.search(path)
        if match:
            yield match[0].lower()


def publication_entry(doi, record, today):
    if record.get('DOI', '').lower() != doi or not any(
        a.get('family', '').casefold() == 'zhu' and a.get('given', '').casefold() in ('ray', 'ruijie', 'ruijie (ray)')
        for a in record.get('author', [])
    ):
        return
    if record.get('type') == 'journal-article':
        field, verb = 'published-online', 'was published in'
        venue = (record.get('container-title') or [''])[0]
    elif record.get('type') == 'posted-content' and record.get('subtype') == 'preprint':
        field, verb = 'posted', 'was posted on'
        venue = (record.get('institution') or [{}])[0].get('name', '')
    else:
        return
    parts = record.get(field, {}).get('date-parts', [[]])[0]
    if len(parts) != 3:
        return
    day = date(*parts)
    title = ' '.join((record.get('title') or [''])[0].split())
    venue = ' '.join(venue.split())
    if not title or not venue or not 0 <= (today - day).days <= 120:
        return
    label = f'{calendar.month_abbr[day.month]} {day.day}'
    return day, (f'<p><time datetime="{day}">{label}</time> - Our '
                 f'{"preprint" if field == "posted" else "paper"} '
                 f'<a href="https://doi.org/{doi}" target="_blank" rel="noopener">{escape(title)}</a> '
                 f'{verb} <em>{escape(venue)}</em>.</p>')


def add_publications(source, today, dois, loader):
    for doi in sorted(set(dois)):
        archive = source.split('class="section news-section"', 1)[1].split('</section>', 1)[0]
        if not DOI.fullmatch(doi) or doi in archive.lower():
            continue
        try:
            record = json.loads(loader('https://api.crossref.org/works/' + doi))['message']
            result = publication_entry(doi, record, today)
        except Exception as exc:
            print(f'::warning::News lookup failed for {doi} ({type(exc).__name__}). Will retry.')
            continue
        if not result:
            continue
        day, row = result
        year = day.year
        heading = f'<div class="news-year-group" data-year="{year}">'
        if heading not in archive:
            button = f'<button class="news-filter-btn" data-year="{year}" aria-pressed="false">{year}</button>'
            first = source.index('<button class="news-filter-btn" data-year="all"')
            after = source.index('</button>', first) + len('</button>')
            source = source[:after] + '\n                ' + button + source[after:]
            first = source.index('<div class="news-year-group"')
            group = f'{heading}\n                <h3 class="news-year">{year}</h3>\n            </div>\n\n            '
            source = source[:first] + group + source[first:]
        start = source.index(heading)
        pos = source.index('</h3>', start) + len('</h3>')
        rows = source[pos:source.index('</div>', pos)]
        for match in re.finditer(r'<p[^>]*>\s*<time datetime="([0-9-]+)".*?</p>', rows, re.S):
            if match[1] < day.isoformat():
                break
            pos = source.index('</h3>', start) + len('</h3>') + match.end()
        source = source[:pos] + '\n                ' + row + source[pos:]
        print(f'Added publication news for {doi}.')
    return source


def main():
    path=ROOT/'index.html'
    original=path.read_text()
    today=datetime.now(ZoneInfo('America/Chicago')).date()
    revised=add_publications(refresh(original,today),today,publication_dois(),fetch)
    if revised!=original:
        path.write_text(revised)
        print('Updated the news archive.')
    else:
        print('News archive checked.')

if __name__=='__main__':
    main()
