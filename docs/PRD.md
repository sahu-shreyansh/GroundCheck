# Product requirements

> Historical product brief. The shipped checker includes narrow contradiction detection. Free-form question answering and omission detection remain proposals. See the [README](../README.md) for current behavior.

A customer asks how long a parcel will be held. The assistant quotes the correct deadline, then offers a free extension. A single verdict on the answer hides which sentence the reviewer needs to fix. GroundCheck should let the reviewer keep the documented deadline and identify the extension for follow-up.

## Users and workflow

The primary user is a support reviewer with a short English policy and a draft reply. They run the checker locally, read claims in answer order, and compare each supported claim with the quoted source. They review claims the checker cannot establish before sending the reply. An engineer evaluating the submission should be able to clone it, run a mixed case, and run the tests within five minutes on a machine with Python 3.11+.

## Scope

| Priority | Deliverable |
| --- | --- |
| Assignment core | Accept reference and answer text, return per-claim verdicts, include three original cases covering supported, unsupported, and mixed answers, and run them in automated tests. |
| Proposed implementation | A reusable Python function and a JSON CLI using the standard library. Include a source quote for each supported claim, a reason for each verdict, and file-based inputs for reviewers. |
| Submission | A public Git repository containing original examples, readable run instructions, tests, and a short account of the checker's limits. Review the publication contents for secrets and employer material. |
| Deferred stretches | Explicit contradiction detection and required-fact omissions. Omission checking would need a definition of what the customer was asking or a list of required facts. |

## Acceptance

The reviewer can reproduce all three expected verdict sequences in the [acceptance plan](acceptance.md), inspect an exact policy quotation, and see a changed deadline flagged despite nearly identical wording. The checker must run offline without keys or downloads beyond the Python interpreter. These cases demonstrate specified behavior on short examples. They provide no estimate of accuracy on real support traffic.

## Customer question workflow

A customer may ask a free-form question about any topic in the supplied policy, such as eligibility, fees, deadlines, or exceptions. The proposed question mode answers from that document and cites the passage. When the checker cannot locate sufficient evidence, it tells the customer. The document can be replaced without changing code. Question answering is an additional product requirement from the project discussion. Evaluating a supplied AI answer remains the take-home core.
