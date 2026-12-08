"""Indian financial abbreviations. Expansions are appended, never substituted, so BM25 still
matches the exact jargon while the dense model and other spellings match the long form."""

import re

GLOSSARY = {
    "GNPA": "gross non-performing assets gross NPA",
    "NNPA": "net non-performing assets net NPA",
    "NPA": "non-performing assets",
    "NIM": "net interest margin",
    "NII": "net interest income",
    "CASA": "current account savings account",
    "CAR": "capital adequacy ratio",
    "CRAR": "capital adequacy ratio",
    "LCR": "liquidity coverage ratio",
    "PCR": "provision coverage ratio",
    "PAT": "profit after tax",
    "PBT": "profit before tax",
    "ROA": "return on assets",
    "ROE": "return on equity",
    "EPS": "earnings per share",
    "AUM": "assets under management",
    "VNB": "value of new business",
    "NBM": "new business margin",
    "GWP": "gross written premium",
    "GDPI": "gross direct premium income",
    "CD": "credit deposit ratio",
    "QOQ": "quarter on quarter",
    "YOY": "year on year",
}
_WORD = re.compile(r"\b[A-Za-z]{2,5}\b")


def expand_query(query: str) -> str:
    additions: list[str] = []
    for word in _WORD.findall(query):
        expansion = GLOSSARY.get(word.upper()) if word.isupper() else None
        if expansion and expansion not in additions:
            additions.append(expansion)
    return f"{query} ({'; '.join(additions)})" if additions else query
