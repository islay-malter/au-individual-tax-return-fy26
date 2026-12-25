"""Preflight an Agent Skill folder for privacy, package metadata, and freshness.

Findings are split by severity:

- Blocking findings are privacy, packaging, or freshness problems that make the
  folder unsafe or invalid to share. They set a non-zero exit status.
- Advisories are build artefacts that can simply be deleted. They do not fail
  the check unless --strict is passed.
- Notes are untracked harness-local and vendored directories. A working checkout
  is expected to contain them, and `git archive` excludes untracked state. A
  force-tracked file under one of these directories is blocking because it would
  enter the archive.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path


TEMPLATE = "assets/templates/client-profile.example.json"
# Review the empty template explicitly before updating this fingerprint.
BLANK_TEMPLATE_SHA256 = "8798c8098897cd619db8610eac99a9dda690025cc432d98b996dd763e728e1b4"

REQUIRED_FILES = {
    "LICENSE",
    "README.md",
    "SKILL.md",
    TEMPLATE,
    "references/assessment-and-reconciliation.md",
    "references/evidence-checklists.md",
    "references/intake-questionnaire.md",
    "references/output-templates.md",
    "references/privacy-and-configuration.md",
    "references/client-profile.schema.json",
    "references/fy26-ato-sources.md",
    "references/fy26-rates-and-thresholds.md",
    "scripts/build_file_checklist.py",
    "scripts/check_shareable.py",
}

# Files that may ship but are not required, so the package stays valid on a
# harness that does not read a given interface manifest.
OPTIONAL_FILES = {
    "agents/openai.yaml",
}

INSTALL_FILES = REQUIRED_FILES | OPTIONAL_FILES

# These paths are valid only in developer copies. Never put them in the ZIP.
SOURCE_ONLY = {
    ".gitignore", "AGENTS.md", "CLAUDE.md", "scripts/build_release.py",
    "scripts/validate_evals.py", "evals/cases.json", "evals/runner-design.md",
    "evals/runner/README.md", "evals/tests/__init__.py", "evals/tests/test_runner.py",
    "evals/tests/test_release.py", "evals/tests/support.py", "tests/test_build_file_checklist.py",
    "tests/test_check_shareable.py", "tests/test_fy26_release.py",
    "tests/test_validate_evals.py", "tests/test_release.py",
} | {
    f"evals/runner/{name}.py" for name in
    ("__init__", "checks", "fixtures", "grader", "harness", "merge", "outcomes", "report", "run")
}

# Reference files whose stated verification date must agree with SKILL.md.
SOURCE_DATED_REFERENCES = (
    "references/fy26-rates-and-thresholds.md",
    "references/fy26-ato-sources.md",
)

PACKAGE_METADATA_FIELDS = (
    "package-version",
    "sources-last-verified",
    "reverify-by",
)

SEMVER_PATTERN = re.compile(r"^(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)$")

# Walked but never reported; a repository checkout is expected to contain this.
SILENT_DIRS = {".git"}

# Not walked, and reported as a note rather than an advisory: harness-local or
# vendored state that belongs to a machine rather than to the distributable
# package. These exist in any working checkout and untracked instances are not
# written by `git archive`, so requiring their removal would make --strict
# unpassable. Tracked files beneath them are detected separately and block.
LOCAL_DIRS = {".claude", ".codex", ".agents", "node_modules", ".venv", "venv"}

# Not walked, and reported once per directory rather than once per file.
TRANSIENT_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}

BLOCKED_SUFFIXES = {
    ".pdf",
    ".csv",
    ".tsv",
    ".xls",
    ".xlsx",
    ".doc",
    ".docx",
    ".zip",
}

TEXT_SUFFIXES = {".md", ".json", ".yaml", ".yml", ".py", ".txt"}

PII_PATTERNS = {
    "email-like value": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "TFN-like 9-digit value": re.compile(r"(?<!\d)(?:\d[ -]?){8}\d(?!\d)"),
    "ABN-like 11-digit value": re.compile(r"(?<!\d)(?:\d[ -]?){10}\d(?!\d)"),
    # A 6-digit BSB written 123-456 or 123 456, followed by a 6-10 digit
    # account number. Requiring both parts keeps section and instrument
    # references such as "154-1 to 154-20" out of the results.
    "BSB and account number": re.compile(r"(?<!\d)\d{3}[- ]\d{3}[\s-]?\d{6,10}(?!\d)"),
    "private key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
}


def package_metadata(skill_content: str) -> tuple[dict[str, str], list[str]]:
    metadata: dict[str, str] = {}
    issues: list[str] = []
    frontmatter_match = re.match(r"^---\n(.*?)\n---", skill_content, re.DOTALL)
    if not frontmatter_match:
        return metadata, ["SKILL.md has no valid YAML frontmatter"]

    frontmatter = frontmatter_match.group(1)
    for field in PACKAGE_METADATA_FIELDS:
        field_match = re.search(
            rf"(?m)^  {re.escape(field)}:\s*[\"']?([^\"'\n]+?)[\"']?\s*$",
            frontmatter,
        )
        if field_match:
            metadata[field] = field_match.group(1).strip()
        else:
            issues.append(f"SKILL.md metadata is missing {field}")
    return metadata, issues


def _walk(skill_dir: Path) -> tuple[list[Path], list[str], list[str]]:
    """Return scannable files, skipped local directories, and skipped artefact directories."""
    files: list[Path] = []
    local_dirs: list[str] = []
    transient_dirs: list[str] = []

    def descend(directory: Path) -> None:
        for entry in sorted(directory.iterdir(), key=lambda item: item.name):
            if entry.is_symlink():
                files.append(entry)
                continue
            if entry.is_dir():
                relative = entry.relative_to(skill_dir).as_posix()
                if entry.name in SILENT_DIRS:
                    continue
                if entry.name in LOCAL_DIRS:
                    local_dirs.append(relative)
                    continue
                if entry.name in TRANSIENT_DIRS:
                    transient_dirs.append(relative)
                    continue
                descend(entry)
            else:
                files.append(entry)

    descend(skill_dir)
    return files, local_dirs, transient_dirs


def _tracked_local_files(skill_dir: Path) -> list[str]:
    """Return indexed paths that sit under a skipped harness-local directory."""
    if not (skill_dir / ".git").exists():
        return []
    completed = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=skill_dir,
        check=False,
        capture_output=True,
        text=True,
    )
    if completed.returncode:
        return []
    tracked = completed.stdout.split("\0")
    return sorted(
        path
        for path in tracked
        if path and any(part in LOCAL_DIRS for part in Path(path).parts[:-1])
    )


def scan(
    skill_dir: Path, *, as_of: date | None = None, install: bool = False
) -> tuple[list[str], list[str], list[str]]:
    """Return (blocking findings, advisories, notes) for a skill folder."""
    blocking: list[str] = []
    advisory: list[str] = []
    notes: list[str] = []
    check_date = as_of or date.today()
    if not skill_dir.is_dir():
        return [f"not a directory: {skill_dir}"], [], []

    files, local_dirs, transient_dirs = _walk(skill_dir)

    for relative in local_dirs:
        notes.append(f"untracked harness-local directory, excluded by git archive: {relative}/")
    for relative in _tracked_local_files(skill_dir):
        blocking.append(f"tracked harness-local file would enter git archive: {relative}")
    for relative in transient_dirs:
        advisory.append(f"build artefacts, safe to delete: {relative}/")

    allowed = INSTALL_FILES if install else INSTALL_FILES | SOURCE_ONLY
    if install:
        # Unpacked releases must have exactly the public inventory, even if
        # a directory would normally be skipped in a developer checkout.
        expected = {str(d) for f in INSTALL_FILES for d in Path(f).parents}
        for entry in skill_dir.rglob("*"):
            if not entry.is_symlink() and entry.is_dir():
                rel = entry.relative_to(skill_dir).as_posix()
                if rel not in expected:
                    blocking.append(f"unexpected install directory: {rel}")
    present = {path.relative_to(skill_dir).as_posix() for path in files
               if not path.is_symlink() and path.is_file()}
    if install and "agents/openai.yaml" not in present:
        blocking.append("missing install file: agents/openai.yaml")
    for required in sorted(REQUIRED_FILES - present):
        blocking.append(f"missing required file: {required}")

    for path in sorted(files, key=lambda item: item.as_posix()):
        relative_path = path.relative_to(skill_dir)
        relative = relative_path.as_posix()
        directory_parts = set(relative_path.parts[:-1])
        lower_name = path.name.lower()

        if path.is_symlink():
            if (install or relative != "CLAUDE.md" or str(path.readlink()) != "AGENTS.md"
                    or "AGENTS.md" not in present):
                blocking.append(f"unexpected symbolic link: {relative}")
            continue
        if not path.is_file():
            blocking.append(f"unexpected file type: {relative}")
            continue
        if relative not in allowed and (install or not (
            lower_name == ".ds_store" or path.suffix.lower() == ".pyc"
        )):
            blocking.append(f"unexpected file: {relative}")
        if "config" in directory_parts:
            blocking.append(f"private config directory must not be distributed: {relative}")
        if path.suffix.lower() in BLOCKED_SUFFIXES:
            blocking.append(f"blocked document/archive type: {relative}")
        if lower_name.endswith(".local.json"):
            blocking.append(f"local profile/config file: {relative}")
        if lower_name.startswith(("itr_", "accountant_", "missing_info_")):
            blocking.append(f"generated taxpayer output: {relative}")
        if path.stat().st_size > 5_000_000:
            blocking.append(f"unexpectedly large file (review manually): {relative}")

        if lower_name == ".ds_store" or path.suffix.lower() == ".pyc":
            advisory.append(f"junk file, safe to delete: {relative}")
            continue

        if path.suffix.lower() in TEXT_SUFFIXES:
            try:
                content = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                blocking.append(f"non-UTF-8 text file: {relative}")
                continue
            if relative == TEMPLATE and hashlib.sha256(content.encode()).hexdigest() != BLANK_TEMPLATE_SHA256:
                blocking.append("profile template differs from the reviewed blank copy")
            for label, pattern in PII_PATTERNS.items():
                if pattern.search(content):
                    blocking.append(f"possible {label}: {relative}")

    skill_file = skill_dir / "SKILL.md"
    if "SKILL.md" in present:
        try:
            content = skill_file.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return blocking, advisory, notes
        if "name: au-individual-tax-return-fy26" not in content:
            blocking.append("SKILL.md name is not au-individual-tax-return-fy26")
        if not re.search(r"(?m)^license:\s*MIT\s*$", content):
            blocking.append("SKILL.md license is not MIT")
        if "2024-25" in content:
            blocking.append("SKILL.md contains the prior income year 2024-25")

        metadata, metadata_issues = package_metadata(content)
        blocking.extend(metadata_issues)
        package_version = metadata.get("package-version")
        if package_version and not SEMVER_PATTERN.fullmatch(package_version):
            blocking.append("SKILL.md package-version must use MAJOR.MINOR.PATCH")

        parsed_dates: dict[str, date] = {}
        for field in ("sources-last-verified", "reverify-by"):
            raw_value = metadata.get(field)
            if not raw_value:
                continue
            try:
                parsed_dates[field] = date.fromisoformat(raw_value)
            except ValueError:
                blocking.append(f"SKILL.md {field} must use YYYY-MM-DD")

        verified = parsed_dates.get("sources-last-verified")
        reverify_by = parsed_dates.get("reverify-by")
        if verified and verified > check_date:
            blocking.append(
                f"SKILL.md sources-last-verified {verified.isoformat()} is after check date {check_date.isoformat()}"
            )
        if verified and reverify_by and reverify_by < verified:
            blocking.append("SKILL.md reverify-by is earlier than sources-last-verified")
        if reverify_by and check_date > reverify_by:
            blocking.append(
                "package source verification expired on "
                f"{reverify_by.isoformat()}; revalidate material official sources before sharing"
            )

        if verified:
            blocking.extend(_source_date_findings(skill_dir, verified))

    return blocking, advisory, notes


def _source_date_findings(skill_dir: Path, verified: date) -> list[str]:
    """Reference files must state the same verification date as SKILL.md.

    This makes a metadata-only freshness bump fail the preflight instead of
    silently disagreeing with the reference snapshots it claims to cover.
    """
    issues: list[str] = []
    stamp = verified.isoformat()
    for relative in SOURCE_DATED_REFERENCES:
        path = skill_dir / relative
        if any((skill_dir / parent).is_symlink() for parent in Path(relative).parents) or path.is_symlink() or not path.is_file():
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if stamp not in content:
            issues.append(
                f"{relative} does not state the SKILL.md sources-last-verified date {stamp}; "
                "re-verify the sources and update the reference, or correct the frontmatter"
            )
    return issues


def findings(skill_dir: Path, *, as_of: date | None = None) -> list[str]:
    """Blocking findings only; also inspect the release inventory and contents."""
    return scan(skill_dir, as_of=as_of)[0]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "skill_dir",
        nargs="?",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Skill directory; defaults to the parent of this script directory.",
    )
    parser.add_argument("--install", action="store_true", help="Require the exact release file set.")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat advisories as failures too. Notes never fail the check.",
    )
    args = parser.parse_args(argv)

    skill_dir = args.skill_dir.resolve()
    blocking, advisory, notes = scan(skill_dir, install=args.install)
    failed = bool(blocking) or (args.strict and bool(advisory))

    if args.json:
        print(
            json.dumps(
                {
                    "skill_dir": str(skill_dir),
                    "shareable": not failed,
                    "findings": blocking,
                    "advisories": advisory,
                    "notes": notes,
                },
                indent=2,
            )
        )
        return 1 if failed else 0

    if blocking:
        print("Shareability preflight failed:", file=sys.stderr)
        for issue in blocking:
            print(f"- {issue}", file=sys.stderr)
    elif failed:
        print("Shareability preflight failed under --strict:", file=sys.stderr)
    else:
        print(f"Shareability preflight passed: {skill_dir}")

    if advisory:
        stream = sys.stderr if args.strict else sys.stdout
        print("", file=stream)
        print("Advisories (build artefacts; delete before building an archive):", file=stream)
        for note in advisory:
            print(f"- {note}", file=stream)

    if notes:
        print("")
        print("Notes (expected in a working checkout; git archive excludes them):")
        for note in notes:
            print(f"- {note}")

    if not failed:
        print("")
        print("Review the final archive contents manually before sharing.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
