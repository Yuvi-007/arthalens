"""Company scope for a question. Indexed companies (and subsidiaries covered by their filings)
map to ISINs; any other NSE-listed company named in the question is reported as unindexed, so
the engine can answer "Not disclosed in indexed filings" instead of citing the wrong company."""

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path

# Group entities whose numbers appear in the parent's filings. Reviewed by hand.
GROUP_ALIASES = {
    "INE040A01034": ["HDFC Bank", "HDFCBANK", "HDFC", "HDFC ERGO", "HDB Financial"],
    "INE918I01026": [
        "Bajaj Finserv",
        "BAJAJFINSV",
        "Bajaj Life",
        "Bajaj Allianz",
        "Bajaj General",
        "Bajaj Finance",
        "Bajaj Housing Finance",
        "Bajaj AMC",
        "Bajaj Finserv Health",
    ],
}
_SUFFIX = re.compile(r"\s+(limited|ltd\.?)$", re.IGNORECASE)


@dataclass(frozen=True)
class Scope:
    isins: set[str] = field(default_factory=set)
    unindexed: list[str] = field(default_factory=list)


def load_listed_companies(path: Path) -> list[tuple[str, str]]:
    """(symbol, name) pairs from NSE's EQUITY_L.csv; empty if the file is absent."""
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        rows = csv.reader(handle)
        next(rows, None)
        return [(r[0].strip(), r[1].strip()) for r in rows if len(r) > 1 and r[0].strip()]


def _pattern(text: str, case_sensitive: bool) -> re.Pattern[str]:
    flags = 0 if case_sensitive else re.IGNORECASE
    return re.compile(rf"(?<![A-Za-z0-9]){re.escape(text)}(?![A-Za-z0-9])", flags)


class EntityResolver:
    def __init__(self, indexed: dict[str, list[str]], listed: list[tuple[str, str]]) -> None:
        aliases = [(a, isin) for isin, names in indexed.items() for a in names]
        aliases.sort(key=lambda item: -len(item[0]))  # longest first, so it wins the span
        self._indexed = [(_pattern(a, case_sensitive=False), isin) for a, isin in aliases]
        self._listed: list[tuple[re.Pattern[str], str]] = []
        for symbol, name in listed:
            base = _SUFFIX.sub("", name).strip()
            if len(base) >= 3:
                # All-caps names (ITC) and symbols (INFY) only match when written in capitals.
                self._listed.append((_pattern(base, case_sensitive=base.isupper()), name))
            if len(symbol) >= 3:
                self._listed.append((_pattern(symbol, case_sensitive=True), name))

    def resolve(self, question: str) -> Scope:
        text = question
        isins: set[str] = set()
        for pattern, isin in self._indexed:
            if pattern.search(text):
                isins.add(isin)
                text = pattern.sub(" ", text)  # mask, so listed names can't re-match it
        unindexed: list[str] = []
        for pattern, name in self._listed:
            if name not in unindexed and pattern.search(text):
                unindexed.append(name)
        return Scope(isins, unindexed)
