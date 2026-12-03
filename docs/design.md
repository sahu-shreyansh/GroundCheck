# Technical design

> Historical design. Dictionary lookup and the two-verdict failure examples describe the earlier baseline. The current checker compares sentences with lexical rules. Question retrieval is a proposal. See the [README](../README.md) for current behavior.

## Evaluation path

The CLI reads and validates files, passes their text to the pure evaluation function, and serializes its result. The function segments both texts using the same boundaries. It keeps the original wording alongside each comparison string so the reviewer can find the evidence in the source.

Build a dictionary from each normalized reference statement to its first original occurrence. Look up each answer claim in this dictionary and aggregate its verdict. A dictionary lookup answers the entire verification question for this baseline. Ranking similar sentences would add little here because a related sentence alone cannot justify a supported verdict.

## Proposed files

| Location | Responsibility |
| --- | --- |
| `groundcheck/checker.py` | Segmentation, normalization, evidence lookup, overall verdict |
| `groundcheck/__init__.py` | Export the public evaluation function |
| `groundcheck/__main__.py` | Argument parsing, UTF-8 input, JSON output, error reporting |
| `examples/*.json` | Three runnable input fixtures |
| `tests/test_checker.py` | Standard-library tests for the function, fixtures, and CLI |

## Where the decision rule fails

“Collect your parcel within five days” can accurately restate a five-day holding policy and still receive `not_established`. Changing “5 days” to “50 days” also yields `not_established`. The shared verdict reflects the limit of the comparison rule.

A verbatim sentence can inherit scope from a heading or a previous sentence. A policy headed “Gold members only” could say “Pickup is free.” Quoting that sentence to a customer of unknown status could receive `supported` incorrectly. Use this baseline with standalone policy statements. Context-sensitive support would require retaining the section and evaluating its conditions.

A sentence containing two promises receives one verdict. If one promise is invented, the reviewer may need to edit only that clause. Abbreviations can also create false sentence boundaries. A later iteration should collect labeled examples of these failures before choosing a clause splitter or paraphrase model.

## Finding an answer to a question

Question mode needs retrieval in addition to claim checking. Rank passages from the supplied document by overlap with the question's informative terms. Keep surrounding conditions with the candidate passage. Check that the passage supplies the requested detail, such as an amount for a fee or a duration for a holding period. Topic overlap alone cannot establish that a passage answers the question. Abstain when the requested detail is missing, the applicable condition is unclear, or passages give competing answers. Return the passage wording directly for an accepted result.

The first implementation can handle directly stated facts with recognizable wording across policy domains. Free-form input includes paraphrases, multi-part questions, and implicit exceptions that these rules may miss. An exact quote can still be irrelevant to a question, so evaluate question relevance separately from the claim checker.
