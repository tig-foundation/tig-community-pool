import hashlib
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

WEB = Path(__file__).resolve().parents[2] / 'pool_manager' / 'pool_v2' / 'web'


def load_tool():
    path = Path(__file__).resolve().parents[2] / 'tools' / 'install_web_assets_v2.py'
    spec = importlib.util.spec_from_file_location('install_web_assets_v2', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def expected_path(name):
    return Path('assets') / hashlib.sha256((WEB / name).read_bytes()).hexdigest() / name


class InstallWebAssetsToolTests(unittest.TestCase):
    def run_tool(self, *argv):
        module = load_tool()
        with patch('sys.stdout', new_callable=io.StringIO) as output, \
                patch('sys.stderr', new_callable=io.StringIO) as errors:
            return module.main(list(argv)), output.getvalue(), errors.getvalue()

    def test_installs_by_fingerprint_keeps_older_files_and_is_safe_to_rerun(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            older = folder / 'assets' / ('0' * 64) / 'app.js'
            older.parent.mkdir(parents=True)
            older.write_text('an earlier release')
            names = ('app.js', 'style.css')
            first = self.run_tool('--into', str(folder))
            self.assertEqual(first, (0, ''.join(f'installed {expected_path(n)}\n' for n in names), ''))
            for name in names:
                installed = folder / expected_path(name)
                self.assertEqual(installed.read_bytes(), (WEB / name).read_bytes())
                self.assertEqual(installed.stat().st_mode & 0o777, 0o644)
                self.assertEqual(installed.parent.stat().st_mode & 0o777, 0o755)
            self.assertEqual(older.read_text(), 'an earlier release')
            second = self.run_tool('--into', str(folder))
            self.assertEqual(second, (0, ''.join(f'already in place {expected_path(n)}\n' for n in names), ''))
            self.assertEqual(sorted(p.name for p in folder.rglob('.*')), [])

    def test_the_page_asks_for_the_installed_files(self):
        from pool_manager.pool_v2.frontend import Frontend
        html = Frontend('https://api.example.org').html
        for name in ('app.js', 'style.css'):
            self.assertIn('/' + str(expected_path(name)), html)

    def test_refuses_a_file_with_the_same_name_but_other_content(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / expected_path('app.js')
            target.parent.mkdir(parents=True)
            target.write_text('tampered')
            code, _output, errors = self.run_tool('--into', folder)
            self.assertEqual(code, 1)
            self.assertIn('exists with different content', errors)
            self.assertEqual(target.read_text(), 'tampered')

    def test_refuses_a_missing_folder(self):
        code, _output, errors = self.run_tool('--into', '/nonexistent/web')
        self.assertEqual((code, errors), (2, '/nonexistent/web is not a folder\n'))


if __name__ == '__main__':
    unittest.main()
