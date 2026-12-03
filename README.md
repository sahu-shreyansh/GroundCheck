# GroundCheck

GroundCheck checks a draft customer-support reply against a short English policy. It returns one verdict per answer sentence and quotes the policy when it finds evidence. It runs offline with Python 3.11+ and the standard library.

## Quick start

Run the mixed example from the repository root.

```sh
python -m groundcheck --case examples/mixed.json
```

The overall result is `partially_grounded`. The policy supports the five-day parcel hold, contradicts the stated return deadline, and gives no evidence for a free extension. The deadline entry identifies the correction.

```json
{
  "claim": "Returns are accepted within 14 days.",
  "verdict": "contradicted",
  "evidence": "Returns are accepted within 30 days.",
  "reason": "The policy gives a different deadline in the same unit."
}
```

## Check your own answer

Save the policy as `policy.txt` and the reply as `answer.txt`, both in UTF-8. Run the CLI against those files from the repository root.

```sh
python -m groundcheck --reference policy.txt --answer answer.txt
```

The Python function accepts the same two inputs as strings.

```python
from groundcheck import evaluate

report = evaluate("Members pay 2.50 credits.", "Members pay 25 credits.")
print(report["claims"][0]["verdict"])  # contradicted
```

## How verdicts work

The checker splits both inputs at sentence endings and paragraph breaks. It compares each answer sentence with individual policy sentences, keeping the original text for quotations.

| Verdict | Decision |
| --- | --- |
| `supported` | A policy sentence contains the claim's lowercased content words after stopword removal. Numeric values, units, negation, and recognized qualifiers must agree. Common eligibility and obligation statements require the full set of content words. Recognized compound and conditional clauses require matching token order. |
| `contradicted` | Otherwise matching wording reverses a recognized negation or changes a single fixed fee, duration, or explicit `within` deadline in the same unit. |
| `unsupported` | The rules find insufficient evidence, or the policy provides both recognized support and contradiction. The reason identifies a recognized conflict. |

Results preserve answer order. Support and contradiction quote the first qualifying sentence for that verdict. Unsupported claims have `null` evidence. The overall result is `grounded` when all claims are supported, `partially_grounded` when some are supported, and `not_established` when none are supported. Completed evaluations exit 0. Invalid inputs exit 2 with an error on stderr.

## Tests

```sh
python -m unittest discover -s tests -v
```

The suite exercises all [three examples](examples/), both CLI input modes, evidence selection, and invalid inputs.

## Known limitations

- A dropped modifier can broaden a claim. "Damaged parcels qualify" can incorrectly support "Parcels qualify." Some changes in who performs an action can also slip through.
- Evidence comes from one sentence. A condition in a heading or preceding sentence can be missed. A sentence containing two promises gets one verdict.
- Valid paraphrases, unit conversions, and indirectly expressed conflicts can escape the rules. Facts omitted from the answer are outside the checker's scope.

**What I would improve next.** I would make the checker abstain when a claim drops a modifier that narrows eligibility, starting with the damaged-parcels example above.
