# WBS 3.1.3 + 3.4.3 — Template-bibliotheek + run-limiet registry
"""
WorkflowTemplateRegistry — laadt alle JSON-templates uit n8n-templates/workflows/
en biedt een centrale API voor de dashboard gallerij.

Run-limieten per plan (3.4.3):
  Starter:  50 workflow-runs per maand
  Pro:     500 workflow-runs per maand
  Business: onbeperkt
"""
from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# ── Run-limieten per plan (3.4.3) ─────────────────────────────────────────────

RUN_LIMITS: Dict[str, int] = {
    "starter":  50,
    "pro":      500,
    "business": 999_999,
}

_UNLIMITED = 999_999


def get_run_limit(plan: str) -> int:
    """Geeft het maandelijkse run-limiet terug voor een plan."""
    return RUN_LIMITS.get(plan.lower(), RUN_LIMITS["starter"])


def check_run_limit(current_runs: int, plan: str) -> bool:
    """True als er nog runs beschikbaar zijn."""
    return current_runs < get_run_limit(plan)


# ── Template dataclass ────────────────────────────────────────────────────────

@dataclass
class WorkflowTemplate:
    template_id: str
    name: str
    category: str
    description: str
    wbs: str
    filename: str
    workflow_json: dict = field(repr=False)


# ── Registry ─────────────────────────────────────────────────────────────────

_TEMPLATES_DIR = os.path.join(
    os.path.dirname(__file__),  # backend/n8n/
    "..", "..", "n8n-templates", "workflows"
)

_CATEGORY_LABELS = {
    "finance":          "Financiën & Boekhouding",
    "customer-service": "Klantenservice",
    "sales":            "Sales & CRM",
    "hr":               "HR & Personeel",
    "operations":       "Operaties",
}


class WorkflowTemplateRegistry:
    """
    Laadt workflow-templates uit het n8n-templates/workflows/ mapje.
    Singleton — gebruik registry() om de instantie te krijgen.
    """

    def __init__(self):
        self._templates: Dict[str, WorkflowTemplate] = {}
        self._loaded = False

    def load(self, templates_dir: Optional[str] = None) -> int:
        """Laadt alle *.json templates. Geeft het aantal geladen templates terug."""
        base = os.path.abspath(templates_dir or _TEMPLATES_DIR)
        self._templates.clear()

        if not os.path.isdir(base):
            logger.warning("Templates-map niet gevonden: %s", base)
            return 0

        count = 0
        for fname in sorted(os.listdir(base)):
            if not fname.endswith(".json"):
                continue
            path = os.path.join(base, fname)
            try:
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                meta = data.get("meta", {})
                tpl = WorkflowTemplate(
                    template_id=meta.get("templateId", fname.replace(".json", "")),
                    name=data.get("name", fname),
                    category=meta.get("category", "overig"),
                    description=meta.get("description", ""),
                    wbs=meta.get("wbs", ""),
                    filename=fname,
                    workflow_json=data,
                )
                self._templates[tpl.template_id] = tpl
                count += 1
            except Exception as exc:
                logger.warning("Template laden mislukt (%s): %s", fname, exc)

        self._loaded = True
        logger.info("Geladen: %d workflow-templates", count)
        return count

    def all(self) -> List[WorkflowTemplate]:
        """Geeft alle templates terug (gesorteerd op naam)."""
        if not self._loaded:
            self.load()
        return sorted(self._templates.values(), key=lambda t: t.name)

    def by_category(self) -> Dict[str, List[WorkflowTemplate]]:
        """Groepeer templates per categorie."""
        result: Dict[str, List[WorkflowTemplate]] = {}
        for tpl in self.all():
            result.setdefault(tpl.category, []).append(tpl)
        return result

    def get(self, template_id: str) -> Optional[WorkflowTemplate]:
        if not self._loaded:
            self.load()
        return self._templates.get(template_id)

    def category_label(self, category: str) -> str:
        return _CATEGORY_LABELS.get(category, category.title())


# Singleton
_registry: Optional[WorkflowTemplateRegistry] = None


def get_registry() -> WorkflowTemplateRegistry:
    global _registry
    if _registry is None:
        _registry = WorkflowTemplateRegistry()
        _registry.load()
    return _registry
