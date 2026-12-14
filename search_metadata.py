"""Dash display labels independent of generated HTML filenames."""
import re
from urllib.parse import quote, unquote

TAG = re.compile(r'<dash_entry_(?:name|originalName|menuDescription)=[^>]*>')


def target_path(path):
    return TAG.sub('', path)


def split_symbol(name):
    quoted = escaped = False
    last = -1
    for i, char in enumerate(name):
        if escaped:
            escaped = False
        elif char == '\\' and quoted:
            escaped = True
        elif char == '"':
            quoted = not quoted
        elif char == '.' and not quoted:
            last = i
    return (name[:last], name[last + 1:]) if last >= 0 else ('', name)


def decorate_entries(entries):
    count = 0
    for entry in entries:
        full = entry['name']
        path = target_path(entry['path'])
        if not full.startswith('std') or not path.startswith('std/'):
            continue
        context, display = split_symbol(full)
        # Enum field names may contain dots but are stored unquoted in the FQN.
        fragment = unquote(path.partition('#')[2])
        if fragment.startswith('field-'):
            field = unquote(fragment[len('field-'):])
            if full.endswith('.' + field):
                context, display = full[:-len(field)-1], field
        values = {'name': display, 'originalName': full, 'menuDescription': context or 'Zig Standard Library'}
        entry['path'] = ''.join(f'<dash_entry_{key}={quote(value, safe="._/")}>' for key, value in values.items()) + path
        count += 1
    return count
