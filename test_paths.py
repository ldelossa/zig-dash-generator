import tempfile
import unittest
from pathlib import Path
from paths import basename, readable_paths


class ReadablePathTests(unittest.TestCase):
    def test_names_are_readable_and_cannot_escape_directory(self):
        self.assertEqual(basename('std.mem.Allocator'), 'std.mem.Allocator.html')
        self.assertNotIn('/', basename('std.@"../../escape"'))
        self.assertNotIn('%', basename('std.@"HTTP/1.0"'))
        self.assertLess(len(basename('std.' + 'x' * 1000)), 256)

    def test_rewrites_index_links_and_case_insensitive_collisions(self):
        with tempfile.TemporaryDirectory() as tmp:
            docs = Path(tmp)
            std = docs / 'std'
            std.mkdir()
            (std / 'index.html').write_text('<h1>std</h1><a href="aaa.html#field-HTTP%252F1.0">value</a>')
            for old, title in [('aaa.html', 'std.mem.Allocator'), ('bbb.html', 'std.mem.allocator')]:
                (std / old).write_text('<h1>' + title + '</h1><a href="index.html">home</a>')
            entries = [{'name': 'value', 'path': 'std/aaa.html#field-HTTP%252F1.0'}]
            readable_paths(docs, entries)
            target = entries[0]['path'].split('#')[0]
            self.assertTrue((docs / target).is_file())
            self.assertTrue(target.startswith('std/std.mem.Allocator--'))
            self.assertIn(target[4:] + '#field-HTTP%252F1.0', (std / 'index.html').read_text())
            self.assertEqual(len({p.name.casefold() for p in std.glob('*.html')}), 3)
            before = sorted(p.name for p in std.glob('*.html'))
            readable_paths(docs, entries)
            self.assertEqual(before, sorted(p.name for p in std.glob('*.html')))

    def test_ordinary_names_have_no_hash_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            docs = Path(tmp)
            (docs / 'std').mkdir()
            (docs / 'std/opaque.html').write_text('<h1>std.mem</h1>')
            entries = [{'name': 'std.mem', 'path': 'std/opaque.html'}]
            readable_paths(docs, entries)
            self.assertEqual(entries[0]['path'], 'std/std.mem.html')
