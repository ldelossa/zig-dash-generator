#!/usr/bin/env python3
"""Acquire official Zig documentation for an explicitly supported release."""
import argparse
import hashlib
import io
from html.parser import HTMLParser
import json
import re
from pathlib import Path
import shutil
import sqlite3
import tempfile
import tarfile
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from adapters import REGISTRY, select

def download(url):
    if urlsplit(url).scheme != 'https':
        raise ValueError('Only HTTPS documentation sources are supported')
    with urlopen(Request(url, headers={'User-Agent': 'zig-static-dash/1.0'}), timeout=90) as response:
        data = response.read(128 * 1024 * 1024 + 1)
    if len(data) > 128 * 1024 * 1024:
        raise ValueError('Documentation asset exceeds 128 MiB')
    return data

class Headings(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows, self.current = [], None
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ('h1', 'h2', 'h3', 'h4') and 'id' in a:
            self.current = [tag, a['id'], '']
    def handle_data(self, data):
        if self.current:
            self.current[2] += data
    def handle_endtag(self, tag):
        if self.current and tag == self.current[0]:
            _, anchor, title = self.current
            self.rows.append((title.strip(), 'Guide', 'Zig Language Reference.html#' + anchor))
            self.current = None

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--version', required=True)
    p.add_argument('--allow-unsupported', action='store_true', help='Acquire a candidate release for adapter development; does not bypass build validation')
    p.add_argument('--output', required=True, type=Path)
    a = p.parse_args()
    if not re.fullmatch(r'\d+\.\d+\.\d+', a.version):
        p.error('Expected a stable version')
    if a.version not in REGISTRY and not a.allow_unsupported:
        p.error('No adapter for ' + a.version + '; use --allow-unsupported only for parser development')
    target = a.output.resolve()
    if target.exists():
        raise SystemExit('Output exists; use a fresh destination')
    releases = json.loads(download('https://ziglang.org/download/index.json'))
    release = releases.get(a.version)
    if not release or release.get('version') != a.version:
        raise SystemExit('Requested release is absent from the official release index')
    base = release['docs']
    if not base.startswith('https://ziglang.org/documentation/'):
        raise SystemExit('Unexpected documentation origin in release index')
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='zig-source-', dir=target.parent) as t:
        root = Path(t) / 'source.docset'
        docs = root / 'Contents/Resources/Documents'
        (docs / 'std').mkdir(parents=True)
        provenance = {'version': a.version, 'releaseIndex': 'https://ziglang.org/download/index.json', 'assets': {}}
        assets = {
            'std/main.js': base + 'std/main.js',
            'std/main.wasm': base + 'std/main.wasm',
            'std/sources.tar': base + 'std/sources.tar',
            'Zig Language Reference.html': base,
        }
        for name, url in assets.items():
            print('Downloading', url, flush=True)
            data = download(url)
            (docs / name).write_bytes(data)
            provenance['assets'][name] = {'url': url, 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}
        source_release = release['src']
        license_url = source_release['tarball']
        source_data = download(license_url)
        source_hash = hashlib.sha256(source_data).hexdigest()
        if source_hash != source_release['shasum']:
            raise ValueError('Official source archive checksum mismatch')
        with tarfile.open(fileobj=io.BytesIO(source_data), mode='r:*') as archive:
            license_files = [m for m in archive.getmembers() if m.isfile() and len(Path(m.name).parts) == 2 and Path(m.name).name == 'LICENSE']
            if len(license_files) != 1:
                raise ValueError('Could not identify the release LICENSE')
            license_data = archive.extractfile(license_files[0]).read()
        (root / 'Contents/Resources/LICENSE').write_bytes(license_data)
        provenance['assets']['LICENSE'] = {'url': license_url, 'archiveSha256': source_hash, 'sha256': hashlib.sha256(license_data).hexdigest()}
        parser = Headings()
        parser.feed((docs / 'Zig Language Reference.html').read_text())
        with sqlite3.connect(root / 'Contents/Resources/docSet.dsidx') as c:
            c.execute('CREATE TABLE searchIndex(id INTEGER PRIMARY KEY,name TEXT,type TEXT,path TEXT)')
            c.executemany('INSERT INTO searchIndex(name,type,path) VALUES (?,?,?)',
                          [('std', 'Namespace', 'std/index.html#std')] + parser.rows)
        (root / 'meta.json').write_text(json.dumps({'name': 'Zig', 'version': a.version}))
        (root / 'provenance.json').write_text(json.dumps(provenance, indent=2))
        if a.version in REGISTRY:
            select(a.version, root)
        shutil.move(str(root), str(target))
    print('Prepared:', target)

if __name__ == '__main__':
    main()
