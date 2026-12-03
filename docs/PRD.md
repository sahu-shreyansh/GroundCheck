# Product requirements

A support reviewer needs to decide which sentences of an AI reply to keep, correct, or investigate. A policy can establish a parcel-holding deadline while saying nothing about a promised free extension. A single verdict for the whole reply hides that distinction.

The take-home calls for a function or CLI that accepts a reference and an answer, a verdict for each claim, three original example cases, and automated tests that run them. GroundCheck provides a local Python function and CLI, quotes policy evidence, and recognizes a small set of explicit contradictions. The [acceptance notes](acceptance.md) describe the three cases.

The original discussion also considered detecting required facts missing from an answer and answering customer questions directly. Both remain outside this submission. The examples demonstrate the checker's behavior on short policies. They do not measure accuracy on support traffic.
