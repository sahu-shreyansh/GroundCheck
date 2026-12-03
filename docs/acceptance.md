# Acceptance tests and delivery

> Historical acceptance plan. The fixture texts and expected verdicts below belong to the earlier baseline. The question-mode table is proposed work. The executable fixture expectations are in [the tests](../tests/test_checker.py). See the [README](../README.md) for current behavior.

## Three original fixtures

Use the same reference for all three so the reviewer can see how changing the reply changes the result.

> The collection desk holds parcels for 5 days. A photo ID is required at pickup.

| Case | Answer | Expected verdicts in order | Overall |
| --- | --- | --- | --- |
| supported | A photo ID is required at pickup. | supported | grounded |
| unsupported | The desk sends a reminder by text. | not_established | not_established |
| mixed | The collection desk holds parcels for 5 days. The desk offers a free extension. | supported, not_established | partially_grounded |

One table-driven test should load each fixture and check claim text, order, verdicts, overall result, and evidence. Keep expected results in the tests so a case file can also serve as an ordinary CLI input.

## Checks that challenge the rule

| Change | Expected observation |
| --- | --- |
| Replace 5 days with 50 days or omit “photo” from the ID requirement | The changed claim receives not_established. |
| Use “A deposit of 2.50 credits is required.” as both inputs | One supported claim. The decimal survives segmentation. Changing the amount to 250 removes support. |
| Use extra spaces in the answer or omit its final period | The supported result quotes the original policy wording. |
| Paraphrase the holding period as “Parcels can be collected for five days.” | The baseline returns not_established. Document this missed paraphrase. |
| Run the CLI with the mixed fixture, then with the same text in two files | Both exit 0 and emit equivalent JSON. |
| Supply a blank reference or a case with a missing answer | The CLI exits 2 with an actionable error on stderr. |

## One-hour delivery plan

| Minutes | Outcome |
| --- | --- |
| 0–10 | Review scope, verdict meanings, and fixture expectations. |
| 10–30 | Implement the function and run the three cases against it. |
| 30–40 | Wire the CLI, input validation, and JSON output. |
| 40–50 | Run the fixture and adversarial tests with `python -m unittest discover -s tests -v`. |
| 50–60 | Add verified quickstart commands and limitations to the README, review tracked files and history, publish the public repository, and verify its clone URL and quickstart. |

If time runs short, prioritize the function, the three fixtures, the tests, and the public submission. Record any unfinished items alongside the commands a reviewer can run.

## Question mode acceptance

| Supplied policy | Customer question | Expected result |
| --- | --- | --- |
| The collection desk holds parcels for 5 days. A photo ID is required at pickup. | What ID is required at pickup? | Answer with the photo ID sentence and cite it. |
| The collection desk holds parcels for 5 days. A photo ID is required at pickup. | How much does pickup cost? | Insufficient evidence. Neither sentence supplies a price. |
| The workshop fee is 12 credits for members. | What is the workshop fee for members? | Quote the fee and preserve the membership condition. |
| The workshop fee is 12 credits for members. | What is the workshop fee for guests? | Insufficient evidence. The stated price applies to members. |
| The workshop fee is 8 credits for members. | What is the workshop fee for members? | Answer 8 credits using the replacement policy. |

Run these as separate question-mode tests. Under the one-hour take-home budget, finish the required checker first and report question-mode coverage separately.
