"""Evaluate short English policy statements against one supplied reference."""

import re


def _statements(text: str) -> list[str]:
    if not isinstance(text, str):
        raise ValueError("Expected plain text.")
    parts = re.split(r"(?<=[.!?])\s+|\n[ \t\r]*\n+", text.strip())
    statements = [part.strip() for part in parts if re.search(r"\w", part)]
    if not statements:
        raise ValueError("Expected at least one statement.")
    return statements


def _key(statement: str) -> str:
    return " ".join(statement.removesuffix(".").split())


def evaluate(reference: str, answer: str) -> dict:
    """Return claim-level verdicts and verbatim evidence for recognized claims."""
    index = {}
    for statement in _statements(reference):
        index.setdefault(_key(statement), statement)

    claims = []
    for claim in _statements(answer):
        evidence = index.get(_key(claim))
        claims.append({
            "claim": claim,
            "verdict": "supported" if evidence else "not_established",
            "evidence": evidence,
            "reason": "Matches a policy statement." if evidence else "No matching policy statement.",
        })
    supported = sum(item["verdict"] == "supported" for item in claims)
    overall = "partially_grounded"
    if supported == len(claims):
        overall = "grounded"
    elif supported == 0:
        overall = "not_established"
    return {"overall": overall, "claims": claims}
