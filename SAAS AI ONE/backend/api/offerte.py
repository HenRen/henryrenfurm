# WBS 3.2.4 + 3.4.1 — Offerte Word-document genereren (voor n8n template)
"""
POST /api/v1/offerte/generate-word

Ontvangt offerte-JSON van n8n en genereert een .docx via python-docx.
Geeft het bestand terug als binary download.

Gebruikt door de 'offerte-generator' n8n-workflow (3.2.4).
"""
import io
import logging
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from core.tenant import CurrentTenant

router = APIRouter(prefix="/offerte")
logger = logging.getLogger(__name__)


class OfferteData(BaseModel):
    aanhef: str = "Geachte heer/mevrouw,"
    inleiding: str = ""
    scope_werk: list[str] = []
    investering: str = ""
    voorwaarden: str = ""
    afsluiting: str = ""
    totaalbedrag: float = 0.0


class GenerateWordRequest(BaseModel):
    bedrijfsnaam: str
    contactpersoon: str
    offerte_data: str | OfferteData   # JSON string of direct dict


@router.post("/generate-word")
def generate_word(
    body: GenerateWordRequest,
    ctx: CurrentTenant,
) -> StreamingResponse:
    """
    Genereert een Word-document (.docx) op basis van offerte-JSON.
    Gebruikt python-docx. Geeft binary file terug.
    """
    try:
        from docx import Document
        from docx.shared import Pt, RGBColor
        from docx.enum.text import WD_ALIGN_PARAGRAPH
    except ImportError:
        raise HTTPException(
            status_code=503,
            detail={"error": "python-docx niet geïnstalleerd: pip install python-docx", "code": "DEPENDENCY_MISSING"}
        )

    # Parse offerte-data
    if isinstance(body.offerte_data, str):
        import json
        try:
            raw = json.loads(body.offerte_data)
            offerte = OfferteData(**raw)
        except Exception:
            offerte = OfferteData()
    else:
        offerte = body.offerte_data

    # ── Document opbouwen ─────────────────────────────────────────────────────
    doc = Document()

    # Stijl
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    # Header
    header = doc.add_heading("OFFERTE", level=1)
    header.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_paragraph(f"Datum: {date.today().strftime('%d %B %Y')}")
    doc.add_paragraph(f"Aan: {body.bedrijfsnaam}")
    doc.add_paragraph(f"T.a.v.: {body.contactpersoon}")
    doc.add_paragraph("")

    # Aanhef
    doc.add_paragraph(offerte.aanhef)
    doc.add_paragraph("")

    # Inleiding
    if offerte.inleiding:
        doc.add_paragraph(offerte.inleiding)
        doc.add_paragraph("")

    # Scope
    if offerte.scope_werk:
        doc.add_heading("Scope van het werk", level=2)
        for item in offerte.scope_werk:
            doc.add_paragraph(f"• {item}", style="List Bullet")
        doc.add_paragraph("")

    # Investering
    if offerte.investering:
        doc.add_heading("Investering", level=2)
        doc.add_paragraph(offerte.investering)
        total_para = doc.add_paragraph(f"Totaalbedrag: € {offerte.totaalbedrag:,.2f}".replace(",", "."))
        total_para.runs[0].bold = True
        doc.add_paragraph("")

    # Voorwaarden
    if offerte.voorwaarden:
        doc.add_heading("Algemene voorwaarden", level=2)
        doc.add_paragraph(offerte.voorwaarden)
        doc.add_paragraph("")

    # Afsluiting
    if offerte.afsluiting:
        doc.add_paragraph(offerte.afsluiting)

    doc.add_paragraph("")
    doc.add_paragraph("Met vriendelijke groet,")
    doc.add_paragraph("")
    doc.add_paragraph("_" * 30)
    doc.add_paragraph(ctx.tenant_slug or "AI ONE")

    # ── Exporteer naar bytes ──────────────────────────────────────────────────
    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)

    filename = f"offerte_{body.bedrijfsnaam.replace(' ', '_').lower()[:30]}.docx"
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
