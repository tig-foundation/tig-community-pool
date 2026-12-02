#!/usr/bin/env python3
"""Copy this release's website style and script files to where the web server serves them.

Each file goes into <folder>/assets/<fingerprint>/<name>, using the same
fingerprint the pool's page asks for. Files from earlier releases are never
removed, so pages people already have open keep working after an upgrade.
Repeating it is safe: files already in place are left as they are.
"""

import argparse
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pool_manager.pool_v2.frontend import Frontend


def install(folder):
    # The page is built from the same files, so its fingerprints match these.
    assets = Frontend('https://localhost').assets
    results = []
    for name, (digest, content, _media_type) in sorted(assets.items()):
        relative = Path('assets') / digest / name
        target = folder / relative
        if target.exists():
            if target.read_bytes() != content:
                raise RuntimeError(f'{relative} exists with different content')
            results.append(f'already in place {relative}')
            continue
        # Readable by the web server's own account, whatever the umask.
        for directory in (folder / 'assets', target.parent):
            directory.mkdir(exist_ok=True)
            directory.chmod(0o755)
        descriptor, temporary = tempfile.mkstemp(dir=target.parent, prefix='.' + name + '.')
        try:
            with os.fdopen(descriptor, 'wb') as handle:
                handle.write(content)
            os.chmod(temporary, 0o644)
            os.replace(temporary, target)
        except BaseException:
            os.unlink(temporary)
            raise
        results.append(f'installed {relative}')
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--into', required=True, type=Path, help='the web server folder that holds assets/')
    args = parser.parse_args(argv)
    if not args.into.is_dir():
        print(f'{args.into} is not a folder', file=sys.stderr)
        return 2
    try:
        for line in install(args.into):
            print(line)
    except RuntimeError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
