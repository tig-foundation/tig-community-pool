"""The Docker stack's health check: disk guard, containers, certificate and database rules."""
from datetime import datetime, timedelta, timezone
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import stack_health
from stack_health import SERVICES, certificate_issues, container_issues, database_record, disk_issues
from funds_helpers import DatabaseCase

GiB = 1024 ** 3
NOW = datetime(2026, 12, 7, 12, tzinfo=timezone.utc)


def enddate(moment):
    # openssl x509 -enddate prints notAfter=<this>
    return moment.strftime('%b %d %H:%M:%S %Y GMT')


def running(*names, api_health='healthy'):
    return [{'Service': name, 'State': 'running', 'Health': api_health if name == 'api' else ''} for name in names]


class DiskTests(unittest.TestCase):
    def test_disk_guard_trips_below_the_reserve(self):
        issues, stop = disk_issues(24 * GiB, 25 * GiB)
        self.assertIs(stop, True)
        self.assertEqual(issues, ['disk reserve below 25 GiB; blocks and reports collectors stopped; expand storage before resuming'])
        self.assertEqual(disk_issues(26 * GiB, 25 * GiB), ([], False))


class ContainerTests(unittest.TestCase):
    def test_containers_parse_ndjson_and_array(self):
        rows = running('api', 'blocks', 'coordinator')
        ndjson = '\n'.join(json.dumps(row) for row in rows) + '\n'
        self.assertEqual(container_issues(ndjson), container_issues(json.dumps(rows)))
        services, issues = container_issues(ndjson)
        self.assertEqual(services['api'], 'running')
        self.assertEqual(services['nginx'], 'missing')
        self.assertIn('nginx is not running (missing)', issues)
        self.assertEqual(set(services), set(SERVICES))

    def test_unhealthy_api_is_an_issue(self):
        rows = running(*SERVICES, api_health='unhealthy')
        self.assertEqual(container_issues(json.dumps(rows))[1], ['api is running but not healthy (unhealthy)'])
        self.assertEqual(container_issues(json.dumps(running(*SERVICES)))[1], [])

    def test_exited_service_and_empty_output(self):
        rows = running(*SERVICES)
        rows[1] = {'Service': 'blocks', 'State': 'exited', 'Health': ''}
        self.assertEqual(container_issues(json.dumps(rows))[1], ['blocks is not running (exited)'])
        # One-off jobs (init, web-assets) may be listed as exited; they are not checked.
        rows.append({'Service': 'init', 'State': 'exited', 'Health': ''})
        rows[1]['State'] = 'running'
        self.assertEqual(container_issues(json.dumps(rows))[1], [])
        services, issues = container_issues('')
        self.assertEqual(len(issues), len(SERVICES))


    def test_one_off_run_containers_do_not_mask_the_service(self):
        # `docker compose ps -a` also lists `compose run` containers of a service, labelled one-off.
        oneoff = {'Service': 'api', 'State': 'exited', 'Health': '', 'Name': 'openpool-api-run-1a2b3c',
                  'Labels': 'com.docker.compose.oneoff=True,com.docker.compose.service=api'}
        real = running(*SERVICES)
        for rows in (real + [oneoff], [oneoff] + real):
            self.assertEqual(container_issues(json.dumps(rows))[1], [])
        # With only the one-off left, the service itself is missing.
        rows = [row for row in real if row['Service'] != 'api'] + [{**oneoff, 'State': 'running'}]
        self.assertEqual(container_issues(json.dumps(rows))[1], ['api is not running (missing)'])


class CertificateTests(unittest.TestCase):
    def test_certificate_missing_and_expiring(self):
        self.assertEqual(certificate_issues(None, NOW)[1], ['origin certificate not found'])
        soon, issues = certificate_issues(enddate(NOW + timedelta(days=30)), NOW)
        self.assertEqual(issues, ['origin certificate expires in 30 days; renew it'])
        self.assertEqual(soon['remaining_days'], 30)
        self.assertEqual(certificate_issues(enddate(NOW + timedelta(days=90)), NOW)[1], [])

    def test_expired_certificate_says_so(self):
        record, issues = certificate_issues(enddate(NOW - timedelta(days=36)), NOW)
        self.assertEqual(issues, ['origin certificate expired 36 days ago; renew it'])
        self.assertEqual(record['remaining_days'], -36)

    def test_unreadable_end_date_is_an_issue(self):
        self.assertEqual(certificate_issues('not a date', NOW)[1], ['origin certificate end date could not be read'])


class DatabaseUnreachableTests(unittest.TestCase):
    def test_unreachable_database_is_an_issue_not_a_crash(self):
        record, issues = database_record('postgresql://nobody@127.0.0.1:1/x?connect_timeout=2', time.time())
        self.assertEqual(record, {})
        self.assertTrue(issues[0].startswith('database health check failed'), issues)


class DatabaseTests(DatabaseCase):
    def test_healthy_database_has_no_spending_issue(self):
        record, issues = database_record(self.db.dsn, time.time())
        self.assertFalse(any('spending cap' in issue for issue in issues), issues)
        self.assertIsInstance(record['new_work_paused'], bool)
        self.assertEqual(set(record), {'blocks', 'new_work_paused', 'spending', 'ledger_audit'})

    def test_a_failing_rule_keeps_the_record(self):
        # A database answer the rules don't expect is one issue, not a lost record.
        with mock.patch.object(stack_health, 'spending_issues', side_effect=KeyError('window')):
            record, issues = database_record(self.db.dsn, time.time())
        self.assertEqual(set(record), {'blocks', 'new_work_paused', 'spending', 'ledger_audit'})
        self.assertEqual(issues, ['database health rules failed: KeyError'])


class MainTests(unittest.TestCase):
    def run_main(self, free, *, database=({}, []), certificate=NOW + timedelta(days=90), rows=None):
        rows = running(*SERVICES) if rows is None else rows
        with tempfile.TemporaryDirectory() as directory:
            containers = Path(directory) / 'ps.json'
            containers.write_text(json.dumps(rows))
            argv = ['--reserve-bytes', str(25 * GiB), '--containers', str(containers)]
            if free is not None:
                argv += ['--free-bytes', str(free)]
            if certificate:
                argv += ['--certificate-enddate', enddate(certificate)]
            with mock.patch.object(stack_health, 'database_record', return_value=database), \
                    mock.patch.object(stack_health, 'utcnow', return_value=NOW), \
                    contextlib.redirect_stdout(io.StringIO()) as output:
                code = stack_health.main(argv)
        return code, json.loads(output.getvalue())

    def test_main_exit_codes(self):
        code, record = self.run_main(100 * GiB)
        self.assertEqual(code, 0, record['issues'])
        self.assertEqual(record['issues'], [])
        self.assertIs(record['stop_collectors'], False)
        self.assertIs(record['external_notifications_configured'], False)
        code, record = self.run_main(10 * GiB)
        self.assertEqual(code, 3)
        self.assertIs(record['stop_collectors'], True)
        code, record = self.run_main(100 * GiB, database=({}, ['ledger audit requires attention']))
        self.assertEqual(code, 1)
        self.assertEqual(record['issues'], ['ledger audit requires attention'])

    def test_unmeasured_disk_is_an_issue_and_never_trips_the_guard(self):
        # The host couldn't measure free space (for example Docker didn't answer): say so, stop nothing.
        code, record = self.run_main(None)
        self.assertEqual((code, record['issues']), (1, ['free disk space could not be measured']))
        self.assertIsNone(record['free_disk_bytes'])
        self.assertIs(record['stop_collectors'], False)

    def test_host_issues_are_reported_first(self):
        # Problems pool-compose found on the host (for example a bad setting) come through to the record.
        with tempfile.TemporaryDirectory() as directory:
            containers = Path(directory) / 'ps.json'
            containers.write_text(json.dumps(running(*SERVICES)))
            argv = ['--free-bytes', str(100 * GiB), '--reserve-bytes', str(25 * GiB), '--containers', str(containers),
                    '--certificate-enddate', enddate(NOW + timedelta(days=90)), '--host-issue', 'first', '--host-issue', 'second']
            with mock.patch.object(stack_health, 'database_record', return_value=({}, [])), \
                    mock.patch.object(stack_health, 'utcnow', return_value=NOW), \
                    contextlib.redirect_stdout(io.StringIO()) as output:
                code = stack_health.main(argv)
        self.assertEqual((code, json.loads(output.getvalue())['issues']), (1, ['first', 'second']))

    def test_main_reports_a_missing_certificate(self):
        code, record = self.run_main(100 * GiB, certificate=None)
        self.assertEqual((code, record['issues']), (1, ['origin certificate not found']))

    def test_record_has_the_documented_keys(self):
        _, record = self.run_main(100 * GiB, database=({'blocks': {}, 'new_work_paused': False, 'spending': {}, 'ledger_audit': []}, []))
        self.assertEqual(set(record), {'checked_at_utc', 'free_disk_bytes', 'disk_reserve_bytes', 'services', 'origin_tls',
                                       'blocks', 'new_work_paused', 'spending', 'ledger_audit', 'issues', 'stop_collectors',
                                       'external_notifications_configured'})


if __name__ == '__main__':
    unittest.main()
