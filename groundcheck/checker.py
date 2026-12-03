"""Evaluate short English policy statements against one supplied reference."""

from dataclasses import dataclass
from decimal import Decimal
import re


_STOPWORDS = set("a an the and is are was were be been being of at to for by from in on with".split())
_QUALIFIERS = {
    "only", "unless", "at least", "up to", "within", "if",
    "at most", "more than", "less than", "under", "over", "minimum", "maximum",
    "before", "after", "between", "or", "<", ">", "≤", "≥",
}
_AFFIRMATIVE_FORMS = {
    "no": [(), ("a",), ("an",)],
    "never": [(), ("always",)],
    "not": [()],
    "non-": [()],
    "cannot": [("can",)],
    "can't": [("can",)],
    "won't": [("will",)],
}
for auxiliary in ("is", "are", "was", "were", "could", "should", "would", "do", "does", "did",
                  "has", "have", "had", "must", "need"):
    _AFFIRMATIVE_FORMS[auxiliary + "n't"] = [(auxiliary,)]
_NEGATIONS = set(_AFFIRMATIVE_FORMS)
_CURRENCY = {"$", "£", "€", "₹", "¥"}
_TIME = set("second seconds minute minutes hour hours day days week weeks month months year years".split())
_MONEY = set("credit credits cent cents dollar dollars pound pounds euro euros rupee rupees usd eur gbp inr".split())
_NUMBER = r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|[+-]?\.\d+"
_TOKENS = re.compile(
    r"\b(?:at\s+least|up\s+to|at\s+most|more\s+than|less\s+than)\b|\bnon-(?=\w)|"
    + _NUMBER + r"|[^\W\d_]+(?:'[^\W\d_]+)*|[^\w\s.,!?:()\x22“”]"
)
_BOUNDARY = re.compile(r"""[.!?]+["'”’)\]]*(?=\s|$)|\r?\n[ \t]*\r?\n""")
_BOUNDS = _QUALIFIERS - {"only", "if", "unless"}
_MODALS = set("can could may might must shall should will would".split())
_MARKERS = _QUALIFIERS | _NEGATIONS | _MODALS
# A dropped modifier in a requirement, eligibility statement or scoped benefit
# can broaden it. Require all content words for these common policy forms.
_RESTRICTED = set("for require requires required eligible eligibility allowed permitted".split())
_CLAUSE_LINKS = {"if", "unless", "when", "provided", "except", "and", "or", "but", ";"}
_FEE_WORDS = set("pay pays fee fees cost costs price charge charges".split())
_DURATION_WORDS = set("takes take lasts last holds held period duration".split())
Token = str | Decimal


def _statements(text: str) -> list[str]:
    if not isinstance(text, str):
        raise ValueError("Expected plain text.")
    statements = []
    start = 0
    for end in _BOUNDARY.finditer(text):
        part = text[start:end.end()].strip()
        if re.search(r"\w", part):
            statements.append(part)
        start = end.end()
    tail = text[start:].strip()
    if re.search(r"\w", tail):
        statements.append(tail)
    if not statements:
        raise ValueError("Expected at least one statement.")
    return statements


@dataclass
class Statement:
    text: str
    tokens: tuple[Token, ...]
    words: set[str]
    markers: tuple[str, ...]
    quantities: tuple[tuple[Decimal, str, str], ...]

    @classmethod
    def parse(cls, text: str):
        tokens = []
        for token in _TOKENS.findall(text.lower().replace("’", "'")):
            if re.fullmatch(_NUMBER, token):
                tokens.append(Decimal(token.replace(",", "")))
            else:
                tokens.append(" ".join(token.split()))

        words = {t for t in tokens if isinstance(t, str) and t not in _STOPWORDS}
        markers = []
        for i, token in enumerate(tokens):
            if token in _MARKERS:
                if token == "non-" and i + 1 < len(tokens):
                    markers.append("non-" + str(tokens[i + 1]))
                elif token == "not" and tokens[i + 1:i + 2] == ["eligible"]:
                    markers.append("not eligible")
                else:
                    markers.append(token)
        quantities = []
        for i, value in enumerate(tokens):
            if isinstance(value, Decimal):
                prefix = tokens[i - 1] if i and tokens[i - 1] in _CURRENCY else ""
                following = tokens[i + 1] if i + 1 < len(tokens) else ""
                unit = following if following in words and following not in _MARKERS else ""
                if prefix and unit not in _MONEY:
                    unit = ""
                if unit in {"business", "working", "calendar"} and i + 2 < len(tokens) and tokens[i + 2] in _TIME:
                    unit += " " + tokens[i + 2]
                quantities.append((value, prefix, unit))
        return cls(text, tuple(tokens), words, tuple(markers), tuple(quantities))

    def has_clauses(self):
        return any(t in _CLAUSE_LINKS for t in self.tokens)

    def supports(self, claim):
        if self.has_clauses() or claim.has_clauses():
            # Moving words between clauses can swap obligations or reverse an implication.
            return self.tokens == claim.tokens
        if (self.markers or _RESTRICTED.intersection(self.tokens)) and self.words != claim.words:
            return False
        # A direct exchange across the same predicate changes who acts on whom.
        # Try each shared word as the predicate between two exchanged phrases.
        shared = self.words & claim.words
        source = [t for t in self.tokens if t in shared]
        target = [t for t in claim.tokens if t in shared]
        if source != target and any(
            target == source[i + 1:] + [source[i]] + source[:i]
            for i in range(1, len(source) - 1)
        ):
            return False
        return (
            bool(claim.words or claim.quantities)
            and claim.words <= self.words
            and self.quantities == claim.quantities
            and self.markers == claim.markers
        )


def _numeric_difference(policy: Statement, claim: Statement) -> str | None:
    if len(policy.quantities) != 1 or len(claim.quantities) != 1:
        return None
    value, prefix, unit = policy.quantities[0]
    other, _, _ = claim.quantities[0]
    if value == other or len(policy.tokens) != len(claim.tokens):
        return None
    i = policy.tokens.index(value)
    if (
        claim.tokens[i] != other
        or policy.tokens[:i] != claim.tokens[:i]
        or policy.tokens[i + 1:] != claim.tokens[i + 1:]
    ):
        return None

    if policy.words & (_NEGATIONS | {"about", "approximately", "around", "roughly", "nearly", "~", "±"}):
        return None
    bounds = [marker for marker in policy.markers if marker in _BOUNDS]
    time_unit = unit.split()[-1] in _TIME if unit else False
    if bounds == ["within"] and i and policy.tokens[i - 1] == "within" and time_unit:
        return "The policy gives a different deadline in the same unit."
    if bounds:
        return None
    if (prefix or unit in _MONEY) and policy.words & _FEE_WORDS:
        return "The policy gives a different fixed amount in the same unit."
    if time_unit and policy.words & _DURATION_WORDS:
        return "The policy gives a different duration in the same unit."
    return None


def _reverses_negation(negative: Statement, positive: Statement) -> bool:
    markers = [t for t in negative.tokens if t in _NEGATIONS]
    if len(markers) != 1 or any(t in _NEGATIONS for t in positive.tokens):
        return False
    marker = markers[0]
    i = negative.tokens.index(marker)
    # Reversing a predicate contradicts it. Two different groups can share a policy.
    if marker == "non-" and (i == 0 or negative.tokens[i - 1] not in {"is", "are", "was", "were", "be"}):
        return False
    return any(
        negative.tokens[:i] + replacement + negative.tokens[i + 1:] == positive.tokens
        for replacement in _AFFIRMATIVE_FORMS[marker]
    )


def _evaluate_claim(policy: list[Statement], claim: Statement) -> dict:
    evidence = None
    contradiction = None
    for sentence in policy:
        if sentence.supports(claim):
            if evidence is None:
                evidence = sentence.text
        elif contradiction is None and not (sentence.has_clauses() or claim.has_clauses()):
            reason = _numeric_difference(sentence, claim)
            if not reason and (_reverses_negation(sentence, claim) or _reverses_negation(claim, sentence)):
                reason = "Explicit negation reverses the same policy wording."
            if reason:
                contradiction = (sentence.text, reason)
        if evidence is not None and contradiction is not None:
            return dict(claim=claim.text, verdict="unsupported", evidence=None,
                        reason="The policy contains both support and an explicit contradiction.")
    if evidence is not None:
        return dict(claim=claim.text, verdict="supported", evidence=evidence,
                    reason="The policy sentence matches the claim under the wording and scope rules.")
    if contradiction is not None:
        quote, reason = contradiction
        return dict(claim=claim.text, verdict="contradicted", evidence=quote, reason=reason)
    return dict(claim=claim.text, verdict="unsupported", evidence=None,
                reason="No single policy sentence supports or explicitly contradicts the claim.")


def evaluate(reference: str, answer: str) -> dict:
    """Return claim-level verdicts and verbatim evidence for recognized claims."""
    policy = [Statement.parse(sentence) for sentence in _statements(reference)]
    claims = [_evaluate_claim(policy, Statement.parse(sentence)) for sentence in _statements(answer)]
    supported = sum(item["verdict"] == "supported" for item in claims)
    overall = "partially_grounded"
    if supported == len(claims):
        overall = "grounded"
    elif supported == 0:
        overall = "not_established"
    return {"overall": overall, "claims": claims}
