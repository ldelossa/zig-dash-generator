"""Finish static HTML for offline Dash navigation. Safe to run repeatedly."""
from pathlib import Path
from html import unescape
import re
from urllib.parse import quote, unquote

def normalize(docs):
    changed = 0
    for f in (Path(docs) / 'std').glob('*.html'):
        original = s = f.read_text()
        if 'id="overview"' not in s:
            s = s.replace('<h1>', '<a class="dashAnchor" name="//apple_ref/cpp/Section/Overview" id="overview"></a><h1>', 1)
        # Compiler-generated builtin declarations are not part of sources.tar.
        s = re.sub(r'href="#(builtin[^\"]*)"', r'title="External declaration: \1"', s)
        def fields(match):
            content = match.group(2)
            def field(m):
                name = unescape(m.group(1))
                if name.startswith('@"'):
                    name = name[2:-1]
                entry_type = 'Field' if m.group(2) == ':' else 'Constant'
                field_id = 'field-' + quote(name, safe='')
                if f'id="{field_id}"' in content:
                    return m.group(0)
                return (f'<a class="dashAnchor" name="//apple_ref/cpp/{entry_type}/{quote(name, safe="")}" '
                        f'id="{field_id}"></a>' + m.group(0))
            content = re.sub(r'<pre><code>([A-Za-z_][A-Za-z_0-9]*|@&quot;[^<]*?&quot;)(:|(?=</code>))', field, content)
            return match.group(1) + content
        s = re.sub(r'(<h2>Fields</h2>)(.*?)(?=<a class="dashAnchor" name="//apple_ref/cpp/Section/|$)', fields, s, flags=re.S)
        if s != original:
            f.write_text(s)
            changed += 1
    return changed

def finish(docs, entries, report):
    """Add searchable fields/enum values and resolve their cross-references."""
    docs = Path(docs)
    normalize(docs)
    fields = {}
    for f in (docs / 'std').glob('*.html'):
        s = f.read_text()
        title = re.search(r'<h1>(.*?)</h1>', s)
        if not title or not unescape(title.group(1)).startswith('std'):
            continue
        parent = unescape(title.group(1))
        for kind, encoded, field_id in re.findall(r'<a class="dashAnchor" name="//apple_ref/cpp/(Field|Constant|Property)/([^\"]*)" id="(field-[^\"]*)"', s):
            name = parent + '.' + unquote(encoded)
            fields[name] = {'name': name, 'type': 'Constant' if kind == 'Constant' else 'Field',
                            'path': 'std/' + f.name + '#' + quote(field_id, safe='')}
    known = {e['name'] for e in entries}
    for name, row in fields.items():
        if name not in known:
            entries.append(row)
    remaining = 0
    for f in (docs / 'std').glob('*.html'):
        s = f.read_text()
        def link(m):
            nonlocal remaining
            name = unescape(m.group(1))
            if name in fields:
                return 'href="' + fields[name]['path'][4:] + '"'
            remaining += 1
            return m.group(0)
        updated = re.sub(r'title="Declaration unavailable in source archive: ([^\"]*)"', link, s)
        if updated != s:
            f.write_text(updated)
    report['unavailableReferences'] = remaining
    report['fieldIndexEntries'] = len(fields)
    report['indexEntries'] = len(entries)
    report['excludedOriginalEntries'] = [e for e in report.get('excludedOriginalEntries', []) if e['name'] not in fields]
    report['unresolvedSymbols'] = [n for n in report.get('unresolvedSymbols', []) if n not in fields]
