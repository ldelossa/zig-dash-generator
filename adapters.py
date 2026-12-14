"""Explicit version routing; add an adapter when Zig's autodoc ABI changes."""
import json
from pathlib import Path
import re

REGISTRY = json.loads(Path(__file__).with_name('adapters.json').read_text())
CATEGORIES = {
    'namespace': 0, 'container': 1, 'global_variable': 2, 'function': 3,
    'primitive': 4, 'error_set': 5, 'global_const': 6, 'alias': 7,
    'type': 8, 'type_type': 9, 'type_function': 10,
}

def select(version, source):
    if version not in REGISTRY:
        raise ValueError(f'Unsupported Zig version {version}; supported: {", ".join(REGISTRY)}')
    adapter = dict(REGISTRY[version])
    std = Path(source) / 'Contents/Resources/Documents/std'
    for name in ('main.js', 'main.wasm', 'sources.tar'):
        if not (std / name).is_file():
            raise ValueError(f'Missing {name}; expected an unpacked WASM autodoc docset')
    js = (std / 'main.js').read_text()
    for name, expected in CATEGORIES.items():
        match = re.search(r'const\s+CAT_' + name + r'\s*=\s*(\d+)\s*;', js)
        if not match or int(match.group(1)) != expected:
            raise ValueError(f'{version}: autodoc category {name} changed; update the parser adapter')
    if adapter['engine'] != 'wasm-autodoc-v1':
        raise ValueError('No renderer for adapter ' + adapter['engine'])
    return adapter
