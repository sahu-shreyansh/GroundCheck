import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from groundcheck import evaluate


ROOT = Path(__file__).resolve().parents[1]


class GroundingTests(unittest.TestCase):
    def test_examples(self):
        cases = {
            "supported": ("grounded", [
                ("At pickup, a photo ID is required.", "supported", "A photo ID is required at pickup."),
            ]),
            "unsupported": ("not_established", [
                ("The desk sends a reminder by text.", "unsupported", None),
            ]),
            "mixed": ("partially_grounded", [
                ("The collection desk holds parcels for 5 days.", "supported",
                 "The collection desk holds parcels for 5 days."),
                ("Returns are accepted within 14 days.", "contradicted",
                 "Returns are accepted within 30 days."),
                ("The desk offers a free extension.", "unsupported", None),
            ]),
        }
        for name, (overall, expected) in cases.items():
            with self.subTest(name=name):
                path = ROOT / "examples" / f"{name}.json"
                report = evaluate(**json.loads(path.read_text(encoding="utf-8")))
                self.assertEqual(overall, report["overall"])
                claims = report["claims"]
                self.assertEqual(expected, [(i["claim"], i["verdict"], i["evidence"]) for i in claims])
                self.assertTrue(all(i["reason"] for i in claims))
                self.assertEqual(report, self.run_cli("--case", path))

    def run_cli(self, *args):
        run = subprocess.run([sys.executable, "-m", "groundcheck", *args], cwd=ROOT,
                             capture_output=True, text=True, check=True)
        return json.loads(run.stdout)

    def test_two_utf8_files(self):
        with tempfile.TemporaryDirectory() as directory:
            reference = Path(directory) / "policy.txt"
            answer = Path(directory) / "answer.txt"
            reference.write_text("A café pass costs 2.50 credits.", encoding="utf-8")
            answer.write_text("A café pass costs 2.5 credits.", encoding="utf-8")
            claim, = self.run_cli("--reference", reference, "--answer", answer)["claims"]
            self.assertEqual("supported", claim["verdict"])
            self.assertEqual("A café pass costs 2.50 credits.", claim["evidence"])

    def test_price_and_eligibility_survive_normalization(self):
        policy = "Members pay 2.50 credits."
        claim, = evaluate(policy, "Members pay 250 credits.")["claims"]
        self.assertEqual(("contradicted", policy), (claim["verdict"], claim["evidence"]))
        claim, = evaluate(policy, "Guests pay 2.50 credits.")["claims"]
        self.assertEqual(("unsupported", None), (claim["verdict"], claim["evidence"]))

    def test_single_sentence_and_first_verbatim_evidence(self):
        policy = "Pickup is FREE for members!\r\n\r\nPickup is free for members. Delivery takes 5 days."
        report = evaluate(policy, "Free pickup for members\n\nFree delivery?")
        self.assertEqual(["Free pickup for members", "Free delivery?"], [c["claim"] for c in report["claims"]])
        self.assertEqual(["Pickup is FREE for members!", None], [c["evidence"] for c in report["claims"]])

    def test_qualifiers_cannot_be_dropped(self):
        pairs = [
            ("Only members can apply.", "Members can apply."),
            ("Fees apply unless waived.", "Fees apply."),
            ("Delivery takes at least 5 days.", "Delivery takes 5 days."),
            ("Delivery takes up to 5 days.", "Delivery takes 5 days."),
            ("Apply within 5 days.", "Apply in 5 days."),
            ("Pickup is free if you are a member.", "Pickup is free."),
        ]
        for policy, answer in pairs:
            with self.subTest(policy=policy):
                self.assertEqual("unsupported", evaluate(policy, answer)["claims"][0]["verdict"])

    def test_explicit_negations_in_both_directions(self):
        pairs = [
            ("No refunds apply.", "Refunds apply."),
            ("Passes never expire.", "Passes expire."),
            ("Pickup is non-refundable.", "Pickup is refundable."),
            ("Guests are not eligible.", "Guests are eligible."),
            ("Members cannot cancel.", "Members can cancel."),
            ("Guests aren't eligible.", "Guests are eligible."),
        ]
        for negative, positive in pairs:
            for policy, answer in [(negative, positive), (positive, negative)]:
                with self.subTest(policy=policy, answer=answer):
                    item, = evaluate(policy, answer)["claims"]
                    self.assertEqual(("contradicted", policy), (item["verdict"], item["evidence"]))

    def test_prefix_stays_with_the_negated_word(self):
        policy = "Non-members are eligible for refundable passes."
        claim, = evaluate(policy, "Members are eligible for non-refundable passes.")["claims"]
        self.assertEqual(("unsupported", None), (claim["verdict"], claim["evidence"]))

    def test_currency_with_reordered_words(self):
        policy = "Members pay a $5 fee."
        claim, = evaluate(policy, "The fee members pay is $5.")["claims"]
        self.assertEqual(("supported", policy), (claim["verdict"], claim["evidence"]))

    def test_risky_word_overlap_abstains(self):
        pairs = [
            ("Buyers pay sellers.", "Sellers pay buyers."),
            ("The senior buyer pays the local vendor.", "The local vendor pays the senior buyer."),
            ("A valid photo ID is required.", "An ID is required."),
            ("Gold members may cancel.", "Members may cancel."),
            ("Pickup is free for members.", "Free pickup."),
            ("Members must file receipts.", "Members may file receipts."),
            ("Members may cancel.", "Members cancel."),
            ("Delivery takes 5 business days.", "Delivery takes 5 calendar days."),
            ("Delivery takes 5 business days.", "Delivery takes 5 days."),
            ("If receipts match, delivery is free.", "If delivery is free, receipts match."),
            ("Fees apply if the parcel is not collected.", "Fees apply if the parcel is collected."),
            ("Members may cancel and guests must wait.", "Guests may cancel and members must wait."),
            ("Members may cancel.", "Members may cancel and guests get refunds."),
        ]
        for policy, answer in pairs:
            with self.subTest(policy=policy, answer=answer):
                claim, = evaluate(policy, answer)["claims"]
                self.assertEqual(("unsupported", None), (claim["verdict"], claim["evidence"]))

    def test_recognized_conflict_abstains_in_either_order(self):
        for first, second in [
            ("Pickup is free.", "Pickup is not free."),
            ("Returns are accepted within 30 days.", "Returns are accepted within 14 days."),
        ]:
            for policy in (f"{first} {second}", f"{second} {first}"):
                with self.subTest(policy=policy):
                    claim, = evaluate(policy, first)["claims"]
                    self.assertEqual(("unsupported", None), (claim["verdict"], claim["evidence"]))
                    self.assertIn("both support", claim["reason"])

    def test_compound_exact_evidence(self):
        policy = "Members may cancel and guests must wait."
        claim, = evaluate(policy, policy)["claims"]
        self.assertEqual(("supported", policy), (claim["verdict"], claim["evidence"]))

    def test_cli_input_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            missing = root / "missing.txt"
            case = root / "case.json"
            valid = root / "valid.txt"
            blank = root / "blank.txt"
            valid.write_text("Members can apply.", encoding="utf-8")
            blank.write_text("", encoding="utf-8")
            for body, error in [
                ("{", "Expecting"),
                ('{"reference": "Policy."}', "reference and answer"),
                ('{"reference": 5, "answer": "Claim."}', "plain text"),
            ]:
                case.write_text(body, encoding="utf-8")
                self.assert_cli_error(["--case", case], error)
            for reference, answer in [(blank, valid), (valid, blank)]:
                self.assert_cli_error(["--reference", reference, "--answer", answer], "statement")
            self.assert_cli_error(["--case", missing], "missing.txt")
            self.assert_cli_error(["--reference", valid, "--answer", missing], "missing.txt")
            self.assert_cli_error(["--reference", missing, "--answer", valid], "missing.txt")
            self.assert_cli_error(["--reference", valid], "together")

    def assert_cli_error(self, args, message):
        run = subprocess.run([sys.executable, "-m", "groundcheck", *args], cwd=ROOT,
                             capture_output=True, text=True)
        self.assertEqual(2, run.returncode)
        self.assertEqual("", run.stdout)
        self.assertIn(message, run.stderr)
        self.assertNotIn("Traceback", run.stderr)

    def test_missing_modifier_and_directional_roles(self):
        cases = [
            ("Damaged parcels qualify.", "Parcels qualify."),
            ("Sealed containers qualify.", "Containers qualify."),
            ("Customers receive refunds from sellers.", "Sellers receive refunds from customers."),
            ("Transfers go from savings to checking.", "Transfers go from checking to savings."),
            ("Invoices go to vendors.", "Invoices go from vendors."),
        ]
        for policy, answer in cases:
            with self.subTest(policy=policy, answer=answer):
                item, = evaluate(policy, answer)["claims"]
                self.assertEqual(("unsupported", None), (item["verdict"], item["evidence"]))
                exact, = evaluate(policy, policy)["claims"]
                self.assertEqual(("supported", policy), (exact["verdict"], exact["evidence"]))

    def test_restriction_introduces_following_statements(self):
        policy = ("Parking is available. The following benefits apply only to Gold members. "
                  "Pickup is free.\n\nRepairs are free.")
        claims = evaluate(policy, "Parking is available. Pickup is free. Repairs are free.")["claims"]
        self.assertEqual([("supported", "Parking is available."), ("unsupported", None),
                          ("unsupported", None)], [(c["verdict"], c["evidence"]) for c in claims])
        self.assertIn("restriction", claims[-1]["reason"])
        ordinary = evaluate("Only staff may enter. Parking is available.", "Parking is available.")
        self.assertEqual("supported", ordinary["claims"][0]["verdict"])

    def test_free_and_positive_price_for_same_subject(self):
        for free, fee in [("Pickup is free.", "Pickup costs 10 credits."),
                          ("Repairs are free.", "Repairs cost $2.50.")]:
            for policy in (f"{free} {fee}", f"{fee} {free}"):
                for claim in (fee, free):
                    with self.subTest(policy=policy, claim=claim):
                        item, = evaluate(policy, claim)["claims"]
                        self.assertEqual(("unsupported", None), (item["verdict"], item["evidence"]))
                        self.assertIn("both support", item["reason"])
            item, = evaluate(fee, free)["claims"]
            self.assertEqual(("contradicted", fee), (item["verdict"], item["evidence"]))
        for other in ("Delivery costs 10 credits.", "Pickup costs 0 credits.",
                      "Pickup costs 10 credits for guests.", "Pickup costs up to 10 credits."):
            item, = evaluate("Pickup is free. " + other, "Pickup is free.")["claims"]
            self.assertEqual(("supported", "Pickup is free."), (item["verdict"], item["evidence"]))

    def test_blank_input(self):
        with self.assertRaises(ValueError):
            evaluate("Policy text.", "   ")
