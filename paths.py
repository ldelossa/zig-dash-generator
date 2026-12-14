"""Give generated pages readable, portable filenames for Dash search context."""
from collections import defaultdict
import hashlib
from html import unescape
from pathlib import Path
import re


def basename(title):
    """Escape unsafe UTF-8 bytes without introducing URL escapes or separators."""
    text = title.removeprefix('Source: ').replace('/', '.') if title.startswith('Source: ') else title
    if title.startswith('Source: '):
        text = 'source.' + text
    safe = ''.join(chr(b) if chr(b).isascii() and (chr(b).isalnum() or chr(b) in '._-') else '~%02x' % b for b in text.encode())
    if len(safe) > 210:
        safe = safe[:190] + '--' + hashlib.sha256(title.encode()).hexdigest()[:16]
    return safe + '.html'


def readable_paths(docs, entries):
    docs = Path(docs)
    std = docs / 'std'
    titles = {}
    for f in std.glob('*.html'):
        if f.name == 'index.html':
            continue
        title = re.search(r'<h1>(.*?)</h1>', f.read_text())
        if not title:
            raise ValueError('Generated page has no title: ' + f.name)
        titles[f.name] = unescape(title.group(1))
    groups = defaultdict(list)
    for old, title in titles.items():
        groups[basename(title).casefold()].append(old)
    mapping = {}
    for group in groups.values():
        for old in group:
            name = basename(titles[old])
            if len(group) > 1:
                digest = hashlib.sha256(titles[old].encode()).hexdigest()[:12]
                name = name[:-5] + '--' + digest + '.html'
            mapping[old] = name
    if len({n.casefold() for n in mapping.values()}) != len(mapping):
        raise ValueError('Filename collision after disambiguation')
    # Stage renames to handle existing readable names and case-only differences.
    stage = std / '.rename-stage'
    stage.mkdir()
    for old, new in mapping.items():
        (std / old).rename(stage / new)
    for f in stage.iterdir():
        f.rename(std / f.name)
    stage.rmdir()
    for f in std.glob('*.html'):
        original = f.read_text()
        def rewrite(m):
            target, sep, fragment = m.group(1).partition('#')
            return 'href="' + mapping.get(target, target) + sep + fragment + '"'
        updated = re.sub(r'href="([^\"]*)"', rewrite, original)
        if updated != original:
            f.write_text(updated)
    for entry in entries:
        target, sep, fragment = entry['path'].partition('#')
        if target.startswith('std/'):
            entry['path'] = 'std/' + mapping.get(target[4:], target[4:]) + sep + fragment
    return len(mapping)
