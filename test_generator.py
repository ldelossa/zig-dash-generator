import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from adapters import select, CATEGORIES
from normalize import normalize, finish

class GeneratorTests(unittest.TestCase):
    def fixture(self, root):
        std = root / 'Contents/Resources/Documents/std'
        std.mkdir(parents=True)
        (std / 'main.js').write_text('\n'.join(f'const CAT_{k} = {v};' for k,v in CATEGORIES.items()))
        (std / 'main.wasm').write_bytes(b'not a wasm module')
        (std / 'sources.tar').write_bytes(b'')
        return std

    def test_version_routing_and_unknown_version_rejection(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            self.fixture(root)
            for version in ('0.16.0', '0.17.0', '0.17.1'):
                self.assertEqual(select(version, root)['engine'], 'wasm-autodoc-v1')
            with self.assertRaisesRegex(ValueError, 'Unsupported Zig version'):
                select('0.18.0', root)

    def test_category_abi_change_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            std = self.fixture(root)
            p = std / 'main.js'
            p.write_text(p.read_text().replace('CAT_function = 3', 'CAT_function = 30'))
            with self.assertRaisesRegex(ValueError, 'category function changed'):
                select('0.17.0', root)

    def test_invalid_wasm_rejected_by_preflight(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            self.fixture(root)
            result = subprocess.run(['node', str(Path(__file__).with_name('render.mjs')), '--check', str(root)], capture_output=True)
            self.assertNotEqual(result.returncode, 0)

    def test_metadata_mismatch_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            self.fixture(root)
            (root / 'meta.json').write_text(json.dumps({'version': '0.16.0'}))
            result = subprocess.run(['python3', str(Path(__file__).with_name('build.py')), '--source', str(root), '--version', '0.17.0', '--check'], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('does not match', result.stderr)

    def test_field_toc_and_external_references_are_idempotent(self):
        with tempfile.TemporaryDirectory() as t:
            docs = Path(t)
            (docs / 'std').mkdir()
            p = docs / 'std/index.html'
            p.write_text('<h2>Fields</h2><pre><code>items: T</code></pre><a href="#builtin.os">os</a>')
            normalize(docs)
            self.assertIn('//apple_ref/cpp/Field/items', p.read_text())
            self.assertNotIn('href="#builtin', p.read_text())
            self.assertEqual(normalize(docs), 0)

    def test_quoted_enum_values_have_valid_encoded_fragments(self):
        with tempfile.TemporaryDirectory() as t:
            docs = Path(t)
            (docs / 'std').mkdir()
            p = docs / 'std/index.html'
            p.write_text('<h1>std.http.Version</h1><h2>Fields</h2><pre><code>@&quot;HTTP/1.0&quot;</code></pre>')
            entries, report = [], {}
            finish(docs, entries, report)
            self.assertEqual(entries[0]['path'], 'std/index.html#field-HTTP%252F1.0')

if __name__ == '__main__':
    unittest.main()
