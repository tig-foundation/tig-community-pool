import importlib.util
import io
import os
from pathlib import Path
from unittest.mock import patch

from funds_helpers import DatabaseCase

MIGRATIONS = len(list((Path(__file__).resolve().parents[2] / 'pool_manager' / 'pool_v2' / 'migrations').glob('[0-9]*.sql')))


def load_tool():
    path = Path(__file__).resolve().parents[2] / 'tools' / 'migrate_v2.py'
    spec = importlib.util.spec_from_file_location('migrate_v2', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class MigrateToolTests(DatabaseCase):
    def run_tool(self, environ):
        module = load_tool()
        with patch.dict(os.environ, environ, clear=True), \
                patch('sys.stdout', new_callable=io.StringIO) as output, \
                patch('sys.stderr', new_callable=io.StringIO) as errors:
            return module.main([]), output.getvalue(), errors.getvalue()

    def empty_the_database(self):
        with self.db.transaction() as cursor:
            cursor.execute('DROP SCHEMA pool_v2 CASCADE')

    def test_first_start_prepares_an_empty_database_and_later_runs_are_safe(self):
        self.empty_the_database()
        first = self.run_tool({'POOL_V2_DATABASE_DSN': self.db.dsn, 'POOL_V2_FIRST_START': 'yes'})
        later = self.run_tool({'POOL_V2_DATABASE_DSN': self.db.dsn})
        self.assertEqual(first, (0, f'{MIGRATIONS} migrations applied, 7 ledger accounts open\n', ''))
        self.assertEqual(later, first)

    def test_refuses_an_empty_database_without_first_start(self):
        self.empty_the_database()
        for setting in ({}, {'POOL_V2_FIRST_START': ''}, {'POOL_V2_FIRST_START': 'true'}):
            with self.subTest(setting=setting):
                code, output, errors = self.run_tool({'POOL_V2_DATABASE_DSN': self.db.dsn, **setting})
                self.assertEqual((code, output), (3, ''))
                self.assertIn('refusing to set up an empty database', errors)
        with self.db.transaction() as cursor:
            cursor.execute("SELECT to_regclass('pool_v2.schema_migrations') IS NULL AS untouched")
            self.assertTrue(cursor.fetchone()['untouched'])
        # The way out the message names: a deliberate first start.
        code, _output, _errors = self.run_tool({'POOL_V2_DATABASE_DSN': self.db.dsn, 'POOL_V2_FIRST_START': 'yes'})
        self.assertEqual(code, 0)

    def test_refuses_first_start_once_the_database_holds_the_pools_records(self):
        code, output, errors = self.run_tool({'POOL_V2_DATABASE_DSN': self.db.dsn, 'POOL_V2_FIRST_START': 'yes'})
        self.assertEqual((code, output), (3, ''))
        self.assertIn(f'already holds the pool\'s\nrecords ({MIGRATIONS} migrations applied)', errors)

    def test_refuses_to_run_without_a_database_login(self):
        code, output, errors = self.run_tool({})
        self.assertEqual((code, output), (2, ''))
        self.assertIn('POOL_V2_DATABASE_DSN', errors)
