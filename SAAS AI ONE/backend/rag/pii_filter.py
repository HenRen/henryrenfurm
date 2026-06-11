# WBS 1A.11.2 — PII-filter: detecteert en maskeert PII in chunks
"""
PiiFilter — detecteert en maskeert PII (Personally Identifiable Information)
in tekst-chunks vóór ze worden opgeslagen in de vector-database.

Strategie (gelaagd, snelste eerst):
  1. Regex-patronen voor NL-specifieke PII (BSN, IBAN, kenteken, e-mail, etc.)
  2. spaCy NER (nl_core_news_sm) voor namen, locaties, organisaties — optioneel
     (graceful fallback als spaCy niet geïnstalleerd is)

Masking: PII wordt vervangen door <PII:TYPE> placeholders, bijv. <PII:BSN>.
Het origineel wordt nooit opgeslagen. Alleen de gemaskeerde tekst wordt ingeprocest.

Data-classificatie per bronsysteem (1A.11.1):
  - exact_online: debtor_name (PII), amounts (niet-PII), BSN (hoog risico)
  - afas: employee_name (PII), salary (hoog risico)
  - m365: email_body (PII mogelijk), sharepoint_docs (laag risico)
  - sql: configureerbaar per tabel/kolom
  - api: configureerbaar via YAML
"""
import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

# ── Regex-patronen voor NL PII ────────────────────────────────────────────────

_PATTERNS: List[Tuple[str, re.Pattern]] = [
    # BSN: 9 cijfers (met of zonder spaties/koppeltekens)
    ("BSN", re.compile(r"\b\d{3}[-\s]?\d{3}[-\s]?\d{3}\b")),
    # IBAN NL: NL + 2 cijfers + 4 letters + 10 cijfers
    ("IBAN", re.compile(r"\bNL\d{2}[A-Z]{4}\d{10}\b", re.IGNORECASE)),
    # E-mailadressen
    ("EMAIL", re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")),
    # Telefoonnummers NL (mobiel + vast)
    ("TELEFOON", re.compile(
        r"\b(?:\+31|0031|0)[- ]?(?:\d[- ]?){8,9}\d\b"
    )),
    # Postcode NL: 4 cijfers + spatie? + 2 letters
    ("POSTCODE", re.compile(r"\b\d{4}\s?[A-Z]{2}\b")),
    # Kenteken NL: diverse formaten
    ("KENTEKEN", re.compile(
        r"\b(?:[A-Z]{2}-\d{2}-\d{2}|\d{2}-[A-Z]{2}-\d{2}|\d{2}-\d{2}-[A-Z]{2}|"
        r"[A-Z]{2}-\d{2}-[A-Z]{2}|[A-Z]{2}-[A-Z]{2}-\d{2}|\d{2}-[A-Z]{2}-[A-Z]{2}|"
        r"[A-Z]{3}-\d{2}-[A-Z]|\d-[A-Z]{3}-\d{2})\b"
    )),
]

# ── spaCy optioneel laden ─────────────────────────────────────────────────────

try:
    import spacy as _spacy  # type: ignore
    _NLP = _spacy.load("nl_core_news_sm")
    _SPACY_AVAILABLE = True
    _SPACY_PII_LABELS = {"PERSON", "LOC", "ORG"}  # alleen naam/locatie/org
except Exception:
    _NLP = None
    _SPACY_AVAILABLE = False


@dataclass
class PiiFilterResult:
    """Resultaat van PII-filtering op één tekst."""
    original_length: int
    filtered_text: str
    pii_found: List[str] = field(default_factory=list)   # typen gevonden PII

    @property
    def has_pii(self) -> bool:
        return bool(self.pii_found)


class PiiFilter:
    """
    PII-filter voor gebruik in de extractie-pipeline.

    Gebruik:
        pf = PiiFilter()
        result = pf.filter("Jan Jansen woont op Hoofdstraat 1, 1234 AB Amsterdam")
        print(result.filtered_text)
        # "Jan Jansen woont op Hoofdstraat 1, <PII:POSTCODE> Amsterdam"

    Thread-safe: geen mutable state na constructie.
    """

    def __init__(self, use_spacy: bool = True) -> None:
        self._use_spacy = use_spacy and _SPACY_AVAILABLE

    def filter(self, text: str) -> PiiFilterResult:
        """
        Filtert PII uit de gegeven tekst.
        Retourneert PiiFilterResult met de gefilterde tekst en gevonden typen.
        """
        if not text:
            return PiiFilterResult(original_length=0, filtered_text="")

        original_length = len(text)
        filtered = text
        found_types: List[str] = []

        # Stap 1: Regex-patronen
        for pii_type, pattern in _PATTERNS:
            new_text, count = pattern.subn(f"<PII:{pii_type}>", filtered)
            if count > 0:
                filtered = new_text
                found_types.append(pii_type)

        # Stap 2: spaCy NER (namen, locaties, organisaties)
        if self._use_spacy and _NLP is not None:
            filtered, ner_types = self._apply_ner(filtered)
            found_types.extend(ner_types)

        return PiiFilterResult(
            original_length=original_length,
            filtered_text=filtered,
            pii_found=list(set(found_types)),
        )

    def _apply_ner(self, text: str) -> Tuple[str, List[str]]:
        """Maskeert benoemde entiteiten via spaCy NER."""
        doc = _NLP(text)
        found_types: List[str] = []
        # Vervang van rechts naar links om offsets correct te houden
        entities = [(ent.start_char, ent.end_char, ent.label_) for ent in doc.ents
                    if ent.label_ in _SPACY_PII_LABELS]
        entities.sort(key=lambda e: e[0], reverse=True)

        result = text
        for start, end, label in entities:
            result = result[:start] + f"<PII:{label}>" + result[end:]
            found_types.append(label)

        return result, found_types

    def filter_chunk_content(self, content: str) -> str:
        """
        Convenience method: geeft alleen de gefilterde tekst terug.
        Gebruikt in de sync-pipeline.
        """
        return self.filter(content).filtered_text


# Module-level singleton voor hergebruik
_DEFAULT_FILTER = PiiFilter()


def filter_pii(text: str) -> str:
    """
    Module-level convenience function: filtert PII uit tekst.
    Gebruikt de default PiiFilter instantie.
    """
    return _DEFAULT_FILTER.filter_chunk_content(text)
