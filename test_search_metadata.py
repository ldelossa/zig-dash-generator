import unittest
from search_metadata import decorate_entries, target_path, split_symbol


class SearchMetadataTests(unittest.TestCase):
    def test_native_labels_preserve_fully_qualified_search_name_and_target(self):
        entries = [{'name': 'std.mem.Allocator', 'type': 'Struct', 'path': 'std/collision--abc123.html#overview'}]
        decorate_entries(entries)
        self.assertEqual(entries[0]['name'], 'std.mem.Allocator')
        self.assertIn('<dash_entry_name=Allocator>', entries[0]['path'])
        self.assertIn('<dash_entry_menuDescription=std.mem>', entries[0]['path'])
        self.assertEqual(target_path(entries[0]['path']), 'std/collision--abc123.html#overview')
        before = entries[0]['path']
        decorate_entries(entries)
        self.assertEqual(entries[0]['path'], before)

    def test_quoted_identifier_and_dotted_enum_name(self):
        self.assertEqual(split_symbol('std.@"contains.dot"'), ('std', '@"contains.dot"'))
        entries = [{'name': 'std.http.Version.HTTP/1.0', 'path': 'std/version.html#field-HTTP%252F1.0'}]
        decorate_entries(entries)
        self.assertIn('<dash_entry_name=HTTP/1.0>', entries[0]['path'])
        self.assertIn('<dash_entry_menuDescription=std.http.Version>', entries[0]['path'])
        self.assertEqual(target_path(entries[0]['path']), 'std/version.html#field-HTTP%252F1.0')

    def test_metadata_delimiters_are_encoded(self):
        entries = [{'name': 'std.@"a>b"', 'path': 'std/name.html'}]
        decorate_entries(entries)
        self.assertIn('%3E', entries[0]['path'])
        self.assertEqual(target_path(entries[0]['path']), 'std/name.html')
