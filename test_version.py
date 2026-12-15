"""The version in the app matches the newest CHANGELOG entry."""
from pathlib import Path
import re
import unittest

import app

HERE = Path(__file__).resolve().parent


class VersionTest(unittest.TestCase):
    def test_app_version_matches_changelog(self):
        self.assertRegex(app.VERSION, r'^[0-9]+\.[0-9]+\.[0-9]+$')
        text = (HERE / 'CHANGELOG.md').read_text('utf-8')
        newest = re.search(r'^## \[([0-9.]+)\]', text, re.M)
        self.assertEqual(newest.group(1), app.VERSION)


if __name__ == '__main__':
    unittest.main()
