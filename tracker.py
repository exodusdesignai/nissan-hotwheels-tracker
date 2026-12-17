#!/usr/bin/env python3
"""Hot Wheels Wiki Nissan-family casting release and edit monitor."""
import datetime as dt
import difflib
import hashlib
import json
import os
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
DATA.mkdir(exist_ok=True)
API = 'https://hotwheels.fandom.com/api.php'
CATEGORIES = ['Nissan Cars', 'Datsun Cars', 'Infiniti Cars']
EXTRA = [x.strip() for x in (ROOT / 'extra_pages.txt').read_text(encoding='utf-8').splitlines() if x.strip() and not x.lstrip().startswith('#')]
HEADERS = {'User-Agent': 'NissanDatsunCollectorTracker/1.0 (personal research; low-frequency weekly/daily checks)'}

def call(**parameters):
    parameters.update({'action': 'query', 'format': 'json', 'formatversion': '2'})
    url = API + '?' + urllib.parse.urlencode(parameters)
    req = urllib.request.Request(url, headers=HEADERS)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=40) as response:
                obj = json.load(response)
            if 'error' in obj: raise RuntimeError(str(obj['error']))
            return obj
        except Exception:
            if attempt == 2: raise
            time.sleep(2 * (attempt + 1))

def members(category):
    pages, continuation = [], {}
    while True:
        obj = call(list='categorymembers', cmtitle='Category:' + category, cmtype='page|subcat', cmlimit=500, **continuation)
        pages.extend(obj.get('query', {}).get('categorymembers', []))
        continuation = obj.get('continue', {})
        if not continuation: break
        time.sleep(.2)
    return pages

def find_pages():
    result = set(EXTRA)
    for cat in CATEGORIES:
        for entry in members(cat):
            if entry.get('ns') == 0:
                result.add(entry['title'])
    # Monitor named manufacturer-family pages as well as individual castings.
    return sorted(result)

def wiki_text(title):
    result = call(prop='revisions', titles=title, rvprop='ids|timestamp|content', rvslots='main')
    pages = result.get('query', {}).get('pages', [])
    if not pages or 'missing' in pages[0]: return None
    page = pages[0]
    rev = (page.get('revisions') or [{}])[0]
    slot = rev.get('slots', {}).get('main', {})
    return {'title': page.get('title', title), 'rev': rev.get('revid'), 'time': rev.get('timestamp'), 'text': slot.get('content', rev.get('content', ''))}

def compact(value):
    value = re.sub(r'<!--.*?-->', '', value, flags=re.S)
    value = re.sub(r'<ref\b[^>]*>.*?</ref>|<ref\b[^>]*/>', '', value, flags=re.S|re.I)
    value = value.replace('[[', '').replace(']]', '').replace("'''", '').replace("''", '')
    value = re.sub(r'\s+', ' ', value)
    return value.strip()

def extract_rows(txt):
    """Extract wiki table rows likely to represent release variants. Preserve incomplete rows."""
    all_rows = []
    for block in re.findall(r'\{\|[^\n]*\n(.*?)\n\|\}', txt, flags=re.S):
        parts = re.split(r'(?m)^\|-.*$', block)
        header = compact(parts[0]).lower()
        # Only release tables, not unrelated structured page tables.
        if not any(word in header for word in ['year', 'series', 'toy #', 'toy number']):
            continue
        for part in parts[1:]:
            cells = []
            for line in part.splitlines():
                line = line.strip()
                if line.startswith('!'): continue
                if line.startswith('|'):
                    for value in line.lstrip('|').split('||'):
                        cells.append(compact(value.split(' | ', 1)[-1]))
            if cells:
                item = ' | '.join(cells)
                if len(item) > 5: all_rows.append(item[:1200])
    return all_rows

def url_for(title):
    return 'https://hotwheels.fandom.com/wiki/' + urllib.parse.quote(title.replace(' ', '_'), safe='():-_.')

def compare(old, new):
    oldrows, newrows = old.get('rows', []), new.get('rows', [])
    matcher = difflib.SequenceMatcher(None, oldrows, newrows, autojunk=False)
    events = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == 'equal': continue
        if tag == 'insert':
            for row in newrows[j1:j2]: events.append(('possible_new_release', row, 'New release-table row detected'))
        elif tag == 'replace':
            before, after = oldrows[i1:i2], newrows[j1:j2]
            if len(before) == len(after):
                for a, b in zip(before, after):
                    events.append(('release_details_updated', b, 'Previously: ' + a[:350]))
            else:
                for row in after: events.append(('release_table_changed', row, 'Release-table block changed; verify against Wiki'))
        elif tag == 'delete':
            for row in oldrows[i1:i2]: events.append(('release_row_removed', row, 'Entry removed or merged'))
    if not events and old.get('rev') != new.get('rev'):
        events.append(('page_edited', '', 'Page edited outside detectable release rows'))
    return events

def main():
    previous_file = DATA / 'state.json'
    prev = json.loads(previous_file.read_text(encoding='utf-8')) if previous_file.exists() else {}
    prev_pages = prev.get('pages', {})
    events_file = DATA / 'events.json'
    events = json.loads(events_file.read_text(encoding='utf-8')) if events_file.exists() else []
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
    pages = find_pages()
    updated, errors = {}, []
    # Do not overwrite a good snapshot when API access fails.
    for idx, title in enumerate(pages, 1):
        try:
            current = wiki_text(title)
            if current is None:
                errors.append(title + ': missing page'); continue
            record = {'rev': current['rev'], 'time': current['time'], 'rows': extract_rows(current['text'])}
            updated[title] = record
            if title in prev_pages:
                for kind, row, detail in compare(prev_pages[title], record):
                    events.append({'id': hashlib.sha256((title+kind+row+str(record['rev'])).encode()).hexdigest()[:18], 'found': now, 'kind': kind, 'model': title, 'row': row, 'detail': detail, 'url': url_for(title)})
            elif prev_pages: # New casting after initial baseline.
                events.append({'id': hashlib.sha256((title+now).encode()).hexdigest()[:18], 'found': now, 'kind': 'new_casting', 'model': title, 'row': '', 'detail': 'Newly discovered casting page in monitored categories', 'url': url_for(title)})
        except Exception as exc:
            errors.append(title + ': ' + str(exc))
            if title in prev_pages: updated[title] = prev_pages[title]
        time.sleep(.2)
    # Guard against empty or partial category results erasing state.
    if prev_pages and len(pages) < len(prev_pages) // 2:
        raise RuntimeError('Category query unexpectedly returned too few pages. State not changed.')
    for title, record in prev_pages.items(): updated.setdefault(title, record)
    if not updated:
        raise RuntimeError('No wiki pages retrieved. State not changed.')
    # Keep history, remove duplicate event IDs.
    events = list({x['id']: x for x in events}.values())[-3000:]
    events.sort(key=lambda x: x['found'], reverse=True)
    status = {'updated': now, 'models_monitored': len(updated), 'release_rows': sum(len(p['rows']) for p in updated.values()), 'error_count': len(errors), 'errors': errors[:30], 'first_run': not bool(prev_pages)}
    (DATA / 'state.json').write_text(json.dumps({'pages': updated}, ensure_ascii=False, indent=2), encoding='utf-8')
    events_file.write_text(json.dumps(events, ensure_ascii=False, indent=2), encoding='utf-8')
    (DATA / 'status.json').write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(status, indent=2))
    if errors and len(errors) > len(pages) // 3:
        raise RuntimeError('More than a third of monitored page fetches failed; investigate API access.')

if __name__ == '__main__': main()
