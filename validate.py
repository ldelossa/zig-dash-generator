#!/usr/bin/env python3
"""Validate a generated docset's index targets, HTML links and Dash anchors."""
import argparse
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
import sqlite3
from search_metadata import target_path
from urllib.parse import unquote, urlsplit

class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.anchors = set()
        self.toc = 0
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for key in ('id', 'name'):
            if key in a:
                self.anchors.add(a[key])
        if tag == 'a' and 'href' in a:
            self.links.append(a['href'])
        if 'dashAnchor' in a.get('class', '').split():
            self.toc += 1

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('docset', type=Path)
a = p.parse_args()
docs = a.docset / 'Contents/Resources/Documents'
pages = {}
errors = []
for f in docs.rglob('*.html'):
    page = Page()
    page.feed(f.read_text())
    pages[f.resolve()] = page
for f, page in pages.items():
    for href in page.links:
        u = urlsplit(href)
        if u.scheme or u.netloc or href.startswith('javascript:'):
            continue
        target = (f.parent / unquote(u.path)).resolve() if u.path else f
        if not target.exists():
            errors.append(f'Missing link: {f.name} -> {href}')
        elif u.fragment and target in pages and unquote(u.fragment) not in pages[target].anchors:
            errors.append(f'Missing anchor: {f.name} -> {href}')
with sqlite3.connect(a.docset / 'Contents/Resources/docSet.dsidx') as c:
    entries = list(c.execute('select name,path from searchIndex'))
for name, href in entries:
    u = urlsplit(target_path(href))
    target = (docs / unquote(u.path)).resolve()
    if not target.exists():
        errors.append(f'Missing index target: {name} -> {href}')
    elif u.fragment and target in pages and unquote(u.fragment) not in pages[target].anchors:
        errors.append(f'Missing index anchor: {name} -> {href}')
static = [(f,p) for f,p in pages.items() if f.parent.name == 'std']
empty_toc = [f.name for f,p in static if not p.toc]
print(f'{len(pages)} HTML pages; {len(entries)} index entries; {sum(p.toc for _,p in static)} Dash anchors')
print(f'{len(errors)} invalid links/anchors; {len(empty_toc)} std pages without a table of contents')
if errors:
    print('\n'.join(errors[:30]))
if errors or empty_toc:
    raise SystemExit(1)
