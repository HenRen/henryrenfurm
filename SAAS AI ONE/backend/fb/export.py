# WBS 4.1.10 — Export naar Word (.docx) voor FB-documenten
"""
Genereert een requirements-document in .docx-formaat via python-docx.
Ondersteunt:
  - User stories
  - MoSCoW requirements
  - Gherkin acceptatiecriteria
  - Impactanalyse
  - Procesbeschrijving
"""

from __future__ import annotations

import io
import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


def build_fb_document(
    project_naam: str,
    items: List[Dict[str, Any]],
    tenant_naam: str = "",
    versie: str = "1.0",
) -> bytes:
    """
    4.1.10 — Bouw een .docx bestand met alle meegegeven FB-items.

    Args:
        project_naam: Naam van het project (kopregel).
        items:        Lijst van FB-items — elk dict met 'type', 'titel', 'inhoud'.
        tenant_naam:  Klantnaam voor header.
        versie:       Document versienummer.

    Returns:
        bytes: De .docx bestandsinhoud.

    Raises:
        ImportError: Als python-docx niet beschikbaar is.
    """
    try:
        from docx import Document
        from docx.shared import Pt, RGBColor
        from docx.enum.text import WD_ALIGN_PARAGRAPH
    except ImportError as exc:
        raise ImportError(
            "python-docx is niet geïnstalleerd. Voeg 'python-docx' toe aan requirements.txt."
        ) from exc

    doc = Document()

    # ── Stijlen instellen ──────────────────────────────────────────────────────
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    # ── Titelpagina ───────────────────────────────────────────────────────────
    title = doc.add_heading(project_naam, level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = meta.add_run(f"Functioneel Beheer Document  |  v{versie}")
    run.font.color.rgb = RGBColor(0x6B, 0x72, 0x80)
    run.font.size = Pt(10)

    if tenant_naam:
        klant = doc.add_paragraph()
        klant.alignment = WD_ALIGN_PARAGRAPH.CENTER
        klant.add_run(f"Klant: {tenant_naam}").bold = True

    doc.add_page_break()

    # ── Inhoudsopgave placeholder ──────────────────────────────────────────────
    doc.add_heading("Inhoudsopgave", level=1)
    doc.add_paragraph("[Automatisch gegenereerde inhoudsopgave — bijwerken na openen in Word]")
    doc.add_page_break()

    # ── Type-labels ───────────────────────────────────────────────────────────
    TYPE_LABELS = {
        "user_story":          "User Story",
        "requirement":         "Requirement",
        "testcase":            "Testcase",
        "acceptatiecriterium": "Acceptatiecriterium",
        "procesbeschrijving":  "Procesbeschrijving",
        "impactanalyse":       "Impactanalyse",
    }

    # ── Items per type groeperen ───────────────────────────────────────────────
    grouped: Dict[str, List[Dict]] = {}
    for item in items:
        t = item.get("type", "requirement")
        grouped.setdefault(t, []).append(item)

    for item_type, type_items in grouped.items():
        label = TYPE_LABELS.get(item_type, item_type.replace("_", " ").title())
        doc.add_heading(label + "s", level=1)

        for idx, item in enumerate(type_items, 1):
            titel = item.get("titel", f"{label} {idx}")
            inhoud = item.get("inhoud", "")
            status = item.get("status", "concept")
            prioriteit = item.get("prioriteit", "medium")
            ai_model = item.get("ai_model", "")
            kw_score = item.get("kwaliteits_score")
            versie_nr = item.get("versie", 1)

            # Sectie-header
            doc.add_heading(f"{idx}. {titel}", level=2)

            # Meta-tabel
            tbl = doc.add_table(rows=1, cols=4)
            tbl.style = "Table Grid"
            hdr = tbl.rows[0].cells
            hdr[0].text = f"Status: {status}"
            hdr[1].text = f"Prioriteit: {prioriteit}"
            hdr[2].text = f"Versie: {versie_nr}"
            hdr[3].text = f"AI-model: {ai_model}" if ai_model else "AI-model: —"
            for cell in hdr:
                for para in cell.paragraphs:
                    for run in para.runs:
                        run.font.size = Pt(9)

            if kw_score is not None:
                doc.add_paragraph(f"Kwaliteitsscore: {kw_score}/10", style="Caption")

            doc.add_paragraph()

            # Inhoud
            for line in inhoud.split("\n"):
                if line.startswith("## ") or line.startswith("# "):
                    doc.add_heading(line.lstrip("# ").strip(), level=3)
                elif line.startswith("### "):
                    doc.add_heading(line.lstrip("# ").strip(), level=4)
                elif line.startswith("- ") or line.startswith("* "):
                    doc.add_paragraph(line[2:], style="List Bullet")
                elif line.startswith("1. "):
                    doc.add_paragraph(line[3:], style="List Number")
                elif line.startswith("**") and line.endswith("**"):
                    p = doc.add_paragraph()
                    p.add_run(line.strip("*")).bold = True
                elif line.strip():
                    doc.add_paragraph(line)

            doc.add_paragraph()

    # ── Sla op als bytes ──────────────────────────────────────────────────────
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
