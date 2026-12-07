"""Whether the paired worker checkout speaks the pool's current API paths.

The pool serves its API at /api/...; worker releases before that change call
/api/v2/... and cannot drive the pool. Tests that run the real worker skip
themselves until the paired worker release is updated.
"""

from pathlib import Path

OLD_PATH = "/api/v2/"
NOT_PAIRED = "the paired worker still calls /api/v2; re-enable with the worker release that calls /api"


def speaks_current_api(checkout):
    if not checkout:
        return False
    root = Path(checkout)
    files = sorted((root / "worker_v2").glob("*.py")) + [root / "tools" / "install_worker_v2.py"]
    return not any(path.is_file() and OLD_PATH in path.read_text(errors="replace") for path in files)
