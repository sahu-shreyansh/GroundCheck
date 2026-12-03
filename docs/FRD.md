# Functional requirements

> Historical specification. Its two-verdict schema and mixed output describe the earlier baseline. The proposed question command and function are unimplemented. See the [README](../README.md) for current behavior.

## Input and execution

The proposed Python entry point is `groundcheck.evaluate(reference: str, answer: str) -> dict`. The CLI exposes the same result through either invocation below.

```sh
python -m groundcheck --case examples/mixed.json
python -m groundcheck --reference policy.txt --answer answer.txt
```

A case is a UTF-8 JSON object with two required string fields, `reference` and `answer`. The file pair holds UTF-8 plain text. Choose exactly one input mode. The function raises `ValueError` for non-string, blank, or claimless inputs. The CLI reports invalid arguments, unreadable files, decoding failures, malformed JSON, and invalid inputs on stderr with exit code 2. A completed evaluation writes JSON to stdout and exits 0, including when some claims lack support.

## Claims and verdicts

1. Treat a complete declarative sentence as one claim. Split at a period followed by whitespace, or at the end of a paragraph. Keep decimal points, conditions, and conjunctions inside the claim. Accept a final statement without a period. The intended inputs are short declarative paragraphs.
2. Compare each claim against complete reference statements. For comparison only, trim surrounding whitespace, collapse internal whitespace, and ignore a single final period. Preserve case, word order, internal punctuation, units, and numbers.
3. Return `supported` when a normalized reference statement equals the normalized claim. Quote the first matching statement verbatim, excluding surrounding whitespace. Otherwise return `not_established` with null evidence. This verdict means the rule could not verify the claim. A reviewer may find a valid paraphrase or an actual conflict.
4. Preserve claim text and order, including repeated claims. Derive the overall verdict from the list. All supported gives `grounded`, none supported gives `not_established`, and a combination gives `partially_grounded`.

## Illustrative output for the mixed case

```json
{
  "overall": "partially_grounded",
  "claims": [
    {
      "claim": "The collection desk holds parcels for 5 days.",
      "verdict": "supported",
      "evidence": "The collection desk holds parcels for 5 days.",
      "reason": "Matches a policy statement."
    },
    {
      "claim": "The desk offers a free extension.",
      "verdict": "not_established",
      "evidence": null,
      "reason": "No matching policy statement."
    }
  ]
}
```

## Question mode

Expose a separate function `answer_question(reference, question)` and CLI invocation `python -m groundcheck --reference policy.txt --question "Which ID is required?"`. Accept nonblank free-form questions. Select exactly one of question mode, answer checking, or a checker case file.

Return an object with `status`, `answer`, and `evidence`. For `answered`, give the applicable policy wording and the verbatim passage including its conditions. For `insufficient_evidence`, reply “I couldn't find a clear answer in the supplied policy” and return null evidence. An unanswered question is a successful lookup with exit code 0. Invalid inputs follow the existing error contract.
