"""Disposable history for integration tests, including source ZIP users."""
from contextlib import contextmanager
from pathlib import Path
import shutil
import subprocess
import tempfile

from scripts.check_shareable import INSTALL_FILES


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root, text=True).strip()


def snapshot(root):
    git(root, "add", ".")
    commit = git(root, "-c", "user.name=Fixture", "-c", "user.email=fixture@localhost",
                 "commit-tree", git(root, "write-tree"), "-m", "synthetic fixture")
    git(root, "update-ref", "HEAD", commit)
    return commit


@contextmanager
def fixture_repo():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        git(root, "init", "--quiet")
        for rel in INSTALL_FILES:
            (root / rel).parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(Path(__file__).resolve().parents[2] / rel, root / rel)
        snapshot(root)
        yield root
