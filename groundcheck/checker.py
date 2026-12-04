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
_BOUNDARY = re.compile(r"""[.!?]+["'”’)\]]*(?=\s|$)""")
_BOUNDS = _QUALIFIERS - {"only", "if", "unless"}
_MODALS = set("can could may might must shall should will would".split())
_MARKERS = _QUALIFIERS | _NEGATIONS | _MODALS
_ORDER_SENSITIVE = {"from", "to", "by", "into", "onto", "toward", "towards", "via", "between", "|"}
_CLAUSE_LINKS = {"if", "unless", "when", "provided", "except", "and", "or", "but", ";"}
_FEE_WORDS = set("pay pays fee fees cost costs price charge charges".split())
_DURATION_WORDS = set("takes take lasts last holds held period duration".split())
Token = str | Decimal


def _statements(text: str, *, preserve_rows: bool = False) -> list[str]:
    if not isinstance(text, str):
        raise ValueError("Expected plain text.")
    statements = []
    for paragraph in re.split(r"\r?\n[ \t]*\r?\n", text):
        if preserve_rows and "|" in paragraph and ":" in paragraph:
            # The reader separates labeled rows with blank lines. A sentence
            # inside a field still depends on the other fields in that row.
            statements.append(paragraph.strip())
            continue
        start = 0
        for end in _BOUNDARY.finditer(paragraph):
            part = paragraph[start:end.end()].strip()
            if re.search(r"\w", part):
                statements.append(part)
            start = end.end()
        tail = paragraph[start:].strip()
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
    inherited_scope: bool = False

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
        if (self.has_clauses() or claim.has_clauses()
                or _ORDER_SENSITIVE.intersection(self.tokens)
                or _ORDER_SENSITIVE.intersection(claim.tokens)):
            return self.tokens == claim.tokens
        if self.words != claim.words or self.quantities != claim.quantities or self.markers != claim.markers:
            return False
        if not (claim.words or claim.quantities):
            return False
        source = [t for t in self.tokens if t in self.words]
        target = [t for t in claim.tokens if t in claim.words]
        # Keep repeated content words as well as modifiers. The general rule
        # still allows harmless reordering such as a fronted location.
        if sorted(source) != sorted(target):
            return False
        return source == target or not any(
            target == source[i + 1:] + [source[i]] + source[:i]
            for i in range(1, len(source) - 1)
        )


def _free_versus_fee(free: Statement, priced: Statement) -> bool:
    """Recognize 'X is free' versus 'X costs N units' for the same subject."""
    if free.tokens[-2:] not in {("is", "free"), ("are", "free")}:
        return False
    subject = free.tokens[:-2]
    if not subject or priced.tokens[:-3] != subject or priced.tokens[-3] not in {"cost", "costs"}:
        return False
    amount, unit = priced.tokens[-2:]
    if amount in _CURRENCY:
        unit, amount = amount, unit
    return isinstance(amount, Decimal) and amount > 0 and unit in _CURRENCY | _MONEY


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
    saw_support = saw_contradiction = False
    for sentence in policy:
        if sentence.supports(claim):
            saw_support = True
            if evidence is None and not sentence.inherited_scope:
                evidence = sentence.text
        elif not (sentence.has_clauses() or claim.has_clauses()):
            reason = _numeric_difference(sentence, claim)
            if not reason and (_reverses_negation(sentence, claim) or _reverses_negation(claim, sentence)):
                reason = "Explicit negation reverses the same policy wording."
            if not reason and (_free_versus_fee(sentence, claim) or _free_versus_fee(claim, sentence)):
                reason = "The same service is described as free and as carrying a positive fee."
            if reason:
                saw_contradiction = True
                if contradiction is None and not sentence.inherited_scope:
                    contradiction = (sentence.text, reason)
        if saw_support and saw_contradiction:
            return dict(claim=claim.text, verdict="unsupported", evidence=None,
                        reason="The policy contains both support and an explicit contradiction.")
    if evidence is not None:
        return dict(claim=claim.text, verdict="supported", evidence=evidence,
                    reason="The policy sentence matches the claim under the wording and scope rules.")
    if contradiction is not None:
        quote, reason = contradiction
        return dict(claim=claim.text, verdict="contradicted", evidence=quote, reason=reason)
    if saw_support or saw_contradiction:
        return dict(claim=claim.text, verdict="unsupported", evidence=None,
                    reason="The matching wording depends on a preceding restriction.")
    return dict(claim=claim.text, verdict="unsupported", evidence=None,
                reason="No single policy sentence supports or explicitly contradicts the claim.")


def evaluate(reference: str, answer: str) -> dict:
    """Return claim-level verdicts and verbatim evidence for recognized claims."""
    policy = []
    restricted = False
    for sentence in _statements(reference, preserve_rows=True):
        statement = Statement.parse(sentence)
        statement.inherited_scope = restricted
        policy.append(statement)
        # Extraction can place a paragraph break after every heading or list
        # item. A blank line alone cannot reliably end a restriction.
        if ("following" in statement.words and statement.words & {"only", "limited", "restricted", "exclusively"}
                or statement.text.lower().endswith(" only:")):
            restricted = True
    claims = [_evaluate_claim(policy, Statement.parse(sentence)) for sentence in _statements(answer)]
    supported = sum(item["verdict"] == "supported" for item in claims)
    overall = "partially_grounded"
    if supported == len(claims):
        overall = "grounded"
    elif supported == 0:
        overall = "not_established"
    return {"overall": overall, "claims": claims}
