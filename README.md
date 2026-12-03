# GroundCheck

GroundCheck checks each sentence of a customer support reply against a supplied policy. It runs locally with Python 3.11+ and the standard library.

```sh
python -m groundcheck --case examples/mixed.json
python -m groundcheck --reference policy.txt --answer answer.txt
python -m unittest discover -s tests -v
```

In the mixed example the policy establishes a five-day parcel holding period. The checker quotes that sentence as evidence and flags the answer's promise of a free extension as `not_established`. The JSON report preserves answer order. A completed evaluation exits 0 even when a claim lacks support.

For a different policy, pass two UTF-8 files or call `from groundcheck import evaluate` and use `evaluate(reference, answer)`. The three runnable cases are in [examples](examples/).

## Interpretation

A supported verdict requires a complete reference statement with matching wording, allowing whitespace differences and an optional final period. This conservative rule preserves changes in amounts, negation, eligibility, and word order. A missed match means the rule could not establish support. It can miss correct paraphrases. It treats compound sentences as single claims and may overlook conditions expressed in another sentence or heading.

The [product requirements](docs/PRD.md), [functional requirements](docs/FRD.md), [design](docs/design.md), and [acceptance plan](docs/acceptance.md) record the design discussion. Question answering in those drafts is a proposed extension. The implemented interface evaluates supplied answers.
