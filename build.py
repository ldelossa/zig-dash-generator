#!/usr/bin/env python3
"""Build static Dash documentation from a Zig WASM autodoc docset."""
import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import shutil
import sqlite3
import subprocess
import tempfile
from normalize import finish
from paths import readable_paths
from search_metadata import decorate_entries
from adapters import select, REGISTRY

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--source', type=Path, required=True, help='Unpacked input .docset')
p.add_argument('--output', type=Path)
p.add_argument('--version', required=True)
p.add_argument('--check', action='store_true', help='Validate the version adapter and input ABI without building')
a = p.parse_args()
src = a.source.resolve()
try:
    adapter = select(a.version, src)
except ValueError as e:
    raise SystemExit(str(e))
meta = src / 'meta.json'
if meta.exists():
    reported_version = json.loads(meta.read_text()).get('version')
    if reported_version and reported_version != a.version:
        raise SystemExit(f'Input version {reported_version} does not match {a.version}')
if a.check:
    subprocess.run(['node', str(Path(__file__).with_name('render.mjs')), '--check', str(src)], check=True)
    print(json.dumps({'version': a.version, 'adapter': adapter, 'input': str(src)}, indent=2))
    raise SystemExit(0)
if not a.output:
    p.error('--output is required unless --check is used')
dst = a.output.resolve()
if dst.exists():
    raise SystemExit('Output already exists; choose a fresh output directory')
db = src / 'Contents/Resources/docSet.dsidx'
if not db.is_file():
    raise SystemExit('Input search index is missing; use fetch.py to prepare official documentation')
with sqlite3.connect(db) as c:
    c.row_factory = sqlite3.Row
    rows = [dict(r) for r in c.execute('select name,type,path from searchIndex')]
docs = dst / 'Contents/Resources/Documents'
docs.mkdir(parents=True)
license_file = src / 'Contents/Resources/LICENSE'
if license_file.exists():
    shutil.copy2(license_file, dst / 'Contents/Resources/LICENSE')
# Use the bundled Zig mark even when official documentation has no docset icon.
shutil.copy2(Path(__file__).with_name('assets') / 'icon.png', dst / 'icon.png')
shutil.copy2(Path(__file__).with_name('third_party') / 'ZIG_WEBSITE_LICENSE',
             dst / 'Contents/Resources/ZIG_WEBSITE_LICENSE')
if (src / 'provenance.json').exists():
    shutil.copy2(src / 'provenance.json', dst / 'provenance.json')
for item in (src / 'Contents/Resources/Documents').iterdir():
    if item.name != 'std':
        if item.is_dir():
            shutil.copytree(item, docs / item.name)
        else:
            shutil.copy2(item, docs / item.name)
with tempfile.TemporaryDirectory(prefix='zig-dash-') as t:
    index = Path(t) / 'index.json'
    index.write_text(json.dumps(rows))
    subprocess.run(['node', str(Path(__file__).with_name('render.mjs')),
                    str(src), str(docs), str(index), a.version], check=True)
    result = json.loads(index.read_text())
finish(docs, result['entries'], result['report'])
result['report']['readablePages'] = readable_paths(docs, result['entries'])
result['report']['contextLabels'] = decorate_entries(result['entries'])
result['report']['sourceSha256'] = {
    name: hashlib.sha256((src / 'Contents/Resources/Documents/std' / name).read_bytes()).hexdigest()
    for name in ('main.wasm', 'sources.tar')
}
result['report']['adapter'] = adapter
with sqlite3.connect(dst / 'Contents/Resources/docSet.dsidx') as c:
    c.execute('CREATE TABLE searchIndex(id INTEGER PRIMARY KEY, name TEXT, type TEXT, path TEXT)')
    c.execute('CREATE UNIQUE INDEX anchor ON searchIndex(name,type,path)')
    c.executemany('INSERT OR IGNORE INTO searchIndex(name,type,path) VALUES (:name,:type,:path)', result['entries'])
info = {
    'CFBundleIdentifier': 'org.local.zig.static.' + a.version,
    'CFBundleName': 'Zig ' + a.version + ' Static',
    'DocSetPlatformFamily': 'zig' + a.version.replace('.', ''),
    'DashDocSetFamily': 'dashtoc', 'isDashDocset': True,
    'isJavaScriptEnabled': False, 'DashDocSetDefaultFTSEnabled': False,
    'dashIndexFilePath': 'std/index.html',
}
(dst / 'Contents/Info.plist').write_bytes(plistlib.dumps(info))
(dst / 'meta.json').write_text(json.dumps({'name': 'Zig Static', 'version': a.version}))
(dst / 'build-report.json').write_text(json.dumps(result['report'], indent=2))
print(json.dumps({k: v for k, v in result['report'].items() if k not in ('excludedOriginalEntries', 'unresolvedSymbols')}, indent=2))
print('Built:', dst)
validation = subprocess.run(['python3', str(Path(__file__).with_name('validate.py')), str(dst)], check=True, capture_output=True, text=True)
print(validation.stdout, end='', flush=True)
result['report']['validation'] = {'passed': True, 'summary': validation.stdout.strip().splitlines()}
(dst / 'build-report.json').write_text(json.dumps(result['report'], indent=2))
