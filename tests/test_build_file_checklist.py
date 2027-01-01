from __future__ import annotations

import contextlib
import copy
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPT_PATH = SKILL_DIR / "scripts" / "build_file_checklist.py"
SPEC = importlib.util.spec_from_file_location("build_file_checklist", SCRIPT_PATH)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def blank_profile() -> dict:
    path = SKILL_DIR / "assets" / "templates" / "client-profile.example.json"
    return json.loads(path.read_text(encoding="utf-8"))


def scoped_profile() -> dict:
    """Synthetic case with earlier questions answered so later batches are visible."""
    profile = blank_profile()
    profile["identity"]["display_name"] = "QK"
    profile["scope"]["lodgment_path"] = "accountant"
    profile["scope"]["residency_status"] = "full-year-resident"
    profile["scope"]["deceased_return"] = False
    profile["records"]["ato_prefill_status"] = "official-agent-prefill"
    profile["records"]["prior_year_return_available"] = True
    profile["records"]["prior_year_noa_available"] = True
    profile["records"]["refund_account_available_to_lodger"] = True
    profile["household"]["had_spouse"] = False
    profile["household"]["dependent_children_count"] = 0
    profile["household"]["private_hospital_cover"] = True
    profile["household"]["private_health_changed_during_year"] = False
    profile["household"]["medicare_exemption_or_entitlement_gap"] = False
    for group in profile.values():
        if isinstance(group, dict):
            for key, value in group.items():
                if value is None:
                    group[key] = False
    return profile


class ChecklistTests(unittest.TestCase):
    def test_blank_profile_asks_a_bounded_batch_without_over_requesting(self) -> None:
        output = MODULE.build(blank_profile())
        batch = self._questions(output)
        self.assertEqual(len(batch), 3)
        self.assertIn("accountant", batch[0])
        self.assertIn("tax-residency", batch[1])
        self.assertIn("deceased", batch[2])
        self.assertIn("additional question(s) remain", output)
        self.assertNotIn("Spouse income-test details |", output)
        self.assertNotIn("Bank interest summaries |", output)

    def test_simple_employee_only_triggers_employment_evidence(self) -> None:
        profile = blank_profile()
        profile["scope"]["residency_status"] = "full-year-resident"
        profile["scope"]["deceased_return"] = False
        profile["records"]["ato_prefill_status"] = "official-agent-prefill"
        profile["records"]["prior_year_return_available"] = True
        profile["records"]["prior_year_noa_available"] = True
        profile["records"]["refund_account_available_to_lodger"] = True
        profile["household"]["had_spouse"] = False
        profile["household"]["dependent_children_count"] = 0
        profile["household"]["private_hospital_cover"] = False
        profile["household"]["private_health_changed_during_year"] = False
        profile["household"]["medicare_exemption_or_entitlement_gap"] = False
        profile["employment"]["has_salary_or_wages"] = True
        profile["employment"]["employers"] = ["Example employer"]
        output = MODULE.build(profile)
        self.assertIn("Tax-ready income statement/payment summary", output)
        self.assertNotIn("Spouse income-test details |", output)
        self.assertNotIn("Private health insurance statement", output)

    def test_wrong_year_is_rejected(self) -> None:
        profile = blank_profile()
        profile["scope"]["tax_year"] = "2024-25"
        with self.assertRaisesRegex(MODULE.ProfileError, "must be 2025-26"):
            MODULE.build(profile)

    def test_newline_in_display_name_is_rejected(self) -> None:
        profile = blank_profile()
        profile["identity"]["display_name"] = "Name\nInjected heading"
        with self.assertRaisesRegex(MODULE.ProfileError, "single line"):
            MODULE.build(profile)

    def test_part_year_residency_creates_review_gate(self) -> None:
        profile = blank_profile()
        profile["scope"]["residency_status"] = "part-year-resident"
        output = MODULE.build(profile)
        self.assertIn("Residency is not confirmed as full-year Australian resident", output)

    def test_unsure_residency_stays_unresolved_without_repeating_the_question(self) -> None:
        profile = scoped_profile()
        profile["scope"]["residency_status"] = "unsure"
        output = MODULE.build(profile)
        self.assertIn("Residency is not confirmed", output)
        self.assertFalse(self._questions(output))

    def test_estimate_only_does_not_request_refund_account(self) -> None:
        profile = scoped_profile()
        profile["scope"]["lodgment_path"] = "estimate-only"
        for value in (False, None):
            profile["records"]["refund_account_available_to_lodger"] = value
            self.assertNotIn("refund-account details", MODULE.build(profile))

    def test_unavailable_evidence_is_follow_up_not_another_request(self) -> None:
        profile = scoped_profile()
        profile["household"].update(had_spouse=True, spouse_income_details_available=False,
                                    private_hospital_cover=False)
        profile["records"].update(ato_prefill_status="not-available", prior_year_return_available=False,
                                  prior_year_noa_available=False, refund_account_available_to_lodger=False)
        output = MODULE.build(profile)
        self.assertFalse(self._questions(output))
        self.assertIn("pre-fill is not available", output)
        self.assertIn("Spouse income-test details are missing", output)
        self.assertIn("refund-account details", output)
        for label in ("Prior-year lodged return", "Prior-year Notice of Assessment", "Super annual statement"):
            row = next(line for line in output.splitlines() if label in line)
            self.assertIn("Unavailable", row)
        self.assertNotIn("| Obtain |", output)
        self.assertNotIn("Answer the intake questions below", output)

    def test_availability_unknown_then_confirmed(self) -> None:
        profile = scoped_profile()
        profile["household"].update(had_spouse=True, spouse_income_details_available=None)
        profile["records"]["refund_account_available_to_lodger"] = None
        profile["super_and_loans"]["super_statement_available"] = None
        batch = self._questions(MODULE.build(profile))
        self.assertEqual(len(batch), 3)
        self.assertIn("income-test amounts", batch[0])
        self.assertIn("refund-account details", batch[1])
        self.assertIn("super statement", batch[2])
        profile["household"]["spouse_income_details_available"] = True
        profile["records"]["refund_account_available_to_lodger"] = True
        profile["super_and_loans"]["super_statement_available"] = True
        output = MODULE.build(profile)
        self.assertFalse(self._questions(output))
        self.assertNotIn("refund-account details", output)
        for label in ("Spouse income-test details", "Super annual statement"):
            row = next(line for line in output.splitlines() if label in line)
            self.assertIn("Confirm/reconcile", row)

    def test_output_is_not_overwritten_without_force(self) -> None:
        profile = blank_profile()
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            profile_path = temp_path / "profile.json"
            output_path = temp_path / "checklist.md"
            profile_path.write_text(json.dumps(profile), encoding="utf-8")
            output_path.write_text("keep", encoding="utf-8")
            # The refusal message is expected; keep it out of the test report.
            with contextlib.redirect_stderr(io.StringIO()) as captured:
                result = MODULE.main(["--profile", str(profile_path), "--out", str(output_path)])
            self.assertEqual(result, 2)
            self.assertIn("refusing to overwrite", captured.getvalue())
            self.assertEqual(output_path.read_text(encoding="utf-8"), "keep")

    def test_named_employers_appear_in_the_income_statement_row(self) -> None:
        profile = blank_profile()
        profile["employment"]["has_salary_or_wages"] = True
        profile["employment"]["employers"] = ["Acme Pty Ltd", "Globex Ltd"]
        output = MODULE.build(profile)
        self.assertIn("each of 2 employer(s): Acme Pty Ltd, Globex Ltd", output)
        self.assertNotIn("Which employers paid salary or wages", output)

    def test_unnamed_employers_become_an_intake_question(self) -> None:
        profile = scoped_profile()
        profile["employment"]["has_salary_or_wages"] = True
        output = MODULE.build(profile)
        self.assertIn("Which employers paid salary or wages", output)

    def test_occupation_drives_the_ato_guide_row(self) -> None:
        profile = blank_profile()
        profile["identity"]["occupation"] = "Software engineer"
        profile["employment"]["has_other_work_related_deductions"] = True
        output = MODULE.build(profile)
        self.assertIn("ATO occupation and industry guide for: Software engineer", output)

    def test_missing_occupation_is_asked_only_when_work_expenses_are_claimed(self) -> None:
        without_claim = MODULE.build(scoped_profile())
        self.assertNotIn("What was the taxpayer's occupation?", without_claim)

        profile = scoped_profile()
        profile["employment"]["works_from_home"] = True
        self.assertIn("What was the taxpayer's occupation?", MODULE.build(profile))

    def test_cross_border_equity_raises_a_review_gate(self) -> None:
        profile = blank_profile()
        profile["employee_share_plans"]["has_ess_rsus_options_or_espp"] = True
        profile["employee_share_plans"]["foreign_employer_or_overseas_workdays"] = True
        output = MODULE.build(profile)
        self.assertIn("foreign employer or overseas workdays", output)
        self.assertIn("overseas-workday calendar", output)

    def test_retained_shares_request_the_cost_base_bridge(self) -> None:
        profile = blank_profile()
        profile["employee_share_plans"]["has_ess_rsus_options_or_espp"] = True
        profile["employee_share_plans"]["retained_shares"] = True
        output = MODULE.build(profile)
        self.assertIn("cost-base bridge", output)

    def test_unknown_ess_sub_facts_become_questions(self) -> None:
        profile = scoped_profile()
        profile["employee_share_plans"]["has_ess_rsus_options_or_espp"] = True
        profile["employee_share_plans"]["had_vest_exercise_or_sale"] = None
        output = MODULE.build(profile)
        self.assertIn("vesting, exercise, or sale events", output)

    def test_pipe_is_escaped_in_cells_but_not_in_the_display_name_line(self) -> None:
        profile = blank_profile()
        profile["identity"]["display_name"] = "Q|K"
        profile["employment"]["has_salary_or_wages"] = True
        profile["employment"]["employers"] = ["Globex | Ltd"]
        output = MODULE.build(profile)
        self.assertIn("Taxpayer display name: Q|K", output)
        self.assertIn(r"Globex \| Ltd", output)

    def test_empty_sections_point_at_the_intake_questions(self) -> None:
        output = MODULE.build(blank_profile())
        self.assertIn("Answer the intake questions below", output)
        self.assertNotIn("No items triggered by the current profile", output)

    @staticmethod
    def _questions(output: str) -> list[str]:
        # The count of deferred questions also starts with a number.
        return [line for line in output.splitlines() if line.partition(". ")[0].isdigit() and ". " in line]

    def test_remaining_count_is_not_an_extra_request(self) -> None:
        self.assertEqual(self._questions("1. First?\n12 additional question(s) remain. Later."),
                         ["1. First?"])

    def test_display_name_does_not_occupy_a_first_batch_slot(self) -> None:
        batch = " ".join(self._questions(MODULE.build(blank_profile())))
        self.assertNotIn("display name or initials", batch)
        # A tax fact takes the slot instead.
        self.assertIn("deceased-estate/final individual return", batch)

    def test_material_questions_outrank_record_hygiene(self) -> None:
        profile = scoped_profile()
        profile["employee_share_plans"]["has_ess_rsus_options_or_espp"] = True
        profile["records"]["prior_year_return_available"] = None
        profile["employee_share_plans"].update(had_vest_exercise_or_sale=None, retained_shares=None,
                                               foreign_employer_or_overseas_workdays=None)
        batch = self._questions(MODULE.build(profile))
        self.assertEqual(len(batch), 3)
        self.assertIn("vesting", batch[0])
        self.assertIn("still held", batch[1])
        self.assertIn("foreign employer", batch[2])
        profile["employee_share_plans"].update(had_vest_exercise_or_sale=True, retained_shares=True,
                                               foreign_employer_or_overseas_workdays=False)
        later = self._questions(MODULE.build(profile))
        self.assertEqual(len(later), 1)
        self.assertIn("prior-year lodged return", later[0].lower())

    def test_each_unknown_has_its_own_slot_across_batches(self) -> None:
        profile = scoped_profile()
        facts = [
            ("investments_and_business", "has_bank_interest", "bank interest"),
            ("investments_and_business", "has_australian_dividends", "Australian dividends"),
            ("investments_and_business", "has_rental_property", "rental property"),
            ("investments_and_business", "has_partnership_or_trust_income", "partnership or trust income"),
            ("super_and_loans", "has_study_or_training_loan", "study or training loan"),
            ("super_and_loans", "has_fhss_release", "First Home Super Saver"),
            ("employment", "has_government_payments", "government payments"),
            ("employment", "works_from_home", "work from home"),
            ("deductions_and_offsets", "has_donations", "donations"),
            ("deductions_and_offsets", "has_carried_forward_tax_losses", "tax losses"),
        ]
        for group, key, _ in facts:
            profile[group][key] = None
        for start in range(0, len(facts), 3):
            before = copy.deepcopy(profile)
            output = MODULE.build(profile)
            self.assertEqual(profile, before)
            batch = self._questions(output)
            expected = facts[start:start + 3]
            self.assertEqual(len(batch), len(expected))
            remaining = len(facts) - start - len(batch)
            if remaining:
                self.assertIn(f"{remaining} additional question(s) remain", output)
            else:
                self.assertNotIn("additional question(s)", output)
            for question, (group, key, topic) in zip(batch, expected):
                self.assertEqual([label for _, _, label in facts if label in question], [topic])
                profile[group][key] = False
        self.assertFalse(self._questions(MODULE.build(profile)))

    def test_batch_stays_bounded_after_reprioritisation(self) -> None:
        profile = blank_profile()
        profile["employee_share_plans"]["has_ess_rsus_options_or_espp"] = True
        output = MODULE.build(profile)
        self.assertLessEqual(len(self._questions(output)), MODULE.MAX_NEXT_QUESTIONS)
        self.assertIn("additional question(s) remain", output)


if __name__ == "__main__":
    unittest.main()
