#!/usr/bin/env python3
"""Write the pool's settings files from the operator's one deploy settings file.

From the deploy settings file (tags, addresses, wallet, operator, network) and
database-dsn, the one line saying how to reach the database (plus owner-dsn,
if the tables have a login of their own), this writes into the settings folder:

  network.env                     the chosen network's values, for docker compose
  service.json, coordinator.json  the release's templates, filled in
  runtime.env, collector.env      the programs' database login (and operator token)
  owner.env                       the tables' database login, for the init job
  release-manifest.json           the release pair, built from the two tags
  install_worker_v2.py            the worker installer at the worker tag
  nginx/pool.conf                 the release's nginx template, filled in
  nginx/00-cloudflare-peers.conf  Cloudflare's current addresses
  tls/cloudflare-origin.key/.csr  a key and certificate request, if there is no key yet

It never replaces a secret that exists (the operator token, the certificate
key), and keeps the values the operator changes later (the on/off switches
and other settings it doesn't own). Run it again after changing the deploy
settings or after an upgrade. With --check it changes nothing and reports
whether everything is in place for the pool to start.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from openpool import releases
from openpool.chain import Network
from openpool.frontend import DEFAULT_POOL_NAME, pool_name

RELEASE = Path(__file__).resolve().parents[1]
TEMPLATES = RELEASE / 'deploy' / 'templates'
SETTINGS_FOLDER = '/etc/openpool'   # where the containers see the files

NETWORKS = {
    'mainnet': {
        'tig_api_url': 'https://mainnet-api.tig.foundation', 'chain_id': 8453,
        'token': '0x0c03ce270b4826ec62e7dd007f0b716068639f7b',
        'api_rpc_url': 'https://mainnet.base.org', 'api_trace_rpc_url': 'https://base-rpc.publicnode.com',
        'custody_rpc_url': 'https://mainnet.base.org',
        'custody_poll_seconds': '15', 'custody_batch_size': '100', 'custody_rpc_interval_seconds': '1'},
    'testnet': {
        'tig_api_url': 'https://testnet-api.tig.foundation', 'chain_id': 84532,
        'token': '0x3366feee9bbe5b830df9e1fa743828732b13959a',
        'api_rpc_url': 'https://base-sepolia-rpc.publicnode.com',
        'api_trace_rpc_url': 'https://base-sepolia-rpc.publicnode.com',
        'custody_rpc_url': 'https://sepolia.base.org',
        'custody_poll_seconds': '5', 'custody_batch_size': '200', 'custody_rpc_interval_seconds': '0.5'},
}
REQUIRED = ('POOL_TAG', 'WORKER_TAG', 'POOL_COMMIT', 'POOL_HOST', 'API_HOST', 'POOL_WALLET',
            'OPERATOR', 'OPENING_REASON', 'NETWORK', 'RUNTIME_VERSION')
TAG = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}')
HOST = re.compile(r'(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}')
WORKER_GIT = releases.WORKER_REPOSITORY
WORKER_RAW = 'https://raw.githubusercontent.com/tig-foundation/tig-community-pool-worker/refs/tags/{tag}/tools/install_worker_v2.py'
CLOUDFLARE = ('https://www.cloudflare.com/ips-v4', 'https://www.cloudflare.com/ips-v6')


class Problem(Exception):
    pass


def fetch(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'openpool-setup'})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def read_settings(path):
    """KEY=VALUE lines, as the shell and docker compose read them (optional quotes)."""
    values = {}
    for number, line in enumerate(Path(path).read_text().splitlines(), 1):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        key, separator, value = line.partition('=')
        if not separator or not re.fullmatch(r'[A-Z_][A-Z0-9_]*', key):
            raise Problem(f'deploy settings line {number} is not KEY=VALUE: {line}')
        if len(value) >= 2 and value[0] == value[-1] and value[0] in '"\'':
            value = value[1:-1]
        values[key] = value
    return values


def check_settings(settings):
    missing = [key for key in REQUIRED if not settings.get(key)]
    if missing:
        raise Problem('the deploy settings file is missing ' + ', '.join(missing))
    if settings['NETWORK'] not in NETWORKS:
        raise Problem('NETWORK must be testnet or mainnet, not ' + settings['NETWORK'])
    for key in ('POOL_TAG', 'WORKER_TAG'):
        if not TAG.fullmatch(settings[key]):
            raise Problem(f'{key} is not a release tag: {settings[key]}')
    if not re.fullmatch(r'[0-9a-f]{40}', settings['POOL_COMMIT']):
        raise Problem('POOL_COMMIT must be the full 40-character commit')
    built = (RELEASE / 'BUILD_COMMIT').read_text().strip()
    if settings['POOL_COMMIT'] != built:
        raise Problem(f'POOL_COMMIT is {settings["POOL_COMMIT"]}, but this image was built from {built}')
    for key in ('POOL_HOST', 'API_HOST'):
        if not HOST.fullmatch(settings[key]):
            raise Problem(f'{key} must be a lower-case web address such as pool.example.org, not {settings[key]}')
    if settings['POOL_HOST'] == settings['API_HOST']:
        raise Problem('POOL_HOST and API_HOST must be two different addresses')
    if not re.fullmatch(r'0x[0-9a-f]{40}', settings['POOL_WALLET']):
        raise Problem('POOL_WALLET must be 0x followed by 40 characters, all lower case')
    if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', settings['RUNTIME_VERSION']):
        raise Problem('RUNTIME_VERSION must be a dotted version such as 0.0.8')
    for key in ('OPERATOR', 'OPENING_REASON'):
        if any(character in settings[key] for character in '#&$"\\'):
            raise Problem(f'{key} must not contain # & $ " or \\')
    try:
        pool_name(settings.setdefault('POOL_NAME', DEFAULT_POOL_NAME))
    except ValueError as error:
        raise Problem(f'POOL_NAME: {error}') from None


def merged(template, current, owned):
    """The template's fields, with the current file's values kept, then the owned values set."""
    result = {}
    for key, value in template.items():
        result[key] = current.get(key, value)
    for key, value in current.items():
        result.setdefault(key, value)
    for key, value in owned.items():
        if isinstance(value, dict):
            nested = dict(template.get(key) or {})
            nested.update(current.get(key) or {})
            nested.update(value)
            result[key] = nested
        else:
            result[key] = value
    return result


def env_lines(template, values):
    out = []
    for line in template.splitlines():
        key = line.partition('=')[0]
        out.append(f'{key}={values[key]}' if not line.startswith('#') and key in values else line)
    return '\n'.join(out) + '\n'


def read_env(path):
    return read_settings(path) if path.exists() else {}


def worker_commit(tag, get):
    refs = get(WORKER_GIT + '/info/refs?service=git-upload-pack').decode('utf-8', 'replace')
    found = dict((ref, sha) for sha, ref in re.findall(r'([0-9a-f]{40}) (refs/tags/[^\s\x00]+)', refs))
    commit = found.get(f'refs/tags/{tag}^{{}}') or found.get(f'refs/tags/{tag}')
    if not commit:
        raise Problem(f'the worker tag {tag} is not published at {WORKER_GIT}; members could not install it')
    return commit


def cloudflare_peers(get):
    networks = []
    for url in CLOUDFLARE:
        networks += get(url).decode().split()
    if not networks or not all(re.fullmatch(r'[0-9a-f.:]+/[0-9]+', item) for item in networks):
        raise Problem("Cloudflare's address list was empty or not understood")
    lines = ['# Cloudflare edge networks, fetched by setup. Run setup again to refresh them.',
             'real_ip_header CF-Connecting-IP;']
    lines += [f'set_real_ip_from {item};' for item in networks]
    lines += ['geo $realip_remote_addr $openpool_cloudflare_peer {', '    default 0;']
    lines += [f'    {item} 1;' for item in networks]
    lines += ['}']
    return '\n'.join(lines) + '\n'


def write(path, content, mode, report):
    label = path.name if path.parent.name not in ('nginx', 'tls') else path.parent.name + '/' + path.name
    data = content if isinstance(content, bytes) else content.encode()
    if path.exists() and path.read_bytes() == data:
        os.chmod(path, mode)
        report.append(f'unchanged  {label}')
        return
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix='.' + path.name + '.')
    try:
        with os.fdopen(descriptor, 'wb') as handle:
            handle.write(data)
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    except BaseException:
        os.unlink(temporary)
        raise
    report.append(f'wrote      {label}')


def database_logins(folder):
    """The pool's database logins: (programs, tables).

    database-dsn is how the stack reaches the database: one postgresql://
    line, used by the programs and, unless owner-dsn exists, also by the init
    job that creates and updates the tables. An operator who gives table
    changes a login of its own puts that one in owner-dsn.
    """
    def login(name):
        path = Path(folder) / name
        text = path.read_text().strip() if path.exists() else ''
        if not text.startswith('postgresql://'):
            raise Problem(f'{path} must hold the database login (postgresql://...) before setup can run')
        return text
    programs = login('database-dsn')
    return programs, login('owner-dsn') if (Path(folder) / 'owner-dsn').exists() else programs


def setup(settings_file, folder, get=fetch):
    settings = read_settings(settings_file)
    check_settings(settings)
    net = NETWORKS[settings['NETWORK']]
    folder = Path(folder)
    runtime_dsn, owner_dsn = database_logins(folder)
    (folder / 'nginx').mkdir(mode=0o755, exist_ok=True)
    (folder / 'tls').mkdir(mode=0o700, exist_ok=True)
    report = []

    write(folder / 'network.env', ''.join(f'{key}={value}\n' for key, value in (
        ('TIG_API_URL', net['tig_api_url']), ('CHAIN_ID', net['chain_id']), ('TIG_TOKEN', net['token']),
        ('CUSTODY_POLL_SECONDS', net['custody_poll_seconds']), ('CUSTODY_BATCH_SIZE', net['custody_batch_size']),
        ('CUSTODY_RPC_INTERVAL_SECONDS', net['custody_rpc_interval_seconds']),
        ('BASE_RPC_URL', net['custody_rpc_url']))), 0o644, report)

    def json_file(name, owned):
        path = folder / name
        current = json.loads(path.read_text()) if path.exists() else {}
        template = json.loads((TEMPLATES / (name + '.example')).read_text())
        write(path, json.dumps(merged(template, current, owned), indent=2) + '\n', 0o644, report)

    template = json.loads((TEMPLATES / 'service.json.example').read_text())
    json_file('service.json', {
        'origin': 'https://' + settings['POOL_HOST'], 'api_origin': 'https://' + settings['API_HOST'],
        'pool_name': settings['POOL_NAME'], 'chain_id': net['chain_id'], 'pool_player_id': settings['POOL_WALLET'], 'tig_api_url': net['tig_api_url'],
        'custody_network': {'chain_id': net['chain_id'], 'token': net['token'], 'custody': settings['POOL_WALLET']},
        'custody_rpc_url': net['api_rpc_url'], 'custody_trace_rpc_url': net['api_trace_rpc_url'],
        'build_commit': settings['POOL_COMMIT'],
        'release_manifest_file': template['release_manifest_file'], 'worker_installer_file': template['worker_installer_file']})
    template = json.loads((TEMPLATES / 'coordinator.json.example').read_text())
    tig_host = net['tig_api_url'].removeprefix('https://')
    json_file('coordinator.json', {
        'tig_api_url': net['tig_api_url'], 'pool_player_id': settings['POOL_WALLET'],
        'public_origin': 'https://' + settings['API_HOST'], 'release_manifest_file': template['release_manifest_file'],
        'binary_hosts': [tig_host if host.endswith('-api.tig.foundation') else host for host in template['binary_hosts']]})

    token = read_env(folder / 'runtime.env').get('OPENPOOL_OPERATOR_TOKEN', '')
    if not (32 <= len(token) <= 128) or token.startswith('REPLACE_'):
        token = secrets.token_hex(32)
    write(folder / 'runtime.env', env_lines((TEMPLATES / 'runtime.env.example').read_text(), {
        'OPENPOOL_DATABASE_DSN': runtime_dsn, 'OPENPOOL_OPERATOR_TOKEN': token}), 0o600, report)
    write(folder / 'collector.env', env_lines((TEMPLATES / 'collector.env.example').read_text(), {
        'OPENPOOL_DATABASE_DSN': runtime_dsn, 'OPENPOOL_CUSTODY_RPC_URL': net['custody_rpc_url']}), 0o600, report)
    write(folder / 'owner.env', '# Root-owned 0600. The login that creates and updates the tables, for the init job only.\n'
          f'OPENPOOL_DATABASE_DSN={owner_dsn}\n', 0o600, report)

    installer = get(WORKER_RAW.format(tag=settings['WORKER_TAG']))
    manifest = {
        'manifest_version': 1, 'api_version': '2.0',
        'pool': {'repository': releases.POOL_REPOSITORY, 'commit': settings['POOL_COMMIT'], 'tag': settings['POOL_TAG']},
        'worker': {'repository': WORKER_GIT, 'commit': worker_commit(settings['WORKER_TAG'], get),
                   'tag': settings['WORKER_TAG'], 'state_version': 1,
                   'installer_sha256': hashlib.sha256(installer).hexdigest()},
        'runtime_version': settings['RUNTIME_VERSION']}
    releases.validate(manifest, settings['POOL_COMMIT'], installer)
    write(folder / 'install_worker_v2.py', installer, 0o644, report)
    write(folder / 'release-manifest.json', json.dumps(manifest, indent=2) + '\n', 0o644, report)

    nginx = (TEMPLATES / 'nginx.conf.example').read_text()
    nginx = (nginx.replace('REPLACE_POOL_HOSTNAME', settings['POOL_HOST']).replace('REPLACE_POOL_API_HOSTNAME', settings['API_HOST'])
             .replace('http://127.0.0.1:18080', 'http://api:18080'))
    write(folder / 'nginx' / 'pool.conf', nginx, 0o644, report)
    write(folder / 'nginx' / '00-cloudflare-peers.conf', cloudflare_peers(get), 0o644, report)

    key, csr = folder / 'tls' / 'cloudflare-origin.key', folder / 'tls' / 'cloudflare-origin.csr'
    if key.exists():
        report.append('kept       tls/cloudflare-origin.key')
    else:
        subprocess.run(['openssl', 'req', '-new', '-newkey', 'rsa:2048', '-nodes', '-subj', '/CN=' + settings['POOL_HOST'],
                        '-keyout', str(key), '-out', str(csr)], check=True, capture_output=True)
        os.chmod(key, 0o600)
        os.chmod(csr, 0o644)
        report.append('wrote      tls/cloudflare-origin.key and tls/cloudflare-origin.csr')
    return report


def check(settings_file, folder):
    """What is missing or wrong, without changing anything: (problems, notes)."""
    problems, notes = [], []
    folder = Path(folder)
    try:
        settings = read_settings(settings_file)
        check_settings(settings)
    except Problem as error:
        return [str(error)], notes
    net = NETWORKS[settings['NETWORK']]

    def load(name):
        path = folder / name
        if not path.exists():
            problems.append(f'{name} is missing: run setup')
            return None
        text = path.read_text()
        if 'REPLACE_' in text or 'PASTE_' in text:
            problems.append(f'{name} still has a REPLACE_ or PASTE_ placeholder')
        return text

    for name, mode in (('service.json', 0o644), ('coordinator.json', 0o644), ('release-manifest.json', 0o644),
                       ('install_worker_v2.py', 0o644), ('network.env', 0o644), ('runtime.env', 0o600),
                       ('collector.env', 0o600), ('owner.env', 0o600), ('nginx/pool.conf', 0o644),
                       ('nginx/00-cloudflare-peers.conf', 0o644), ('tls/cloudflare-origin.key', 0o600),
                       ('database-dsn', 0o600), ('owner-dsn', 0o600)):
        if (folder / name).exists() and (folder / name).stat().st_mode & 0o777 != mode:
            problems.append(f'{name} should have permissions {mode:o}: ' + (f'chmod {mode:o} {name}' if name.endswith('-dsn') else 'run setup'))

    service = load('service.json')
    if service is not None:
        try:
            value = json.loads(service)
            if value.get('build_commit') != settings['POOL_COMMIT']:
                problems.append('service.json names a different release: run setup')
            if (value.get('chain_id'), value.get('tig_api_url')) != (net['chain_id'], net['tig_api_url']):
                problems.append(f'service.json is not set for {settings["NETWORK"]}: run setup')
            if value.get('pool_name', DEFAULT_POOL_NAME) != settings['POOL_NAME']:
                problems.append('service.json has a different pool name from POOL_NAME: run setup')
            for flag in ('funds_enabled', 'work_enabled', 'settlement_enabled', 'require_pilot_limits'):
                if type(value.get(flag, False)) is not bool:
                    problems.append(f'service.json: {flag} must be true or false')
            Network(**value['custody_network'])
        except (ValueError, KeyError, TypeError) as error:
            problems.append(f'service.json is not valid: {error}')
    coordinator = load('coordinator.json')
    if coordinator is not None:
        try:
            value = json.loads(coordinator)
            if value.get('tig_api_url') != net['tig_api_url']:
                problems.append(f'coordinator.json is not set for {settings["NETWORK"]}: run setup')
        except ValueError as error:
            problems.append(f'coordinator.json is not valid: {error}')
    manifest, installer = load('release-manifest.json'), folder / 'install_worker_v2.py'
    if manifest is not None and installer.exists():
        try:
            value = releases.validate(json.loads(manifest), settings['POOL_COMMIT'], installer.read_bytes())
            if (value['pool']['tag'], value['worker']['tag'], value['runtime_version']) != (
                    settings['POOL_TAG'], settings['WORKER_TAG'], settings['RUNTIME_VERSION']):
                problems.append('release-manifest.json names other tags or runtime version: run setup')
        except ValueError as error:
            problems.append(f'release-manifest.json is not accepted by the pool: {error}')
    elif not installer.exists():
        problems.append('install_worker_v2.py is missing: run setup')
    for name in ('runtime.env', 'collector.env', 'owner.env', 'network.env', 'nginx/pool.conf', 'nginx/00-cloudflare-peers.conf'):
        load(name)
    runtime = read_env(folder / 'runtime.env')
    if runtime and not 32 <= len(runtime.get('OPENPOOL_OPERATOR_TOKEN', '')) <= 128:
        problems.append('runtime.env has no usable operator token: run setup')
    try:
        logins = database_logins(folder)
    except Problem as error:
        problems.append(str(error).replace(' before setup can run', ''))
    else:
        for name, login in (('runtime.env', logins[0]), ('collector.env', logins[0]), ('owner.env', logins[1])):
            written = read_env(folder / name).get('OPENPOOL_DATABASE_DSN')
            if written is not None and written != login:
                problems.append(f'{name} names a different database login from database-dsn: run setup')
    if read_env(folder / 'collector.env').get('OPENPOOL_CUSTODY_RPC_URL', net['custody_rpc_url']) != net['custody_rpc_url']:
        problems.append(f'collector.env is not set for {settings["NETWORK"]}: run setup')

    key, pem = folder / 'tls' / 'cloudflare-origin.key', folder / 'tls' / 'cloudflare-origin.pem'
    if not key.exists():
        problems.append('tls/cloudflare-origin.key is missing: run setup')
    elif not pem.exists():
        problems.append('tls/cloudflare-origin.pem is missing: paste the origin certificate from Cloudflare')
    else:
        def openssl(*arguments):
            return subprocess.run(['openssl', *arguments], capture_output=True, text=True)
        if openssl('x509', '-in', str(pem), '-noout', '-pubkey').stdout != openssl('pkey', '-in', str(key), '-pubout').stdout:
            problems.append('tls/cloudflare-origin.pem is not the certificate for tls/cloudflare-origin.key')
        names = openssl('x509', '-in', str(pem), '-noout', '-ext', 'subjectAltName').stdout
        for host in (settings['POOL_HOST'], settings['API_HOST']):
            if 'DNS:' + host not in names:
                problems.append(f'the certificate does not cover {host}')
        if openssl('x509', '-in', str(pem), '-noout', '-checkend', str(30 * 86400)).returncode != 0:
            problems.append('the certificate expires within 30 days')
    if not (folder / 'submission.env').exists():
        notes.append('submission.env is missing: the coordinator can run, but submissions stay off until it holds the TIG API key')
    return problems, notes


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--settings', type=Path, required=True, help='the deploy settings file')
    parser.add_argument('--folder', type=Path, required=True, help='the settings folder to write into')
    parser.add_argument('--check', action='store_true', help='change nothing; report what is missing or wrong')
    # What pool-compose found on the server itself (Docker, systemd), which this
    # container cannot see, so the check reports everything in one list.
    parser.add_argument('--host-problem', action='append', default=[], help=argparse.SUPPRESS)
    parser.add_argument('--host-note', action='append', default=[], help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    os.umask(0o077)
    if args.check:
        problems, notes = check(args.settings, args.folder)
        problems, notes = args.host_problem + problems, args.host_note + notes
        for line in notes:
            print('note:    ' + line)
        for line in problems:
            print('PROBLEM: ' + line)
        print('everything is in place' if not problems else f'{len(problems)} problem(s) to fix before starting')
        return 1 if problems else 0
    try:
        report = setup(args.settings, args.folder)
    except Problem as error:
        print('setup stopped: ' + str(error), file=sys.stderr)
        return 2
    for line in report:
        print(line)
    csr = args.folder / 'tls' / 'cloudflare-origin.csr'
    if not (args.folder / 'tls' / 'cloudflare-origin.pem').exists() and csr.exists():
        print('\nNo certificate yet. Paste this request into Cloudflare to get the origin certificate:\n')
        print(csr.read_text(), end='')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
