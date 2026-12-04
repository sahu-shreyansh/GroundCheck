# Functional requirements

The original design used two verdicts. The submitted checker exposes the following interface.

- The Python function `groundcheck.evaluate(reference, answer)` accepts two nonblank strings and returns a dictionary.
- The CLI accepts either a UTF-8 JSON case with `reference` and `answer` string fields or a local reference document or HTTP(S) URL paired with a UTF-8 answer file. The README includes runnable examples for both the CLI and Python. [Usage](../README.md)
- Each answer sentence produces one item with `claim`, `verdict`, `evidence`, and `reason`. Verdicts are `supported`, `contradicted`, and `unsupported`. Evidence is a sentence from the extracted reference text or `null`.
- A completed evaluation emits JSON on stdout and exits 0. Invalid arguments or invalid input produce an error on stderr and exit 2.

The planning discussion also considered answering free-form questions about the policy. That proposal was outside the submitted interface.
