"""Regression checks on static tables and the distributable file inventory."""
from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_shareable as checks


class PackageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in checks.INSTALL_FILES:
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, self.root / name)

    def findings(self):
        return checks.scan(self.root, as_of=date(2026, 12, 25), install=True)[0]

    def test_routed_files_are_required(self):
        self.assertFalse(self.findings())
        names = re.findall(r"^-\s+\x60(references/[^\x60]+)\x60", (ROOT / "SKILL.md").read_text(), re.M)
        self.assertGreaterEqual(len(names), 6)
        for name in names:
            with self.subTest(name=name):
                self.assertIn(name, checks.REQUIRED_FILES)
                (self.root / name).unlink()
                self.assertIn("missing required file: " + name, self.findings())
                shutil.copyfile(ROOT / name, self.root / name)

    def test_unknowns_are_rejected(self):
        for name in ("references/photo.png", "notes.eml", "profile.json", "note",
                     "references/new.md", "AGENTS.md", ".git/config", ".claude/data"):
            with self.subTest(name=name):
                extra = self.root / name
                extra.parent.mkdir(exist_ok=True)
                extra.write_text("fictional")
                self.assertTrue(self.findings())
                extra.unlink()
                if name.startswith("."):
                    extra.parent.rmdir()
                self.assertFalse(self.findings())

    def test_template_must_stay_blank(self):
        path = self.root / checks.TEMPLATE
        profile = json.loads(path.read_text())
        profile["identity"]["display_name"] = "Example only"
        path.write_text(json.dumps(profile))
        self.assertTrue(any("blank copy" in x for x in self.findings()))

    def test_links_do_not_supply_references(self):
        target = self.root / "references/privacy-and-configuration.md"
        target.unlink()
        target.symlink_to(self.root / "README.md")
        self.assertTrue(any("symbolic link" in f for f in self.findings()))
        self.assertTrue(any("missing required" in f for f in self.findings()))


class StaticTables(unittest.TestCase):
    """Consistency tests on published rows only. No taxpayer inputs or calculator."""
    def setUp(self):
        self.text = (ROOT / "references/fy26-rates-and-thresholds.md").read_text()
        self.rows = [line for line in self.text.splitlines() if line.startswith("| ")]

    def test_bracket_continuity(self):
        for lower, upper, base, rate, next_base, next_rate in (
            (18200, 45000, 0, 16, 4288, 30),
            (45000, 135000, 4288, 30, 31288, 37),
            (135000, 190000, 31288, 37, 51638, 45),
            (0, 135000, 0, 30, 40500, 37),
            (135000, 190000, 40500, 37, 60850, 45),
        ):
            self.assertEqual(100 * (next_base - base), (upper - lower) * rate)
            start = f"${lower+1:,}" if lower else "$0"
            amount = f"${base:,} plus " if base else ""
            self.assertIn(f"| {start}-${upper:,} | {amount}{rate}c for each $1", self.text)
            self.assertIn(f"| ${next_base:,} plus {next_rate}c for each $1 over ${upper:,} |", self.text)

    def test_levy_and_family_example(self):
        for threshold in (28011, 44268):
            self.assertIn(f"${threshold:,} |", self.text)
            self.assertIn(f"phase-in limit ${threshold * 5 // 4:,}", self.text.lower())
        for base in (47238, 61623):
            self.assertIn(f"${base:,} | Add $4,338", self.text)
        adjusted = 47238 + 4338
        self.assertIn(f"T is ${adjusted:,}", self.text)
        self.assertIn(f"zero at ${adjusted * 5 // 4:,}", self.text)

    def test_offsets_and_help(self):
        self.assertIn("$700 less 5c per $1 over $37,500", self.text)
        self.assertIn("$325 less 1.5c per $1 over $45,000", self.text)
        self.assertEqual(70000 - 5 * (45000 - 37500), 32500)
        for maximum, start, end in ((2230,34919,52759), (1602,30994,43810), (2040,33732,50052)):
            self.assertEqual(end - start, 8 * maximum)
            self.assertIn(f"| ${maximum:,} | ${start:,} | ${end:,} |", self.text)
            if maximum != 2230:
                self.assertIn(f"${2*end:,}", self.text)
        self.assertIn("$125,001-$179,285 | $8,700 plus 17%", self.text)
        self.assertIn("$179,286 and over | 10% of total", self.text)
        self.assertEqual((125000 - 67000) * 15, 870000)
        self.assertEqual((17 * 125000 - 870000) // 7, 179285)

    def test_super_thresholds(self):
        self.assertIn("Super guarantee rate: 12%", self.text)
        self.assertIn("$62,500 per quarter", self.text)
        self.assertIn(f"statutory SG ${62500*12//100:,}", self.text)
        self.assertIn("Non-concessional contributions cap: $120,000", self.text)
        for n in (1, 2):
            self.assertIn(f"$1.{100 - 12 * n:02} million", self.text)
