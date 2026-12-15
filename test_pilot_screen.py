"""Only fictional names are used for testing the private credential."""
import json
import unittest
from pathlib import Path
from pilot.screen import held
from tools.create_scanner import issue


class BrowserScreen(unittest.TestCase):
    def test_two_credentials_and_hidden_name(self):
        first = issue(['Sunpetal-Wren, Riley Clare'])
        second = issue(['Sunpetal-Wren, Riley Clare'])
        self.assertNotEqual(first['secret'], second['secret'])
        self.assertNotEqual(first['screen']['keys'], second['screen']['keys'])
        self.assertNotIn('wren', json.dumps(first).lower())
        self.assertEqual(issue([])['screen']['keys'], [])

    def test_name_matching_in_pages_headers_and_attachment_names(self):
        policy = issue(['Sunpetal-Wren, Riley Clare'])
        mail = dict(headers={}, body='', names=[])
        for name in ('Riley C. Sunpetal Wren', 'Sunpetal-Wren, Riley', 'RILEY SUNPETALWREN'):
            self.assertTrue(held(mail, [{'text':name}], policy['screen']))
            self.assertTrue(held(dict(mail, headers={'Subject':name}), [], policy['screen']))
            self.assertTrue(held(dict(mail, names=[name+'.pdf']), [], policy['screen']))
        self.assertFalse(held(dict(mail,body='Riley Wren'), [], policy['screen']))

    def test_public_gate_policy(self):
        template = (Path(__file__).parent/'pilot/index.html').read_text(encoding='utf-8')
        self.assertIn("connect-src 'none'",template)
        self.assertIn("form-action 'none'",template)
        self.assertIn('id="sealed">__BUNDLE__',template)
        self.assertNotIn('<script src=',template)
        self.assertNotIn('type="hidden"',template)


if __name__ == '__main__':
    unittest.main()
