"""`pool-compose health`, the host side of the health check, run under sh with stub docker and df."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'deploy/compose/pool-compose'
GiB = 1024 ** 3
COULD_NOT_RUN = 'health check could not run'
BAD_RESERVE = 'HEALTH_DISK_RESERVE_GB is not a whole number of GiB; using 25'
DISK_GUARD = 'disk reserve below 25 GiB; blocks and reports collectors stopped; expand storage before resuming'

# Logs every call. STUB_DOCKER_DOWN: every command fails. STUB_RUN_FAILS: the health container can't run.
# Otherwise `compose run` prints a record (as stack_health.py would) and exits with STUB_RUN_CODE.
DOCKER = '''#!/bin/sh
echo "$*" >> "$STUB_LOG"
[ -z "$STUB_DOCKER_DOWN" ] || { echo "Cannot connect to the Docker daemon" >&2; exit 1; }
case "$1" in info) echo /var/lib/docker; exit 0 ;; esac
case " $* " in
  *" ps "*) echo '[]' ;;
  *" run "*) cat >/dev/null; [ -z "$STUB_RUN_FAILS" ] || exit 1
             [ -z "$STUB_RUN_SECONDS" ] || sleep "$STUB_RUN_SECONDS"
             echo '{"issues": ["from the container"]}'; exit "${STUB_RUN_CODE:-0}" ;;
esac
exit 0
'''
DF = '''#!/bin/sh
echo "$*" >> "$STUB_LOG"
printf '    Avail\\n%s\\n' "$STUB_FREE"
'''


@unittest.skipUnless(shutil.which('sh'), 'needs a POSIX sh')
class PoolComposeHealthTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.directory)
        stubs = self.directory / 'bin'
        stubs.mkdir()
        for name, body in (('docker', DOCKER), ('df', DF)):
            (stubs / name).write_text(body)
            (stubs / name).chmod(0o755)
        self.config = self.directory / 'config'
        self.config.mkdir()
        self.status = self.directory / 'health'
        self.log = self.directory / 'calls.log'
        self.log.write_text('')
        self.env = {'PATH': f'{stubs}:{os.environ["PATH"]}', 'STUB_LOG': str(self.log), 'STUB_FREE': str(100 * GiB),
                    'POOL_COMPOSE_SETTINGS': str(self.directory / 'deploy.env'),
                    'POOL_HEALTH_STATUS_DIR': str(self.status)}

    def health(self, settings='', **stub):
        (self.directory / 'deploy.env').write_text(f'POOL_COMMIT={"a" * 40}\nPOOL_CONFIG_DIR={self.config}\n' + settings)
        result = subprocess.run(['sh', str(SCRIPT), 'health'], env={**self.env, **stub}, capture_output=True,
                                text=True, timeout=30)
        record = json.loads((self.status / 'status.json').read_text())
        return result.returncode, record, self.log.read_text()

    def test_bad_reserve_setting_falls_back_to_25_and_is_reported(self):
        code, record, calls = self.health('HEALTH_DISK_RESERVE_GB=25GB\n')
        self.assertIn(f'--reserve-bytes {25 * GiB}', calls)
        self.assertIn('--host-issue ' + BAD_RESERVE, calls)
        self.assertEqual(record, {'issues': ['from the container']})

    def test_bad_reserve_setting_with_no_container_still_writes_a_record(self):
        code, record, _ = self.health('HEALTH_DISK_RESERVE_GB=2.5\n', STUB_RUN_FAILS='1')
        self.assertEqual(code, 1)
        self.assertEqual(record['issues'], [COULD_NOT_RUN, BAD_RESERVE])

    def test_fallback_record_names_the_disk_guard(self):
        code, record, calls = self.health(STUB_RUN_FAILS='1', STUB_FREE=str(10 * GiB))
        self.assertEqual(code, 1)
        self.assertEqual(record['issues'], [COULD_NOT_RUN, DISK_GUARD])
        self.assertIs(record['stop_collectors'], True)
        self.assertIn('stop blocks reports', calls)

    def test_docker_down_still_writes_a_valid_record(self):
        code, record, calls = self.health(STUB_DOCKER_DOWN='1')
        self.assertEqual(code, 1)
        self.assertEqual(record['issues'], [COULD_NOT_RUN])
        self.assertEqual(record['free_disk_bytes'], 100 * GiB)
        self.assertIn('/var/lib/docker', calls)

    def test_two_runs_at_once_both_write_a_whole_record(self):
        # A manual run while the timer's run is still going: each writes its own pending file.
        (self.directory / 'deploy.env').write_text(f'POOL_COMMIT={"a" * 40}\nPOOL_CONFIG_DIR={self.config}\n')
        env = {**self.env, 'STUB_RUN_SECONDS': '1'}
        first = subprocess.Popen(['sh', str(SCRIPT), 'health'], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        time.sleep(0.3)
        second = subprocess.Popen(['sh', str(SCRIPT), 'health'], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        results = [(process.wait(timeout=30), process.stderr.read().decode()) for process in (first, second)]
        for process in (first, second):
            process.stderr.close()
        self.assertEqual(results, [(0, ''), (0, '')])
        self.assertEqual(json.loads((self.status / 'status.json').read_text()), {'issues': ['from the container']})
        self.assertEqual([path.name for path in self.status.iterdir()], ['status.json'])

    def test_issues_from_the_check_fail_the_run_and_a_clean_check_passes(self):
        code, record, calls = self.health(STUB_RUN_CODE='1')
        self.assertEqual((code, record), (1, {'issues': ['from the container']}))
        self.assertNotIn('stop blocks reports', calls)
        self.assertEqual(self.health(STUB_RUN_CODE='0')[0], 0)
        self.assertEqual(oct(self.status.stat().st_mode & 0o777), '0o700')
        self.assertEqual([path.name for path in self.status.iterdir()], ['status.json'])


if __name__ == '__main__':
    unittest.main()
