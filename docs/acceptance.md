# Acceptance checks

The submitted [tests](../tests/test_checker.py) load each case, assert claim order, exact evidence, verdicts, and overall result, then compare the CLI output with the Python function's result.

| Fixture | Claim verdicts in answer order | Overall |
| --- | --- | --- |
| [Supported](../examples/supported.json) | `supported` | `grounded` |
| [Unsupported](../examples/unsupported.json) | `unsupported` | `not_established` |
| [Mixed](../examples/mixed.json) | `supported`, `contradicted`, `unsupported` | `partially_grounded` |

The mixed case quotes the policy's 30-day deadline for the answer's 14-day claim. The free-extension claim has null evidence. Separate checks exercise UTF-8 file inputs, invalid inputs, decimal values, negation, eligibility, direct role reversals, and recognized policy conflicts. The [README](../README.md) gives the test command.

The original delivery plan also sketched acceptance cases for question answering. Those cases were proposals for a separate feature.

## Targeted adversarial QA

An independent reviewer supplied 24 labeled examples selected to challenge the decision rules. Agreement measures performance on those examples only. This set does not estimate accuracy on representative support traffic.

| Measure | Before (`ed70d65`) | After the conservative matching changes |
| --- | ---: | ---: |
| Verdicts matching the human label | 13/24 | 18/24 |
| Disagreements | 11/24 | 6/24 |
| Unsupported claims incorrectly marked supported | 5 | 0 |

The five corrected cases cover the dropped modifier, inherited eligibility restriction, reversed refund participants, reversed transfer direction, and conflicting free/paid policy. Each now yields `unsupported` with null evidence. Every previously matching verdict on this set still matches. The membership-tier CSV and hidden-HTML checks are separate regressions and excluded from these counts.

Six disagreements remain. The checker abstains on a synonym, a compound claim supported across two sentences, a unit conversion, a conditional fee change, and an active/passive paraphrase. In the sixth case it flags a 7-day deadline restated as 14 days. The reviewer accepted that weaker upper bound by logical entailment.
