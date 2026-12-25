"""Build one clean install ZIP from the reviewed Git commit. Standard library only."""
from __future__ import annotations

import argparse
import io
import stat
import subprocess
import tempfile
import zipfile
from pathlib import Path

from check_shareable import INSTALL_FILES, scan

ROOT = Path(__file__).resolve().parents[1]
NAME = "au-individual-tax-return-fy26"


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=ROOT)


def verify_archive(blob: bytes, commit: str) -> None:
    """Refuse any unlisted entry, link, duplicate or change from the Git blobs."""
    prefix = NAME + "/"
    files = {prefix + f for f in INSTALL_FILES}
    dirs = {p.as_posix() + "/" for f in files for p in Path(f).parents if p != Path(".")}
    with zipfile.ZipFile(io.BytesIO(blob)) as z, tempfile.TemporaryDirectory() as tmp:
        names = z.namelist()
        if len(names) != len(set(names)) or set(names) != files | dirs:
            raise ValueError("unexpected release inventory")
        for entry in z.infolist():
            if entry.is_dir():
                if entry.file_size or stat.S_ISLNK(entry.external_attr >> 16):
                    raise ValueError("invalid directory entry")
                continue
            rel = entry.filename[len(prefix):]
            # Git stores ordinary files with zero Unix mode on some hosts.
            mode = entry.external_attr >> 16
            if mode not in (0, stat.S_IFREG | 0o644) or entry.file_size > 5_000_000:
                raise ValueError(f"invalid release file: {rel}")
            data = z.read(entry)
            if data != git("show", f"{commit}:{rel}"):
                raise ValueError(f"changed release file: {rel}")
            path = Path(tmp) / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        blocking, advisories, _ = scan(Path(tmp), install=True)
        if blocking or advisories:
            raise ValueError("\n".join(blocking + advisories))


def build(output: Path) -> None:
    if ROOT in output.resolve().parents:
        raise ValueError("write the release outside the repository")
    if git("status", "--porcelain"):
        raise ValueError("build from a clean checkout of the reviewed commit")
    problems, advisories, _ = scan(ROOT)
    if problems or advisories:
        raise ValueError("\n".join(problems + advisories))
    commit = git("rev-parse", "HEAD").decode().strip()
    blob = git("archive", "--format=zip", f"--prefix={NAME}/", commit, "--", *sorted(INSTALL_FILES))
    verify_archive(blob, commit)
    with output.open("xb") as file:
        file.write(blob)
    print(f"Verified {len(INSTALL_FILES)} install files from {commit} in {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    try:
        build(parser.parse_args().output)
    except (OSError, ValueError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
        parser.error(str(error))
