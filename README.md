# GroundCheck

GroundCheck checks a draft customer-support reply against a short English policy. It runs offline with Python 3.11+ and the standard library.

## Run from the repository root

```sh
python -m groundcheck --case examples/supported.json
python -m groundcheck --case examples/unsupported.json
python -m groundcheck --case examples/mixed.json
python -m unittest discover -s tests -v
```

To check your own reply, save the policy as `policy.txt` and the reply as `answer.txt`, both in UTF-8, then run the following command. You can also import `evaluate(reference, answer)` from `groundcheck` and pass the strings directly.

```sh
python -m groundcheck --reference policy.txt --answer answer.txt
```

## What the reviewer sees

The mixed example returns `partially_grounded`. Each JSON item contains the original claim, its verdict, evidence, and a reason.

| Claim | Verdict | Quoted policy evidence |
| --- | --- | --- |
| The collection desk holds parcels for 5 days. | supported | The collection desk holds parcels for 5 days. |
| Returns are accepted within 14 days. | contradicted | Returns are accepted within 30 days. |
| The desk offers a free extension. | unsupported | `null` |

The first sentence can stay. Correct the stated return deadline to 30 days. The free extension needs more evidence.

## How to interpret a verdict

- **Supported** requires a single policy sentence containing all the claim's lowercased content words after stopword removal. Numbers, units, modal verbs, negation, and recognized qualifiers must agree. Decimal spellings such as 2.50 and 2.5 represent the same value. Common requirements and scoped benefits also require the full set of policy content words. A direct subject/object exchange across a single predicate fails the match. Sentences with recognized clause connectors require matching normalized token order.
- **Contradicted** requires a recognized reversal in otherwise matching wording. The checker handles a difference in a single fixed fee, duration, or stated `within` deadline in the same unit. It also checks direct negation pairs such as `can` and `cannot`. It abstains from inferring contradictions across compound or conditional clauses.
- **Unsupported** covers missing evidence, wording outside the rules, and a claim with both recognized support and contradiction in the reference. The reason identifies a recognized conflict. Evidence is `null`.

Support and contradiction quote the first qualifying sentence of that verdict in document order. The overall result counts supported claims. All supported gives `grounded`, some gives `partially_grounded`, and none gives `not_established`. A completed check exits 0. Invalid arguments, unreadable files, malformed case JSON, and empty inputs produce an error on stderr and exit 2.

## Known limits

- The checker makes lexical comparisons. It can still accept a broader claim when an unrecognized modifier disappears. For example, “Damaged parcels qualify” can support “Parcels qualify.” Changes in grammatical roles outside the direct-swap check can also slip through.
- Evidence covers one sentence. In “Gold members only. Pickup is free,” an unrestricted “Pickup is free” can receive support because the restriction is in another sentence. A conflict expressed as a paraphrase can also go undetected.
- One sentence gets one verdict, even if it makes two promises. If only one is supported, the reviewer needs to inspect the clauses. When two policy sentences establish separate parts of one answer sentence, the checker can miss valid support. Abbreviations can create unintended sentence breaks.
- Matching uses neither stemming nor synonyms, unit conversion, or general reasoning about numeric bounds. A statement of “up to 5 days” alone cannot verify “3 days.” The checker evaluates supplied replies. It does not answer questions, check for omitted facts, or estimate real-world accuracy.

The [product requirements](docs/PRD.md), [functional requirements](docs/FRD.md), [design](docs/design.md), and [acceptance plan](docs/acceptance.md) preserve the earlier project discussion, including a proposed question-answering extension.

## Next steps

Collect labeled examples of modifier loss, role changes, cross-sentence scope and compound claims before extending the rules.
