# Acceptance checks

The submitted [tests](../tests/test_checker.py) load each case, assert claim order, exact evidence, verdicts, and overall result, then compare the CLI output with the Python function's result.

| Fixture | Claim verdicts in answer order | Overall |
| --- | --- | --- |
| [Supported](../examples/supported.json) | `supported` | `grounded` |
| [Unsupported](../examples/unsupported.json) | `unsupported` | `not_established` |
| [Mixed](../examples/mixed.json) | `supported`, `contradicted`, `unsupported` | `partially_grounded` |

The mixed case quotes the policy's 30-day deadline for the answer's 14-day claim. The free-extension claim has null evidence. Separate checks exercise UTF-8 file inputs, invalid inputs, decimal values, negation, eligibility, direct role reversals, and recognized policy conflicts. The [README](../README.md) gives the test command.

The original delivery plan also sketched acceptance cases for question answering. Those cases were proposals for a separate feature.
