"""Fictional payroll-review checks. No caller data or external directory is used."""
from pathlib import Path
import sqlite3
import tempfile
import unittest

from payroll import Payroll


class PayrollTests(unittest.TestCase):
    def setUp(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        self.list = Payroll(db)

    def test_batch_add_table_paste_and_idempotence(self):
        rows = ['| NAME |', '| :--------- |', '| Example,    Rina   |', 'Zed, Ira', '', ' d’Arbre, René ']
        actual = ['d’Arbre, René', 'Example,    Rina', 'Zed, Ira']
        self.assertEqual(self.list.add(rows), actual)
        self.assertEqual(self.list.add(['RINA EXAMPLE', "D'Arbre, Rene", 'Zed， Ira']), actual)
        self.assertEqual(self.list.remove('Rina Example'), ['d’Arbre, René', 'Zed, Ira'])
        self.assertEqual(self.list.match('Rina Example', []), [])

    def test_compound_family_names_and_middle_initials(self):
        name = 'Vale-North, Isolde Quinn'
        self.list.add([name])
        for mention in ('Isolde Vale North', 'PAYEE: ISOLDE Q. VALE-NORTH',
                        'vale north, isolde quinn', 'Isolde Quinn ValeNorth',
                        'Isolde\nQ.\nVale‐North', 'Isoldé Q Vale–North'):
            with self.subTest(mention=mention):
                self.assertEqual(self.list.match('', [mention]), [name])
        for mention in ('Isolde', 'Vale North', 'Isolde North', 'Isolde Vale',
                        'NewIsolde Vale-North', 'Isolde Vale-Northern', 'Isolde Vale North2'):
            self.assertEqual(self.list.match(mention, []), [])

    def test_never_join_across_fields_or_pages(self):
        self.list.add(['North Ridge, Calla', 'Marsh, Elio'])
        self.assertEqual(self.list.match('Calla', ['North Ridge', 'Marsh', 'Elio']), [])
        self.assertEqual(self.list.match('Elio Marsh', ['sent to CALLA NORTH RIDGE', 'Elio Marsh']),
                         ['Marsh, Elio', 'North Ridge, Calla'])

    def test_initials_and_reversed_order(self):
        self.list.add(['Example, Lyra J.', 'Kai O’Field'])
        self.assertEqual(self.list.match('Lyra J Example', []), ['Example, Lyra J.'])
        self.assertEqual(self.list.match('Lyra Example', []), ['Example, Lyra J.'])
        self.assertEqual(self.list.match("O'Field, Kai", []), ['Kai O’Field'])

    def test_mixed_initials_and_omitted_last_middle_name(self):
        name = 'Arbour, Elva Maris K.'
        self.list.add([name])
        for text in ('Elva Maris Arbour', 'Elva M. Arbour', 'Elva M Kai Arbour'):
            self.assertEqual(self.list.match(text, []), [name])
        for other in ('Elva Manny Arbour', 'Elva M X Arbour', 'E. Maris Arbour'):
            self.assertEqual(self.list.match(other, []), [])

    def test_no_silent_partial_batch(self):
        for bad in ('Smith', ', Mari', 'Mari,', 'A, B, C', 'Not <valid>', 'X 42',
                    'First\nLast', 'a b|x', None, 'test ' * 52):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.list.add(['Willow, Ivy', bad])
        self.assertEqual(self.list.names(), [])
        for bad in ([], ['   ', '| NAME |'], 'First Last', None):
            with self.assertRaises(ValueError):
                self.list.add(bad)
        with self.assertRaises(ValueError):
            self.list.remove('')
        with self.assertRaises(ValueError):
            self.list.match('', 'One string')

    def test_restart_and_ledger_isolation(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'test.sqlite3'
            db = sqlite3.connect(path)
            try:
                Payroll(db).add(['Willow, Ivy'])
            finally:
                db.close()
            other = sqlite3.connect(path)
            try:
                self.assertEqual(Payroll(other).match('Ivy Willow', []), ['Willow, Ivy'])
                self.assertEqual(self.list.match('Ivy Willow', []), [])
            finally:
                other.close()


if __name__ == '__main__':
    unittest.main()
