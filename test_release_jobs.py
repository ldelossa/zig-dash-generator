import gzip
import hashlib
from pathlib import Path
import tarfile
import tempfile
import unittest
from xml.etree import ElementTree as ET
from release_jobs import candidates, feed, archive_docset, tag_for, version_key


class ReleaseJobTests(unittest.TestCase):
    def test_backfill_and_discovery_ignore_old_and_unstable_and_published(self):
        releases = {v: {} for v in ('master','0.15.2','0.16.0','0.17.0','0.17.1','0.18.0','0.18.0-dev.1')}
        result = candidates(releases, {tag_for('0.16.0')})
        self.assertEqual(result, {'versions': ['0.17.0', '0.17.1'], 'unsupported': ['0.18.0']})
        self.assertEqual(candidates(releases, set(), '0.16.0,0.17.0')['versions'], ['0.16.0','0.17.0'])
        with self.assertRaises(ValueError): candidates(releases, set(), '0.19.0')
        with self.assertRaises(ValueError): version_key('0.17.0; echo unsafe')
        self.assertGreater(version_key('0.17.0'), version_key('0.9.9'))

    def test_feed_roundtrip_and_reproducible_archive(self):
        xml = ET.fromstring(feed('0.17.0', 'https://example.com/a.tgz?x=1&y=2'))
        self.assertEqual(xml.findtext('url'), 'https://example.com/a.tgz?x=1&y=2')
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            docset = root / 'Zig.docset'
            docset.mkdir()
            (docset / 'index.html').write_text('hello')
            (docset / 'optimizedIndex.dsidx').write_text('cache')
            a,b = root/'a.tgz',root/'b.tgz'
            archive_docset(docset,a)
            archive_docset(docset,b)
            self.assertEqual(a.read_bytes(),b.read_bytes())
            with tarfile.open(a) as tar:
                self.assertEqual(tar.getnames(), ['Zig.docset','Zig.docset/index.html'])
                self.assertEqual(tar.getmember('Zig.docset/index.html').mtime,0)
