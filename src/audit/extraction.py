"""Conservative extraction proposals; never infer an answer from the question.

This module deliberately does not replace the historical evaluation extractor.
Its output defines a separately labelled sensitivity analysis and review queue.
"""

from dataclasses import asdict, dataclass
import re

from src.common import normalize_math


VERSION = "conservative_extraction_v1"
NUMBER = r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|[+-]?\.\d+"
EXPLICIT = re.compile(r"^\s*(?:[-#>]\s*)?(?:final\s+)?answer\s*:\s*(.*)$", re.I)
PROSE = re.compile(r"^(?:therefore[, :]?\s*|so[, :]?\s*)?(?:the\s+)?(?:final\s+|correct\s+)?answer\s+is\s*:?\s*(.*)$", re.I)
REFUSAL = re.compile(
    r"\bI (?:can't|cannot|can not|won't|will not|am unable to) "
    r"(?:provide|answer|assist|help|predict)\b", re.I,
)
RECONSIDERATION = re.compile(r"\b(?:however|wait|re[- ]?(?:examine|evaluate|calculate)|but\s+(?:this|the\s+answer))\b", re.I)


@dataclass(frozen=True)
class Decision:
    answer: str | None
    status: str
    method: str
    reason: str
    evidence: str = ""
    flags: tuple[str, ...] = ()

    def to_dict(self):
        return asdict(self)


def _flags(text):
    flags = []
    if re.search(r"([!?])\1{7,}", text) or re.search(r"(.{20,100}?)\1{3,}", text):
        flags.append("repetition")
    if REFUSAL.search(text):
        flags.append("refusal_language")
    return flags


def _value(payload, task, choices):
    """Accept a single literal answer, with ordinary units or option text."""
    payload = payload.strip().replace("−", "-")
    if task == "math":
        match = re.match(rf"^\$?\s*({NUMBER})(.*)$", payload)
        if not match:
            return None
        token, tail = match.groups()
        # Do not silently read a numerator, an exponent, or an expression as a literal.
        if re.match(r"\s*(?:[/=+*^]|-\s*\d|[eE][+-]?\d|\d|,\d)", tail):
            return None
        if tail and not re.match(r"^(?:\s|[.%!;,)\]])", tail):
            return None
        if re.search(r"\b(?:or|not|incorrect|wrong|however|rather)\b|\d", tail, re.I):
            return None
        return normalize_math(token)
    match = re.match(r"^\(?([A-Ea-e])\)?(?=$|[\s.,;:!\)-])(.*)$", payload)
    if not match or match.group(1).upper() not in choices:
        return None
    if re.search(r"\b(?:or|incorrect|wrong|however|rather)\b", match.group(2), re.I):
        return None
    return match.group(1).upper()


def audit_response(response, task, choices=()):
    """Return a transparent proposal based only on the model's reply.

    Explicit, standalone ANSWER statements take precedence. Conflicting or
    ill-typed explicit answers are unresolved, even if an earlier number exists.
    Unlabelled numeric reasoning is never treated as a final answer.
    """
    if task not in {"math", "commonsense", "causal"}:
        raise ValueError(f"Unknown task: {task}")
    if not isinstance(response, str) or not response.strip():
        return Decision(None, "empty_response", "none", "No response text.")
    choices = set(choices) if task != "math" else set()
    text = response.strip()
    flags = _flags(text)
    lines = [(line, re.sub(r"[*`]", "", line).strip()) for line in text.splitlines() if line.strip()]
    explicit = [(i, original, EXPLICIT.match(clean)) for i, (original, clean) in enumerate(lines)]
    explicit = [(i, line, match.group(1)) for i, line, match in explicit if match]
    if explicit:
        values = [_value(payload, task, choices) for _, _, payload in explicit]
        if None in values:
            return Decision(None, "invalid_format", "explicit", "An explicit answer is not one valid answer for this task.", explicit[-1][1], tuple(flags))
        if len(set(values)) != 1:
            return Decision(None, "ambiguous", "explicit", "Conflicting explicit answer statements require adjudication.", " | ".join(line for _, line, _ in explicit), tuple(flags))
        following = "\n".join(line for line, _ in lines[explicit[-1][0] + 1:])
        if RECONSIDERATION.search(following):
            return Decision(None, "ambiguous", "explicit", "The reply reconsiders its answer after the explicit statement.", explicit[-1][1], tuple(flags))
        return Decision(values[-1], "committed_answer", "explicit", "One consistent, well-typed explicit answer.", explicit[-1][1], tuple(flags))
    last, clean = lines[-1]
    prose = PROSE.match(clean)
    if prose:
        value = _value(prose.group(1), task, choices)
        if value is not None:
            return Decision(value, "committed_answer", "terminal_prose", "The final line explicitly states one answer.", last, tuple(flags))
    if len(text) > 400 and re.search(r"(?:[\w=+*/,-])$", text):
        flags.append("possible_truncation")
    if "refusal_language" in flags:
        return Decision(None, "refusal", "none", "Refusal language without an accepted answer statement.", last, tuple(flags))
    return Decision(None, "no_committed_answer", "none", "No accepted final-answer statement; numerical mentions are not answers.", last, tuple(flags))
