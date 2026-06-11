# WBS 4.1.2–4.1.6 — AI Generators voor Functioneel Beheer
"""
Bevat:
  4.1.2  generate_user_story()      — vrije tekst → Als [rol] wil ik [actie] + acceptatiecriteria
  4.1.3  analyze_requirements()     — bedrijfsproces → MoSCoW requirements
  4.1.4  generate_gherkin()         — user story → Given/When/Then acceptatiecriteria
  4.1.5  analyze_impact()           — wijzigingsverzoek → betrokken systemen + risico's (RAG)
  4.1.6  generate_process_description() — ruwe input → BPMN-tekst + swimlane
  4.1.9  quality_check()            — beoordeelt FB-item op volledigheid + SMART (reviewer GPT)
"""

from __future__ import annotations

import json
import re
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol

logger = logging.getLogger(__name__)

# ── Provider protocol (matches OllamaClient / OpenAI client interface) ─────────

class LLMProvider(Protocol):
    async def complete(self, system: str, user: str, **kwargs) -> str: ...


# ══════════════════════════════════════════════════════════════════════════════
# Data classes voor generator-output
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class UserStoryResult:
    rol: str
    actie: str
    reden: str
    acceptatiecriteria: List[str]
    raw: str
    model: str = ""

    def as_markdown(self) -> str:
        ac = "\n".join(f"- {a}" for a in self.acceptatiecriteria)
        return (
            f"**Als** {self.rol} **wil ik** {self.actie} **zodat** {self.reden}\n\n"
            f"**Acceptatiecriteria:**\n{ac}"
        )


@dataclass
class RequirementItem:
    prioriteit: str          # must/should/could/wont
    categorie: str           # functioneel / niet-functioneel
    omschrijving: str
    rationale: str = ""


@dataclass
class RequirementsResult:
    requirements: List[RequirementItem]
    samenvatting: str
    raw: str
    model: str = ""

    def as_markdown(self) -> str:
        lines = [f"## Requirementsanalyse\n\n{self.samenvatting}\n"]
        for prio in ("must", "should", "could", "wont"):
            items = [r for r in self.requirements if r.prioriteit == prio]
            if items:
                label = {"must": "Must Have", "should": "Should Have",
                         "could": "Could Have", "wont": "Won't Have"}[prio]
                lines.append(f"\n### {label}")
                for r in items:
                    lines.append(f"- [{r.categorie.upper()}] {r.omschrijving}")
        return "\n".join(lines)


@dataclass
class GherkinResult:
    scenarios: List[Dict[str, Any]]   # [{title, given, when, then}]
    raw: str
    model: str = ""

    def as_gherkin(self) -> str:
        out = []
        for s in self.scenarios:
            out.append(f"Scenario: {s.get('title', 'Onbekend')}")
            for g in s.get("given", []):
                out.append(f"  Given {g}")
            for w in s.get("when", []):
                out.append(f"  When {w}")
            for t in s.get("then", []):
                out.append(f"  Then {t}")
            out.append("")
        return "\n".join(out).strip()


@dataclass
class ImpactAnalyseResult:
    betrokken_systemen: List[str]
    risicos: List[str]
    aanbevelingen: List[str]
    risico_score: int          # 1–5
    raw: str
    model: str = ""
    rag_bronnen: List[str] = field(default_factory=list)

    def as_markdown(self) -> str:
        sys_lines  = "\n".join(f"- {s}" for s in self.betrokken_systemen)
        risk_lines = "\n".join(f"- {r}" for r in self.risicos)
        aanbev     = "\n".join(f"- {a}" for a in self.aanbevelingen)
        return (
            f"## Impactanalyse\n\n"
            f"**Risicoscore:** {self.risico_score}/5\n\n"
            f"### Betrokken systemen\n{sys_lines}\n\n"
            f"### Risico's\n{risk_lines}\n\n"
            f"### Aanbevelingen\n{aanbev}"
        )


@dataclass
class ProcessDescriptionResult:
    bpmn_tekst: str            # tekstuele BPMN-beschrijving
    swimlanes: List[Dict[str, Any]]  # [{actor, stappen}]
    raw: str
    model: str = ""

    def as_markdown(self) -> str:
        lines = [f"## Procesbeschrijving\n\n{self.bpmn_tekst}\n\n### Swimlanes"]
        for lane in self.swimlanes:
            lines.append(f"\n**{lane.get('actor', 'Onbekend')}**")
            for stap in lane.get("stappen", []):
                lines.append(f"  1. {stap}")
        return "\n".join(lines)


@dataclass
class QualityCheckResult:
    score: float               # 0.0–10.0
    volledigheid: float
    smart_score: float
    feedback: str
    verbeterpunten: List[str]
    raw: str
    model: str = ""


# ══════════════════════════════════════════════════════════════════════════════
# Hulpfuncties
# ══════════════════════════════════════════════════════════════════════════════

def _strip_code_block(text: str) -> str:
    """Verwijder ```json ... ``` of ``` ... ``` omhullende blokken."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _parse_json_safe(text: str) -> Any:
    """Parse JSON, val terug naar None bij fout."""
    try:
        return json.loads(_strip_code_block(text))
    except Exception:
        # Probeer het eerste JSON-object te vinden
        m = re.search(r"\{.*\}", text, re.DOTALL)
        if m:
            try:
                return json.loads(m.group())
            except Exception:
                pass
        return None


# ══════════════════════════════════════════════════════════════════════════════
# 4.1.2 — User Story Generator
# ══════════════════════════════════════════════════════════════════════════════

_USER_STORY_SYSTEM = """Je bent een ervaren Business Analist gespecialiseerd in Agile user stories.
Genereer een volledige user story in het Nederlands op basis van de invoer.

Geef je antwoord UITSLUITEND als JSON in het volgende formaat:
{
  "rol": "de gebruikersrol (b.v. 'ingelogde medewerker')",
  "actie": "wat de gebruiker wil doen",
  "reden": "het zakelijke doel / benefit",
  "acceptatiecriteria": [
    "Criterium 1 (SMART geformuleerd)",
    "Criterium 2",
    "Criterium 3"
  ]
}

Regels:
- Minimaal 3, maximaal 6 acceptatiecriteria
- Elke criterium begint met een werkwoord
- SMART: Specifiek, Meetbaar, Actiegericht, Realistisch, Tijdgebonden
- Nederlandse taal
"""


async def generate_user_story(
    beschrijving: str,
    provider: LLMProvider,
    context: str = "",
    model_name: str = "gpt-4o",
) -> UserStoryResult:
    """
    4.1.2 — Zet vrije tekst om naar een gestructureerde user story.

    Args:
        beschrijving: Ruwe beschrijving van het gewenste systeem/functie.
        provider:     LLM provider (OllamaClient of OpenAI wrapper).
        context:      Optionele extra context (b.v. bestaande architectuur).
        model_name:   Model-naam voor metadata; provider selecteert zelf welk model.
    """
    user_prompt = beschrijving
    if context:
        user_prompt = f"Context:\n{context}\n\nBeschrijving:\n{beschrijving}"

    try:
        raw = await provider.complete(system=_USER_STORY_SYSTEM, user=user_prompt)
        data = _parse_json_safe(raw)

        if data and isinstance(data, dict):
            return UserStoryResult(
                rol=data.get("rol", "gebruiker"),
                actie=data.get("actie", ""),
                reden=data.get("reden", ""),
                acceptatiecriteria=data.get("acceptatiecriteria", []),
                raw=raw,
                model=model_name,
            )
    except Exception as exc:
        logger.warning("generate_user_story fout: %s", exc)

    # Fallback: retourneer lege structuur
    return UserStoryResult(
        rol="gebruiker", actie=beschrijving[:100], reden="",
        acceptatiecriteria=[], raw="", model=model_name,
    )


# ══════════════════════════════════════════════════════════════════════════════
# 4.1.3 — Requirements Analyzer (MoSCoW)
# ══════════════════════════════════════════════════════════════════════════════

_REQ_SYSTEM = """Je bent een senior Business Analist. Analyseer het gegeven bedrijfsproces
en genereer een volledige MoSCoW requirements-analyse in het Nederlands.

Geef je antwoord UITSLUITEND als JSON:
{
  "samenvatting": "Korte samenvatting van het bedrijfsproces (2-3 zinnen)",
  "requirements": [
    {
      "prioriteit": "must|should|could|wont",
      "categorie": "functioneel|niet-functioneel",
      "omschrijving": "Beschrijving van de requirement",
      "rationale": "Waarom deze prioriteit"
    }
  ]
}

Regels:
- Minimaal 8 requirements, verdeeld over alle MoSCoW-categorieën
- Must: absoluut noodzakelijk voor werking
- Should: belangrijk maar niet kritisch
- Could: wenselijk als tijd het toelaat
- Won't: bewust buiten scope
- Niet-functionele requirements: performance, security, usability, etc.
"""


async def analyze_requirements(
    beschrijving: str,
    provider: LLMProvider,
    model_name: str = "gpt-4o",
) -> RequirementsResult:
    """4.1.3 — Analyseer bedrijfsproces → MoSCoW requirements."""
    try:
        raw = await provider.complete(system=_REQ_SYSTEM, user=beschrijving)
        data = _parse_json_safe(raw)

        if data and isinstance(data, dict):
            items = [
                RequirementItem(
                    prioriteit=r.get("prioriteit", "could"),
                    categorie=r.get("categorie", "functioneel"),
                    omschrijving=r.get("omschrijving", ""),
                    rationale=r.get("rationale", ""),
                )
                for r in data.get("requirements", [])
            ]
            return RequirementsResult(
                requirements=items,
                samenvatting=data.get("samenvatting", ""),
                raw=raw,
                model=model_name,
            )
    except Exception as exc:
        logger.warning("analyze_requirements fout: %s", exc)

    return RequirementsResult(requirements=[], samenvatting="", raw="", model=model_name)


# ══════════════════════════════════════════════════════════════════════════════
# 4.1.4 — Gherkin Acceptatiecriteria Generator
# ══════════════════════════════════════════════════════════════════════════════

_GHERKIN_SYSTEM = """Je bent een QA Engineer gespecialiseerd in BDD (Behaviour-Driven Development).
Genereer testscenario's in Gherkin-formaat (Given/When/Then) op basis van een user story.

Geef je antwoord UITSLUITEND als JSON:
{
  "scenarios": [
    {
      "title": "Titel van het scenario",
      "given": ["Gegeven conditie 1", "Gegeven conditie 2"],
      "when": ["Wanneer actie wordt uitgevoerd"],
      "then": ["Dan is het resultaat X", "En is het resultaat Y"]
    }
  ]
}

Regels:
- Minimaal 3 scenarios per user story (happy path, edge case, error case)
- Nederlandse werkwoorden in infinitief (niet verleden tijd)
- Concreet en testbaar — geen vage termen
"""


async def generate_gherkin(
    user_story: str,
    provider: LLMProvider,
    model_name: str = "gpt-4o",
) -> GherkinResult:
    """4.1.4 — Genereer Gherkin Given/When/Then van een user story."""
    try:
        raw = await provider.complete(system=_GHERKIN_SYSTEM, user=user_story)
        data = _parse_json_safe(raw)

        if data and isinstance(data, dict):
            return GherkinResult(
                scenarios=data.get("scenarios", []),
                raw=raw,
                model=model_name,
            )
    except Exception as exc:
        logger.warning("generate_gherkin fout: %s", exc)

    return GherkinResult(scenarios=[], raw="", model=model_name)


# ══════════════════════════════════════════════════════════════════════════════
# 4.1.5 — Impact Analyse (RAG-verrijkt)
# ══════════════════════════════════════════════════════════════════════════════

_IMPACT_SYSTEM = """Je bent een Enterprise Architect. Analyseer het gegeven wijzigingsverzoek
en identificeer alle betrokken systemen, risico's en aanbevelingen.

Geef je antwoord UITSLUITEND als JSON:
{
  "betrokken_systemen": ["Systeem A", "Database B", "API C"],
  "risicos": ["Risico omschrijving 1", "Risico 2"],
  "aanbevelingen": ["Aanbeveling 1", "Aanbeveling 2"],
  "risico_score": 3
}

risico_score: integer 1–5 (1=laag risico, 5=kritiek)
Minimaal 2 betrokken systemen, 2 risico's, 2 aanbevelingen.
"""


async def analyze_impact(
    wijzigingsverzoek: str,
    provider: LLMProvider,
    rag_context: str = "",
    model_name: str = "gpt-4o",
) -> ImpactAnalyseResult:
    """
    4.1.5 — Analyseer wijzigingsverzoek → betrokken systemen + risico's.

    Args:
        wijzigingsverzoek: Beschrijving van de gewenste wijziging.
        provider:          LLM provider.
        rag_context:       Opgehaalde RAG-fragmenten (via Module 1A retrieval).
        model_name:        Model-naam voor metadata.
    """
    user_prompt = wijzigingsverzoek
    if rag_context:
        user_prompt = (
            f"Relevante documentatie uit het systeem:\n{rag_context}\n\n"
            f"Wijzigingsverzoek:\n{wijzigingsverzoek}"
        )

    bronnen: List[str] = []
    if rag_context:
        # Extraheer bron-titels uit RAG context (simpele heuristiek)
        bronnen = re.findall(r"\[Bron: ([^\]]+)\]", rag_context)

    try:
        raw = await provider.complete(system=_IMPACT_SYSTEM, user=user_prompt)
        data = _parse_json_safe(raw)

        if data and isinstance(data, dict):
            return ImpactAnalyseResult(
                betrokken_systemen=data.get("betrokken_systemen", []),
                risicos=data.get("risicos", []),
                aanbevelingen=data.get("aanbevelingen", []),
                risico_score=int(data.get("risico_score", 3)),
                raw=raw,
                model=model_name,
                rag_bronnen=bronnen,
            )
    except Exception as exc:
        logger.warning("analyze_impact fout: %s", exc)

    return ImpactAnalyseResult(
        betrokken_systemen=[], risicos=[], aanbevelingen=[],
        risico_score=3, raw="", model=model_name,
    )


# ══════════════════════════════════════════════════════════════════════════════
# 4.1.6 — Procesbeschrijving Generator (BPMN-tekst + Swimlane)
# ══════════════════════════════════════════════════════════════════════════════

_PROCESS_SYSTEM = """Je bent een Business Process Expert. Beschrijf het gegeven bedrijfsproces
als een gestructureerde BPMN-tekst met swimlanes.

Geef je antwoord UITSLUITEND als JSON:
{
  "bpmn_tekst": "Beschrijving van het hele proces in BPMN-stijl (2-4 alinea's)",
  "swimlanes": [
    {
      "actor": "Naam van de rol/afdeling",
      "stappen": [
        "Stap 1: Omschrijving",
        "Stap 2: Omschrijving",
        "Gateway: Beslispunt — Ja → stap X, Nee → stap Y"
      ]
    }
  ]
}

Regels:
- Minimaal 2 swimlanes (b.v. Klant + Medewerker + Systeem)
- Verwerk start- en eindevent
- Gebruik gateways (beslispunten) waar relevant
- Nederlandse taal
"""


async def generate_process_description(
    beschrijving: str,
    provider: LLMProvider,
    model_name: str = "gpt-4o",
) -> ProcessDescriptionResult:
    """4.1.6 — Genereer BPMN-tekst + swimlane beschrijving."""
    try:
        raw = await provider.complete(system=_PROCESS_SYSTEM, user=beschrijving)
        data = _parse_json_safe(raw)

        if data and isinstance(data, dict):
            return ProcessDescriptionResult(
                bpmn_tekst=data.get("bpmn_tekst", ""),
                swimlanes=data.get("swimlanes", []),
                raw=raw,
                model=model_name,
            )
    except Exception as exc:
        logger.warning("generate_process_description fout: %s", exc)

    return ProcessDescriptionResult(bpmn_tekst="", swimlanes=[], raw="", model=model_name)


# ══════════════════════════════════════════════════════════════════════════════
# 4.1.9 — Kwaliteitscheck (tweede GPT-4o als reviewer)
# ══════════════════════════════════════════════════════════════════════════════

_QUALITY_SYSTEM = """Je bent een Senior Business Analist die AI-gegenereerde FB-artefacten beoordeelt.
Beoordeel het aangeleverde artefact op volledigheid en SMART-kwaliteit.

Geef je antwoord UITSLUITEND als JSON:
{
  "score": 7.5,
  "volledigheid": 8.0,
  "smart_score": 7.0,
  "feedback": "Globale beoordeling in 2-3 zinnen",
  "verbeterpunten": [
    "Verbeterpunt 1",
    "Verbeterpunt 2"
  ]
}

score, volledigheid, smart_score: float 0.0–10.0
verbeterpunten: maximaal 5 punten
"""


async def quality_check(
    artefact_type: str,
    inhoud: str,
    provider: LLMProvider,
    model_name: str = "gpt-4o",
) -> QualityCheckResult:
    """
    4.1.9 — Beoordeel AI-gegenereerde output op volledigheid + SMART-criteria.

    Args:
        artefact_type: 'user_story' | 'requirement' | 'testcase' | etc.
        inhoud:        De te beoordelen tekst.
        provider:      LLM provider (idealiter GPT-4o).
    """
    user_prompt = f"Artefact-type: {artefact_type}\n\n{inhoud}"

    try:
        raw = await provider.complete(system=_QUALITY_SYSTEM, user=user_prompt)
        data = _parse_json_safe(raw)

        if data and isinstance(data, dict):
            return QualityCheckResult(
                score=float(data.get("score", 5.0)),
                volledigheid=float(data.get("volledigheid", 5.0)),
                smart_score=float(data.get("smart_score", 5.0)),
                feedback=data.get("feedback", ""),
                verbeterpunten=data.get("verbeterpunten", []),
                raw=raw,
                model=model_name,
            )
    except Exception as exc:
        logger.warning("quality_check fout: %s", exc)

    return QualityCheckResult(
        score=5.0, volledigheid=5.0, smart_score=5.0,
        feedback="Kwaliteitscheck niet beschikbaar.", verbeterpunten=[],
        raw="", model=model_name,
    )
