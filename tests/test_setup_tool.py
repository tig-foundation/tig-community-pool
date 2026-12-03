import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

COMMIT = 'a' * 40
WORKER_COMMIT = 'b' * 40
INSTALLER = b'# the worker installer\n'
SETTINGS = """POOL_TAG=v1.0.0
WORKER_TAG=v1.0.0
POOL_COMMIT={commit}
POOL_HOST=testpool.example.org
API_HOST=testpool-api.example.org
POOL_WALLET=0x7401a5b383963745e2acf5573d903d5933fcbed4
OPERATOR="Jane Operator"
OPENING_REASON="Operator funds held by the new pool wallet at launch"
NETWORK={network}
RUNTIME_VERSION=0.0.8
"""


def load_tool():
    path = Path(__file__).resolve().parents[1] / 'tools' / 'setup.py'
    spec = importlib.util.spec_from_file_location('setup', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fake_fetch(published=True):
    def fetch(url):
        if url.endswith('/info/refs?service=git-upload-pack'):
            line = f'{WORKER_COMMIT} refs/tags/v1.0.0^{{}}\n' if published else ''
            return ('001e# service=git-upload-pack\n0000' + line).encode()
        if url.endswith('/tools/install_worker_v2.py'):
            return INSTALLER
        if url.endswith('ips-v4'):
            return b'173.245.48.0/20\n103.21.244.0/22'
        if url.endswith('ips-v6'):
            return b'2400:cb00::/32\n'
        raise AssertionError('unexpected fetch ' + url)
    return fetch


class SetupToolTests(unittest.TestCase):
    def setUp(self):
        self.tool = load_tool()
        self.temporary = tempfile.TemporaryDirectory()
        root = Path(self.temporary.name)
        self.release = root / 'release'
        self.release.mkdir()
        (self.release / 'BUILD_COMMIT').write_text(COMMIT + '\n')
        self.folder = root / 'config'
        self.folder.mkdir(mode=0o700)
        self.login('database-dsn', 'postgresql://postgres:pw1@db:5432/openpool')
        self.settings = root / 'deploy.env'
        self.write_settings()
        patcher = patch.object(self.tool, 'RELEASE', self.release)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.temporary.cleanup)

    def login(self, name, dsn):
        (self.folder / name).write_text(dsn + '\n')
        (self.folder / name).chmod(0o600)

    def write_settings(self, network='testnet', commit=COMMIT, **changes):
        text = SETTINGS.format(commit=commit, network=network)
        for key, value in changes.items():
            text = '\n'.join(f'{key}={value}' if line.startswith(key + '=') else line for line in text.splitlines()) + '\n'
        self.settings.write_text(text)

    def run_setup(self, published=True):
        return self.tool.setup(self.settings, self.folder, get=fake_fetch(published))

    def read_json(self, name):
        return json.loads((self.folder / name).read_text())

    def env(self, name):
        return self.tool.read_env(self.folder / name)

    def certify(self, hosts=('testpool.example.org', 'testpool-api.example.org')):
        san = self.folder / 'san.ext'
        san.write_text('subjectAltName=' + ','.join('DNS:' + host for host in hosts) + '\n')
        subprocess.run(['openssl', 'x509', '-req', '-in', str(self.folder / 'tls' / 'cloudflare-origin.csr'),
                        '-key', str(self.folder / 'tls' / 'cloudflare-origin.key'), '-days', '365',
                        '-extfile', str(san), '-out', str(self.folder / 'tls' / 'cloudflare-origin.pem')],
                       check=True, capture_output=True)
        san.unlink()

    def test_first_run_writes_every_file_for_testnet(self):
        report = self.run_setup()
        self.assertIn('wrote      service.json', report)
        service = self.read_json('service.json')
        self.assertEqual((service['origin'], service['api_origin'], service['chain_id'], service['build_commit']),
                         ('https://testpool.example.org', 'https://testpool-api.example.org', 84532, COMMIT))
        self.assertEqual(service['custody_network']['token'], '0x3366feee9bbe5b830df9e1fa743828732b13959a')
        self.assertEqual(service['custody_network']['confirmations'], 12)  # from the template, untouched
        self.assertFalse(service['funds_enabled'])
        coordinator = self.read_json('coordinator.json')
        self.assertEqual(coordinator['binary_hosts'], ['testnet-api.tig.foundation', 'media.githubusercontent.com'])
        self.assertEqual(self.env('collector.env')['OPENPOOL_CUSTODY_RPC_URL'], 'https://sepolia.base.org')
        self.assertEqual(self.env('network.env'), {'TIG_API_URL': 'https://testnet-api.tig.foundation', 'CHAIN_ID': '84532',
            'TIG_TOKEN': '0x3366feee9bbe5b830df9e1fa743828732b13959a', 'CUSTODY_POLL_SECONDS': '5',
            'CUSTODY_BATCH_SIZE': '200', 'CUSTODY_RPC_INTERVAL_SECONDS': '0.5',
            'BASE_RPC_URL': 'https://sepolia.base.org'})
        for name in ('owner.env', 'runtime.env', 'collector.env'):
            self.assertEqual(self.env(name)['OPENPOOL_DATABASE_DSN'], 'postgresql://postgres:pw1@db:5432/openpool')
        self.assertEqual(len(self.env('runtime.env')['OPENPOOL_OPERATOR_TOKEN']), 64)
        manifest = self.read_json('release-manifest.json')
        self.assertEqual((manifest['worker']['commit'], manifest['worker']['installer_sha256'], manifest['runtime_version']),
                         (WORKER_COMMIT, hashlib.sha256(INSTALLER).hexdigest(), '0.0.8'))
        self.assertEqual((self.folder / 'install_worker_v2.py').read_bytes(), INSTALLER)
        nginx = (self.folder / 'nginx' / 'pool.conf').read_text()
        self.assertIn('server_name testpool.example.org testpool-api.example.org;', nginx)
        self.assertIn('proxy_pass http://api:18080;', nginx)
        self.assertNotIn('REPLACE_', nginx)
        self.assertIn('    2400:cb00::/32 1;', (self.folder / 'nginx' / '00-cloudflare-peers.conf').read_text())
        modes = {name: (self.folder / name).stat().st_mode & 0o777 for name in (
            'service.json', 'release-manifest.json', 'runtime.env', 'collector.env', 'owner.env', 'tls/cloudflare-origin.key')}
        self.assertEqual(modes, {'service.json': 0o644, 'release-manifest.json': 0o644, 'runtime.env': 0o600,
                                 'collector.env': 0o600, 'owner.env': 0o600, 'tls/cloudflare-origin.key': 0o600})

    def test_running_again_keeps_secrets_and_the_operators_switches(self):
        self.run_setup()
        token = self.env('runtime.env')['OPENPOOL_OPERATOR_TOKEN']
        key = (self.folder / 'tls' / 'cloudflare-origin.key').read_bytes()
        service = self.read_json('service.json')
        service['funds_enabled'] = True
        (self.folder / 'service.json').write_text(json.dumps(service, indent=2) + '\n')
        coordinator = self.read_json('coordinator.json')
        coordinator['submissions_enabled'] = True
        (self.folder / 'coordinator.json').write_text(json.dumps(coordinator, indent=2) + '\n')
        report = self.run_setup()
        self.assertEqual(report.count('kept       tls/cloudflare-origin.key'), 1)
        self.assertTrue(all(line.startswith(('unchanged', 'kept')) for line in report), report)
        self.assertTrue(self.read_json('service.json')['funds_enabled'])
        self.assertTrue(self.read_json('coordinator.json')['submissions_enabled'])
        self.assertEqual(self.env('runtime.env')['OPENPOOL_OPERATOR_TOKEN'], token)
        self.assertEqual((self.folder / 'tls' / 'cloudflare-origin.key').read_bytes(), key)

    def test_mainnet_uses_the_templates_network_values(self):
        self.write_settings(network='mainnet')
        self.run_setup()
        service = self.read_json('service.json')
        self.assertEqual((service['chain_id'], service['custody_rpc_url'], service['custody_trace_rpc_url']),
                         (8453, 'https://mainnet.base.org', 'https://base-rpc.publicnode.com'))
        self.assertEqual(self.read_json('coordinator.json')['binary_hosts'][0], 'mainnet-api.tig.foundation')
        self.assertEqual(self.env('network.env')['CUSTODY_POLL_SECONDS'], '15')
        self.assertEqual(self.env('network.env')['BASE_RPC_URL'], 'https://mainnet.base.org')

    def test_refuses_settings_it_cannot_use(self):
        cases = {
            'NETWORK': ({'network': 'devnet'}, 'NETWORK must be testnet or mainnet'),
            'commit': ({'commit': 'c' * 40}, 'but this image was built from'),
            'wallet': ({'POOL_WALLET': '0x7401A5B383963745E2ACF5573D903D5933FCBED4'}, 'all lower case'),
            'operator': ({'OPERATOR': '"Jane $HOME"'}, 'must not contain'),
            'host': ({'API_HOST': 'testpool.example.org'}, 'two different addresses'),
        }
        for name, (changes, message) in cases.items():
            with self.subTest(name):
                self.write_settings(**changes)
                with self.assertRaisesRegex(self.tool.Problem, message):
                    self.run_setup()
        self.write_settings()
        (self.folder / 'database-dsn').unlink()
        with self.assertRaisesRegex(self.tool.Problem, 'database-dsn must hold the database login'):
            self.run_setup()

    def test_the_pool_name_comes_from_the_settings_with_community_pool_by_default(self):
        self.run_setup()
        self.assertEqual(self.read_json('service.json')['pool_name'], 'Community Pool')
        self.settings.write_text(self.settings.read_text() + 'POOL_NAME="Harbour Pool"\n')
        self.run_setup()
        self.assertEqual(self.read_json('service.json')['pool_name'], 'Harbour Pool')
        service = self.read_json('service.json')
        service['pool_name'] = 'Something Else'
        (self.folder / 'service.json').write_text(json.dumps(service))
        self.assertIn('service.json has a different pool name from POOL_NAME: run setup', self.tool.check(self.settings, self.folder)[0])
        self.settings.write_text(self.settings.read_text() + 'POOL_NAME="<b>Pool</b>"\n')
        with self.assertRaisesRegex(self.tool.Problem, 'POOL_NAME: the pool name must be'):
            self.run_setup()

    def test_refuses_a_worker_tag_that_is_not_published(self):
        with self.assertRaisesRegex(self.tool.Problem, 'is not published'):
            self.run_setup(published=False)

    def test_check_reports_what_is_missing_or_wrong(self):
        problems, _ = self.tool.check(self.settings, self.folder)
        self.assertIn('service.json is missing: run setup', problems)
        self.run_setup()
        problems, notes = self.tool.check(self.settings, self.folder)
        self.assertEqual(problems, ['tls/cloudflare-origin.pem is missing: paste the origin certificate from Cloudflare'])
        self.assertTrue(any('submission.env is missing' in note for note in notes))
        self.certify(hosts=('testpool.example.org',))
        problems, _ = self.tool.check(self.settings, self.folder)
        self.assertEqual(problems, ['the certificate does not cover testpool-api.example.org'])
        self.certify()
        self.assertEqual(self.tool.check(self.settings, self.folder)[0], [])
        service = self.read_json('service.json')
        service['chain_id'] = 8453
        (self.folder / 'service.json').write_text(json.dumps(service))
        self.assertEqual(self.tool.check(self.settings, self.folder)[0], ['service.json is not set for testnet: run setup'])

    def test_one_database_login_unless_the_tables_have_their_own(self):
        self.run_setup()
        self.certify()
        self.assertEqual(self.tool.check(self.settings, self.folder)[0], [])
        self.login('owner-dsn', 'postgresql://openpool_owner:pw2@db:5432/openpool')
        self.assertEqual(self.tool.check(self.settings, self.folder)[0],
                         ['owner.env names a different database login from database-dsn: run setup'])
        self.run_setup()
        self.assertEqual(self.env('owner.env')['OPENPOOL_DATABASE_DSN'], 'postgresql://openpool_owner:pw2@db:5432/openpool')
        self.assertEqual(self.env('runtime.env')['OPENPOOL_DATABASE_DSN'], 'postgresql://postgres:pw1@db:5432/openpool')
        self.assertEqual(self.tool.check(self.settings, self.folder)[0], [])
        self.login('database-dsn', 'postgresql://postgres:changed@db:5432/openpool')
        self.assertEqual(self.tool.check(self.settings, self.folder)[0], [
            'runtime.env names a different database login from database-dsn: run setup',
            'collector.env names a different database login from database-dsn: run setup'])
        (self.folder / 'database-dsn').chmod(0o644)
        self.assertIn('database-dsn should have permissions 600: chmod 600 database-dsn', self.tool.check(self.settings, self.folder)[0])
        (self.folder / 'database-dsn').unlink()
        self.assertIn(f'{self.folder / "database-dsn"} must hold the database login (postgresql://...)',
                      self.tool.check(self.settings, self.folder)[0])

    def test_check_counts_what_pool_compose_found_on_the_server(self):
        self.run_setup()
        self.certify()

        def check(*extra):
            with patch('sys.stdout', new_callable=io.StringIO) as output:
                status = self.tool.main(['--settings', str(self.settings), '--folder', str(self.folder), '--check', *extra])
            return status, output.getvalue()

        self.assertEqual(check(), (0, 'note:    submission.env is missing: the coordinator can run, but submissions '
                                      'stay off until it holds the TIG API key\neverything is in place\n'))
        status, output = check('--host-problem', 'Docker does not use systemd', '--host-note', 'the slice is installed at start')
        self.assertEqual(status, 1)
        self.assertEqual(output.splitlines()[0], 'note:    the slice is installed at start')
        self.assertIn('PROBLEM: Docker does not use systemd', output)
        self.assertTrue(output.endswith('1 problem(s) to fix before starting\n'))


if __name__ == '__main__':
    unittest.main()
