import json
from pathlib import Path
import unittest

from groundcheck import evaluate


class GroundingTests(unittest.TestCase):
    def test_examples(self):
        fixtures = Path(__file__).resolve().parents[1] / "examples"
        cases = [
            ("supported", "grounded", ["supported"]),
            ("unsupported", "not_established", ["not_established"]),
            ("mixed", "partially_grounded", ["supported", "not_established"]),
        ]
        for name, overall, verdicts in cases:
            with self.subTest(name=name):
                inputs = json.loads((fixtures / f"{name}.json").read_text())
                report = evaluate(**inputs)
                self.assertEqual(overall, report["overall"])
                self.assertEqual(verdicts, [item["verdict"] for item in report["claims"]])
                self.assertEqual(inputs["answer"], " ".join(i["claim"] for i in report["claims"]))
                for item in report["claims"]:
                    if item["verdict"] == "supported":
                        self.assertIn(item["evidence"], inputs["reference"])
                    else:
                        self.assertIsNone(item["evidence"])

    def test_price_and_eligibility_survive_normalization(self):
        policy = "Members pay 2.50 credits."
        for answer in ["Members pay 250 credits.", "Guests pay 2.50 credits."]:
            with self.subTest(answer=answer):
                self.assertEqual("not_established", evaluate(policy, answer)["overall"])
        result = evaluate(policy, "Members   pay 2.50 credits")
        self.assertEqual(policy, result["claims"][0]["evidence"])

    def test_blank_input(self):
        with self.assertRaises(ValueError):
            evaluate("Policy text.", "   ")
