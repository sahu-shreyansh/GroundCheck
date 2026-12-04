# GroundCheck

GroundCheck checks a draft customer-support reply against a short English policy. It returns one verdict per answer sentence and quotes the policy when it finds evidence. Use Python 3.11+. Local references work offline. The original examples and plain-text checker use the standard library.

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

Save the reply as UTF-8 text. Pass the policy file or a quoted HTTP(S) URL to `--reference`. For two UTF-8 text files, run this from the repository root.

```sh
python -m groundcheck --reference policy.txt --answer answer.txt
```

The Python function accepts the same two inputs as strings.

```python
from groundcheck import evaluate

report = evaluate("Members pay 2.50 credits.", "Members pay 25 credits.")
print(report["claims"][0]["verdict"])  # contradicted
```

## Reference documents

| Source | Text used as evidence |
| --- | --- |
| UTF-8 text | Original policy text. Existing JSON cases still contain inline reference and answer strings. |
| PDF (`.pdf`) | Selectable text, in page order. Scanned pages need OCR before import. In a mixed PDF, only pages with extractable text contribute evidence. Export password-protected PDFs as unlocked copies. |
| Word (`.docx`) | Body paragraphs and table rows, in document order. |
| CSV (`.csv`) or Excel (`.xlsx`) | For multi-column data, use a header row. Labels are paired with values by column position on each following row. Empty cells keep their positions. A single policy column is read as prose. CSV uses UTF-8 and comma delimiters. Excel reads visible worksheets and saved formula results. |
| Website URL | Text from a static HTML page, including headings and paragraphs. HTTP(S) links to supported document types also work. The reader skips scripts, styles, the document head, and marked navigation regions. |

For PDF, Word, and Excel, install the optional document readers once. CSV and website text use the standard library.

```sh
python -m pip install -r requirements-documents.txt
```

Replace the example paths and URL with your policy source.

```sh
python -m groundcheck --reference "return policy.pdf" --answer answer.txt
python -m groundcheck --reference membership.docx --answer answer.txt
python -m groundcheck --reference rules.csv --answer answer.txt
python -m groundcheck --reference rules.xlsx --answer answer.txt
python -m groundcheck --reference "https://www.python.org/privacy/" --answer answer.txt
```

In Python, pass the extracted text to the same checker.

```python
from groundcheck import evaluate, load_reference

report = evaluate(load_reference("membership.docx"), "Pickup is free.")
```

Use modern Office files, or export legacy `.doc` and `.xls` files first. Each input file or HTTP response is limited to 20 MiB. Office archives may contain up to 64 MiB of expanded entries. PDF, Office and CSV extraction also caps the assembled text at 20,971,520 characters. Web references use a direct connection to a public network address, a 15-second socket timeout, and up to five redirects. Each redirect destination is checked before connecting. Embedded credentials and HTTPS-to-HTTP redirects are rejected. Networks that require a proxy can use a saved local copy. DNS resolution and the complete download can take longer than one socket timeout. Pages that render the policy with JavaScript require an HTML or document export containing the policy text.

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

The suite exercises all [three examples](examples/), both CLI input modes, evidence selection, and invalid inputs. The document tests generate local files and serve a page on loopback. Install the optional readers to run all binary-format checks.

## Known limitations

- A dropped modifier can broaden a claim. "Damaged parcels qualify" can incorrectly support "Parcels qualify." Some changes in who performs an action can also slip through.
- Document readers supply extracted text. PDF layout, spreadsheet column headings, and membership restrictions in preceding paragraphs can affect meaning. Use a single column of complete policy sentences when exact wording matters. Column labels preserve structure but the checker does not interpret a table as a set of eligibility rules. Evidence comes from one sentence. A condition in a heading or preceding sentence can be missed. A sentence containing two promises gets one verdict.
- Valid paraphrases, unit conversions, and indirectly expressed conflicts can escape the rules. Facts omitted from the answer are outside the checker's scope.

**What I would improve next.** I would make the checker abstain when a claim drops a modifier that narrows eligibility, starting with the damaged-parcels example above.
