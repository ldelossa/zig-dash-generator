import unittest
from repair_patch import allowed

class RepairBoundaryTests(unittest.TestCase):
    def test_parser_files_allowed_but_workflows_and_publication_rejected(self):
        for p in ('render.mjs','adapters.py','adapters.json','test_new_format.py','tests/fixture.json'):
            self.assertTrue(allowed(p),p)
        for p in ('.github/workflows/releases.yml','release_jobs.py','release-policy.json','repair_patch.py','.git/config','../render.mjs','tests/../release_jobs.py'):
            self.assertFalse(allowed(p),p)
