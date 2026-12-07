#!/usr/bin/env python3
"""Health record for the Docker stack; no external notifications.

`pool-compose health` runs this in a throwaway pool container every five
minutes (openpool-health.timer). The host part of pool-compose measures what
only the host can see and passes it in: free disk space on Docker's data
filesystem, `docker compose ps` output, and the origin certificate's end
date. This tool adds the database checks (block observation, spending cap,
ledger audit, pause) with the programs' login from OPENPOOL_DATABASE_DSN,
and prints one JSON record. pool-compose writes it to
/var/lib/openpool/health/status.json.

Exit status: 0 no issues, 1 issues, 3 the disk guard tripped (pool-compose
then stops the blocks and reports collectors). The block and spending rules
are the two-host health check's (tools/health_check.py).
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from health_check import block_issues, spending_issues

# The long-running services; the one-off jobs (init, web-assets) are not checked.
SERVICES = ('api', 'blocks', 'reports', 'funding', 'custody', 'coordinator', 'nginx')
GiB = 1024 ** 3
CERTIFICATE_WARNING_DAYS = 60


def utcnow():
    return datetime.now(timezone.utc)


def disk_issues(free_bytes, reserve_bytes):
    """Below the reserve the collectors that fill the disk must stop. None: not measured."""
    if free_bytes is None:
        return ['free disk space could not be measured'], False
    if free_bytes < reserve_bytes:
        return ([f'disk reserve below {reserve_bytes // GiB} GiB; blocks and reports collectors stopped; '
                 'expand storage before resuming'], True)
    return [], False


def _containers(ps_output):
    text = ps_output.strip()
    if not text:
        return []
    if text.startswith('['):
        return json.loads(text)
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def container_issues(ps_output):
    """`docker compose ps -a --format json`: one object per line, or a JSON array (older Compose)."""
    # `ps -a` also lists `compose run` containers, labelled one-off; they say nothing about the service.
    found = {row.get('Service'): row for row in _containers(ps_output)
             if 'com.docker.compose.oneoff=True' not in str(row.get('Labels', ''))}
    services, issues = {}, []
    for name in SERVICES:
        row = found.get(name)
        state = row.get('State') if row else 'missing'
        services[name] = state
        if state != 'running':
            issues.append(f'{name} is not running ({state})')
        elif name == 'api' and row.get('Health') != 'healthy':
            issues.append(f"api is running but not healthy ({row.get('Health') or 'no health status'})")
    return services, issues


def certificate_issues(enddate, now):
    """``enddate`` is openssl's notAfter value, or None when there is no certificate."""
    record = {'expiry_warning_days': CERTIFICATE_WARNING_DAYS}
    if enddate is None:
        return record, ['origin certificate not found']
    try:
        expires = datetime.strptime(enddate.strip(), '%b %d %H:%M:%S %Y %Z').replace(tzinfo=timezone.utc)
    except ValueError:
        return record, ['origin certificate end date could not be read']
    remaining = int((expires - now).total_seconds() // 86400)
    record.update(expires_at_utc=expires.isoformat(), remaining_days=remaining)
    if remaining < 0:
        return record, [f'origin certificate expired {-remaining} days ago; renew it']
    if remaining < CERTIFICATE_WARNING_DAYS:
        return record, [f'origin certificate expires in {remaining} days; renew it']
    return record, []


def database_record(dsn, now):
    """The database checks, as the two-host health check makes them."""
    try:
        from openpool.database import Database
        from openpool.block_observer import BlockStore
        from openpool import controls, ledger, spending
        database = Database(dsn)
        record = {'blocks': BlockStore(database).status(), 'new_work_paused': bool(controls.paused(database)),
                  'spending': spending.status(database)}
        with database.transaction() as cursor:
            record['ledger_audit'] = ledger.audit(cursor)
    except Exception as error:
        return {}, ['database health check failed: ' + type(error).__name__]
    try:
        issues = spending_issues(record['spending'])
        if record['ledger_audit']:
            issues.append('ledger audit requires attention')
        issues.extend(block_issues(record['blocks'], now))
    except Exception as error:
        return record, ['database health rules failed: ' + type(error).__name__]
    return record, issues


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--free-bytes', type=int, help="free space on Docker's data filesystem; leave out when it couldn't be measured")
    parser.add_argument('--reserve-bytes', type=int, required=True)
    parser.add_argument('--certificate-enddate', help="openssl's notAfter value; leave out when there is no certificate")
    parser.add_argument('--host-issue', action='append', default=[], help='a problem pool-compose found on the host')
    parser.add_argument('--containers', required=True, help='docker compose ps -a --format json output: a file, or - for stdin')
    args = parser.parse_args(argv)
    now = utcnow()
    ps_output = sys.stdin.read() if args.containers == '-' else Path(args.containers).read_text()
    issues, stop = disk_issues(args.free_bytes, args.reserve_bytes)
    issues = list(args.host_issue) + issues
    try:
        services, found = container_issues(ps_output)
    except ValueError:
        services, found = {}, ['container states could not be read']
    issues += found
    origin_tls, found = certificate_issues(args.certificate_enddate, now)
    issues += found
    database, found = database_record(os.environ.get('OPENPOOL_DATABASE_DSN'), now.timestamp())
    issues += found
    record = {'checked_at_utc': now.isoformat(), 'free_disk_bytes': args.free_bytes,
              'disk_reserve_bytes': args.reserve_bytes, 'services': services, 'origin_tls': origin_tls,
              'blocks': database.get('blocks'), 'new_work_paused': database.get('new_work_paused'),
              'spending': database.get('spending'), 'ledger_audit': database.get('ledger_audit'),
              'issues': issues, 'stop_collectors': stop, 'external_notifications_configured': False}
    print(json.dumps(record, default=str), flush=True)
    if stop:
        return 3
    return 1 if issues else 0


if __name__ == '__main__':
    sys.exit(main())
