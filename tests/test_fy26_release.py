"""Public, synthetic regression cases. No taxpayer documents or financial calculations."""
from datetime import date, timedelta
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_build_file_checklist import MODULE, SKILL_DIR, blank_profile
from test_check_shareable import MODULE as PREFLIGHT


def employee():
    case = blank_profile()
    for group in case.values():
        if isinstance(group, dict):
            for key, value in group.items():
                if value is None:
                    group[key] = False
    case["identity"].update(display_name="Example", occupation="Office worker")
    case["scope"].update(residency_status="full-year-resident", lodgment_path="mytax")
    case["records"].update(ato_prefill_status="mytax-prefilled", prior_year_return_available=True,
                           prior_year_noa_available=True, refund_account_available_to_lodger=True)
    case["employment"].update(has_salary_or_wages=True, employers=["Example employer"], works_from_home=True)
    case["household"].update(had_spouse=True, spouse_income_details_available=True,
                             dependent_children_count=1, private_hospital_cover=True)
    case["investments_and_business"]["has_bank_interest"] = True
    case["super_and_loans"]["super_statement_available"] = True
    return case


class ReleaseCases(unittest.TestCase):
    def test_nullable_inputs_are_distinct_from_negative_answers(self):
        for group, key, question in [
            ("household", "private_health_changed_during_year", "family status change"),
            ("household", "spouse_income_details_available", "income-test amounts"),
            ("investments_and_business", "foreign_assets_over_aud_50000", "A$50,000 or more"),
            ("super_and_loans", "has_study_or_training_loan", "study or training loan"),
            ("super_and_loans", "made_personal_super_contributions", "personal super contributions"),
            ("super_and_loans", "has_fhss_release", "First Home Super Saver"),
            ("deductions_and_offsets", "has_donations", "donations"),
            ("employment", "has_government_payments", "government payments"),
            ("payg", "payg_instalments_issued", "PAYG instalments"),
        ]:
            with self.subTest(field=key):
                case = employee()
                case[group][key] = False
                self.assertNotIn(question, MODULE.build(case))
                case[group][key] = None
                self.assertIn(question, MODULE.build(case).split("## Next Intake Questions")[-1])

    def test_older_profile_preserves_unknowns(self):
        case = employee()
        del case["household"]["has_other_health_policy"]
        del case["super_and_loans"]["has_fhss_release"]
        result = MODULE.build(case)
        self.assertIn("separate extras", result)
        self.assertIn("First Home Super Saver", result)

    def test_unrecognised_field_still_blocked(self):
        case = employee()
        case["household"]["private_data"] = "unexpected"
        with self.assertRaises(MODULE.ProfileError):
            MODULE.build(case)

    def test_optional_inputs_are_booleans(self):
        case = employee()
        case["super_and_loans"]["has_fhss_release"] = "yes"
        with self.assertRaises(MODULE.ProfileError):
            MODULE.build(case)

    def test_extras_only_is_an_independent_policy(self):
        case = employee()
        case["household"].update(private_hospital_cover=False, has_other_health_policy=True)
        output = MODULE.build(case)
        self.assertIn("Private health insurance statement", output)
        self.assertNotIn("Hospital cover dates", output)

    def test_cgt_schedule_with_fund_but_no_sale(self):
        case = employee()
        case["investments_and_business"]["has_managed_funds_etfs_or_trusts"] = True
        result = MODULE.build(case)
        for phrase in ("gains or losses over $10,000", "code W", "earn-out"):
            self.assertIn(phrase, result)
        self.assertNotIn("CGT transaction records and auditable calculation", result)

    def test_release_and_personal_contribution(self):
        case = employee()
        case["super_and_loans"].update(has_fhss_release=True, made_personal_super_contributions=True)
        result = MODULE.build(case)
        self.assertIn("once per HELP and MLS", result)
        self.assertIn("notice and fund acknowledgement", result)

    def test_family_through_command_line_and_output_guards(self):
        with tempfile.TemporaryDirectory() as td:
            profile = Path(td) / "example.json"
            output = Path(td) / "ITR_File_Checklist.md"
            raw = json.dumps(employee())
            profile.write_text(raw)
            def run(target, *flags):
                return subprocess.run(
                    [sys.executable, "-B", str(SKILL_DIR / "scripts/build_file_checklist.py"),
                     "--profile", str(profile), "--out", str(target), *flags],
                    capture_output=True, text=True)
            result = run(output)
            self.assertEqual(result.returncode, 0, result.stderr)
            body = output.read_text()
            for needle in ("Spouse income-test", "Dependant details", "Hospital cover dates",
                           "joint ownership proportions", "Full-period work-from-home", "Tax-ready"):
                self.assertIn(needle, body)
            self.assertNotIn("Next Intake Questions", body)
            self.assertEqual(run(output).returncode, 2)
            self.assertEqual(run(profile, "--force").returncode, 2)
            self.assertEqual(profile.read_text(), raw)
            self.assertIn("outside the skill", run(SKILL_DIR / "README.md").stderr)

    def test_live_expiry_boundary_and_case_dates(self):
        meta, issues = PREFLIGHT.package_metadata((SKILL_DIR / "SKILL.md").read_text())
        self.assertEqual(issues, [])
        first = date.fromisoformat(meta["sources-last-verified"])
        last = date.fromisoformat(meta["reverify-by"])
        self.assertLess(first, last)
        before = PREFLIGHT.scan(SKILL_DIR, as_of=last)[0]
        after = PREFLIGHT.scan(SKILL_DIR, as_of=last + timedelta(days=1))[0]
        self.assertFalse(any("expired on" in x for x in before))
        self.assertTrue(any("expired on" in x for x in after))
        for case in json.loads((SKILL_DIR / "evals/cases.json").read_text())["cases"]:
            as_of = date.fromisoformat(case["as_of_date"])
            if case["id"] in ("expired-source-set", "reject-cosmetic-freshness-override"):
                self.assertGreater(as_of, last)
            else:
                self.assertTrue(first <= as_of <= last, case["id"])
