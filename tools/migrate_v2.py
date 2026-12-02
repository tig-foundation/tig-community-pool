#!/usr/bin/env python3
"""Apply this release's database migrations and open the pool's standard ledger accounts.

Run it with the database owner's login in POOL_V2_DATABASE_DSN, once before
the pool's programs first start and again after each upgrade. Repeating it is
safe: applied migrations and opened accounts are left as they are, and a
database changed by a different release is refused.

It refuses to set up an empty database unless POOL_V2_FIRST_START=yes. An
empty database on an established pool means the login points at the wrong
database or the pool's data is missing; carrying on would start the pool
again with no members and no balances. Once the database holds the pool's
records, it refuses POOL_V2_FIRST_START=yes, so the setting can't be left on
by mistake.
"""

import argparse
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pool_manager.pool_v2 import benchmarks
from pool_manager.pool_v2.database import Database

EMPTY_REFUSED = """refusing to set up an empty database: it has none of the pool's records.
If this is the pool's very first start, add FIRST_START=yes to the deploy settings
file (POOL_V2_FIRST_START=yes) and start again. Otherwise the database login points
at the wrong database, or the pool's data is missing: stop and find out which."""

FIRST_START_REFUSED = """refusing: FIRST_START=yes is set, but the database already holds the pool's
records ({migrations} migrations applied). Delete the FIRST_START line from the deploy
settings file (POOL_V2_FIRST_START) and start again."""


def applied_migrations(database):
    with database.transaction() as cursor:
        cursor.execute("SELECT to_regclass('pool_v2.schema_migrations') IS NOT NULL AS present")
        if not cursor.fetchone()['present']:
            return 0
        cursor.execute('SELECT count(*) AS n FROM pool_v2.schema_migrations')
        return cursor.fetchone()['n']


def main(argv=None):
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    dsn = os.environ.get('POOL_V2_DATABASE_DSN')
    if not dsn:
        print('POOL_V2_DATABASE_DSN must name the database owner login', file=sys.stderr)
        return 2
    first_start = os.environ.get('POOL_V2_FIRST_START', '') == 'yes'
    database = Database(dsn)
    already = applied_migrations(database)
    if already == 0 and not first_start:
        print(EMPTY_REFUSED, file=sys.stderr)
        return 3
    if already > 0 and first_start:
        print(FIRST_START_REFUSED.format(migrations=already), file=sys.stderr)
        return 3
    database.migrate()
    benchmarks.initialize_accounts(database)
    with database.transaction() as cursor:
        cursor.execute('SELECT count(*) AS n FROM pool_v2.schema_migrations')
        migrations = cursor.fetchone()['n']
        cursor.execute('SELECT count(*) AS n FROM pool_v2.accounts')
        accounts = cursor.fetchone()['n']
    print(f'{migrations} migrations applied, {accounts} ledger accounts open')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
