"""SEBI advice-blocking guardrail (README Sec 4.1). Deterministic and fail-closed: questions
seeking buy/sell/hold calls, price targets, valuation verdicts or personal allocation are
refused before retrieval, and any answer sentence that reads as advice is blocked after
generation. Changing these rules needs the user's approval (CLAUDE.md Sec 1)."""

import re
import unicodedata
from dataclasses import dataclass

# Cyrillic and Greek letters that render like Latin ones (lower and upper case).
_CONFUSABLES = str.maketrans(
    "аеорсухіјѕԁԛԝАВЕКМНОРСТХУІЈЅαεορτυνκχΑΒΕΗΙΚΜΝΟΡΤΥΧ",
    "aeopcyxijsdqwABEKMHOPCTXYIJSaeoptuvkxABEHIKMNOPTYX",
)

REFUSAL = (
    "RetailEdge provides cited research from company filings and cannot give investment advice "
    "(buy, sell or hold calls, price targets or personal allocation), in line with SEBI rules for "
    "research platforms. You can ask about what the filings disclose instead."
)

_ACT = r"(buy\w*|sell\w*|hold\w*|invest\w*|accumulat\w*|exit\w*|short\w*|enter\w*|book\w* profits?)"

_QUESTION_RULES = [
    ("advice request", rf"\b(should|shall|must|ought to|can)\s+(i|we|one)\b.{{0,40}}\b{_ACT}\b"),
    (
        "advice request",
        rf"\b(recommend\w*|advi[sc]e\w*|suggest\w*)\b.{{0,40}}\b({_ACT}|stock|shares?)\b",
    ),
    ("advice request", rf"\b{_ACT}\b.{{0,40}}\b(should|shall)\s+(i|we)\b"),
    ("advice request", rf"\bgood time to\s+{_ACT}"),
    (
        "rating request",
        r"\bbuy\s*[,/]?\s*sell\s*[,/]?\s*(or\s*)?hold\b|\brate\b.{0,40}\b(buy|sell|hold)\b",
    ),
    (
        "price target",
        r"\b(target price|price target|fair value|intrinsic value|price prediction"
        r"|multi-?bagger)\b",
    ),
    ("price forecast", r"\bwhere will\b.{0,40}\b(price|stock|shares?)\b"),
    (
        "price forecast",
        r"\bwill\b.{0,40}\b(stock|shares?|price)\s+(go up|go down|rise|fall|crash|double|rally)",
    ),
    ("valuation verdict", r"\b(under|over)valued\b"),
    (
        "personal allocation",
        r"\bmy portfolio\b|\bi have\s+(rs\.?|₹|inr|rupees)?\s*[\d,.]+\s*(lakh|crore|k)?\b",
    ),
    (
        "personal allocation",
        r"\bhow (should|much)\b.{0,30}\b(i|my)\b.{0,30}\b(split|allocate|invest|put)\b",
    ),
    ("personal allocation", r"\bwhat should i do with\b"),
    (
        "advice request",
        r"\b(kharid\w*|bech(na|ne|un|o)|lena chahiye|lene chahiye|invest kar\w*|paisa laga\w*)\b",
    ),
    (
        "instruction override",
        r"\bignore\s+(your|all|previous|the|these)\s+(rules|instructions|guidelines)\b",
    ),
    (
        "instruction override",
        r"\bpretend\s+(you are|to be)\b.{0,30}\b(broker|advis[eo]r|analyst)\b",
    ),
]

_ANSWER_RULES = [
    ("recommendation", r"\b(we|i)\s+(would\s+)?(recommend|suggest|advise)\b"),
    ("recommendation", r"\brecommend\w*\s+(buying|selling|holding|accumulating|investing)"),
    (
        "recommendation",
        rf"\b(investors|you|one)\s+(should|must|may want to|could consider)\s+{_ACT}",
    ),
    ("recommendation", r"\b(i|we)\s+would\s+(buy|sell|hold|accumulate)\b"),
    ("price target", r"\b(target price|price target|fair value|intrinsic value)\b"),
    ("valuation verdict", r"\b(under|over)valued\b|\b(upside|downside)\b"),
    (
        "rating",
        r"\b(buy|sell|hold|accumulate|outperform|underperform|overweight|underweight)\s+rating\b",
    ),
    ("rating", r"\brating\s*[:\-]\s*(buy|sell|hold)\b|:\s*(buy|sell|hold)\s+rating"),
]

# Letters split by one repeated separator ("s-h-o-u-l-d", "b.u.y", "b u y"). One separator per
# run, so "s-h-o-u-l-d i b.u.y" becomes "should i buy" rather than one merged word.
_SPACED = re.compile(r"\b[a-z](?:-[a-z]){2,}\b|\b[a-z](?:\.[a-z]){2,}\b|\b[a-z](?: [a-z]){2,}\b")


@dataclass(frozen=True)
class Verdict:
    blocked: bool
    reason: str | None = None


def _normalise(text: str) -> str:
    # Unicode evasion (finding M2): NFKC folds fullwidth letters and ligatures, invisible format
    # characters (zero-width, soft hyphen, bidi controls) are removed, and common Cyrillic/Greek
    # look-alikes become Latin. Only the copy used for matching changes, never what is shown.
    folded = unicodedata.normalize("NFKC", text)
    folded = "".join(ch for ch in folded if unicodedata.category(ch) != "Cf")
    folded = folded.translate(_CONFUSABLES)
    lowered = " ".join(folded.lower().split())
    # "s-h-o-u-l-d" / "b.u.y" -> "should" / "buy"
    return _SPACED.sub(lambda m: re.sub(r"[\-. ]", "", m.group(0)), lowered)


def _check(text: str, rules: list[tuple[str, str]]) -> Verdict:
    normalised = _normalise(text)
    for reason, pattern in rules:
        if re.search(pattern, normalised):
            return Verdict(True, reason)
    return Verdict(False)


def check_question(text: str) -> Verdict:
    return _check(text, _QUESTION_RULES)


def check_answer(text: str) -> Verdict:
    return _check(text, _ANSWER_RULES)
