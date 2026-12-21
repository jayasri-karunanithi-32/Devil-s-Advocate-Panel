"""PDF report generator for Final Evaluation reports using ReportLab."""

from __future__ import annotations

import html
import re
from datetime import datetime
from io import BytesIO
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Color palette aligned with the DEVIL executive theme (light-mode print friendly)
COLOR_TEXT = colors.HexColor("#18202C")
COLOR_MUTED = colors.HexColor("#5B6574")
COLOR_BORDER = colors.HexColor("#D8DEE6")
COLOR_BG_SUBTLE = colors.HexColor("#F7F8FA")
COLOR_BG_GOLD = colors.HexColor("#FBF8F1")
COLOR_GOLD = colors.HexColor("#B7892E")
COLOR_SUCCESS = colors.HexColor("#1E7E50")
COLOR_WARNING = colors.HexColor("#B4690E")
COLOR_ERROR = colors.HexColor("#C53030")
COLOR_INFO = colors.HexColor("#2B6CB0")

PERSONA_META: dict[str, dict[str, Any]] = {
    "vc_agent": {
        "code": "VERDICT",
        "role": "Skeptical Venture Capitalist",
        "color": colors.HexColor("#9C7A32"),
    },
    "finance_agent": {
        "code": "QUANT",
        "role": "Financial Analyst",
        "color": colors.HexColor("#2B6CB0"),
    },
    "market_agent": {
        "code": "INSIGHT",
        "role": "Market Realist",
        "color": colors.HexColor("#2F855A"),
    },
}

_INLINE_CODE_RE = re.compile(r"`([^`]+)`")
_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
_ITALIC_RE = re.compile(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)")
_HEADING_RE = re.compile(r"^(#{1,4})\s+(.*)$")
_BULLET_RE = re.compile(r"^[-*]\s+(.*)$")
_NUMBERED_RE = re.compile(r"^(\d+)\.\s+(.*)$")


class NumberedCanvas(canvas.Canvas):
    """Canvas that tracks page count to render 'Page X of Y' footers."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict[str, Any]] = []

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_page_number(total_pages)
            super().showPage()
        super().save()

    def _draw_page_number(self, total_pages: int) -> None:
        page_num = self._pageNumber
        width, _ = A4
        self.saveState()
        self.setStrokeColor(COLOR_BORDER)
        self.setLineWidth(0.5)
        self.line(18 * mm, 14 * mm, width - 18 * mm, 14 * mm)
        self.setFont("Helvetica", 8)
        self.setFillColor(COLOR_MUTED)
        self.drawString(18 * mm, 9.5 * mm, "DEVIL'S ADVOCATE PANEL — FINAL EVALUATION REPORT")
        self.drawRightString(width - 18 * mm, 9.5 * mm, f"Page {page_num} of {total_pages}")
        self.restoreState()


def _sanitize_text(text: str) -> str:
    """Strip control characters that can break PDF/XML rendering."""
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text or "")


def _format_inline_markdown(text: str) -> str:
    """Convert basic inline markdown (**bold**, *italic*, `code`) to ReportLab XML."""
    escaped = html.escape(_sanitize_text(text), quote=False)
    escaped = _INLINE_CODE_RE.sub(r'<font name="Courier" size="9">\1</font>', escaped)
    escaped = _BOLD_RE.sub(r"<b>\1</b>", escaped)
    escaped = _ITALIC_RE.sub(r"<i>\1</i>", escaped)
    return escaped


def _format_display_date(iso_str: str) -> str:
    if not iso_str:
        return ""
    try:
        normalized = iso_str.replace("Z", "+00:00")
        dt = datetime.fromisoformat(normalized)
        return dt.strftime("%b %d, %Y %H:%M UTC")
    except ValueError:
        return iso_str


def _build_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "eyebrow": ParagraphStyle(
            "Eyebrow",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=11,
            textColor=COLOR_GOLD,
            spaceAfter=3,
        ),
        "title": ParagraphStyle(
            "ReportTitle",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=20,
            leading=25,
            textColor=COLOR_TEXT,
            spaceAfter=4,
            alignment=0,
        ),
        "subtitle": ParagraphStyle(
            "ReportSubtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13,
            textColor=COLOR_MUTED,
            spaceAfter=6,
        ),
        "section_heading": ParagraphStyle(
            "SectionHeading",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=17,
            textColor=COLOR_TEXT,
            spaceBefore=12,
            spaceAfter=6,
            keepWithNext=True,
        ),
        "sub_heading": ParagraphStyle(
            "SubHeading",
            parent=base["Heading3"],
            fontName="Helvetica-Bold",
            fontSize=10.5,
            leading=14,
            textColor=COLOR_TEXT,
            spaceBefore=6,
            spaceAfter=3,
            keepWithNext=True,
        ),
        "body": ParagraphStyle(
            "BodyText",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=14,
            textColor=COLOR_TEXT,
            spaceAfter=5,
        ),
        "muted": ParagraphStyle(
            "MutedText",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=12,
            textColor=COLOR_MUTED,
            spaceAfter=4,
        ),
        "bullet": ParagraphStyle(
            "BulletItem",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=14,
            textColor=COLOR_TEXT,
            leftIndent=14,
            firstLineIndent=-9,
            spaceAfter=3.5,
        ),
        "notice": ParagraphStyle(
            "NoticeText",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=12,
            textColor=COLOR_TEXT,
        ),
    }


def _markdown_to_flowables(
    content: str,
    styles: dict[str, ParagraphStyle],
) -> list[Any]:
    """Convert markdown text into ReportLab flowables that break cleanly across pages."""
    flowables: list[Any] = []
    lines = _sanitize_text(content).splitlines()
    paragraph_buf: list[str] = []

    def flush_paragraph() -> None:
        if paragraph_buf:
            joined = " ".join(part.strip() for part in paragraph_buf if part.strip())
            if joined:
                flowables.append(Paragraph(_format_inline_markdown(joined), styles["body"]))
            paragraph_buf.clear()

    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            flush_paragraph()
            continue

        heading_match = _HEADING_RE.match(line)
        if heading_match:
            flush_paragraph()
            flowables.append(
                Paragraph(_format_inline_markdown(heading_match.group(2)), styles["sub_heading"])
            )
            continue

        bullet_match = _BULLET_RE.match(line)
        if bullet_match:
            flush_paragraph()
            flowables.append(
                Paragraph(
                    f"&bull;&nbsp;&nbsp;{_format_inline_markdown(bullet_match.group(1))}",
                    styles["bullet"],
                )
            )
            continue

        numbered_match = _NUMBERED_RE.match(line)
        if numbered_match:
            flush_paragraph()
            num, item_text = numbered_match.groups()
            flowables.append(
                Paragraph(
                    f"<b>{num}.</b>&nbsp;&nbsp;{_format_inline_markdown(item_text)}",
                    styles["bullet"],
                )
            )
            continue

        paragraph_buf.append(line)

    flush_paragraph()
    if not flowables:
        flowables.append(Paragraph("No feedback recorded.", styles["muted"]))
    return flowables


def _build_bullet_section(
    title: str,
    items: list[str],
    accent_color: colors.Color,
    styles: dict[str, ParagraphStyle],
    numbered: bool = False,
) -> list[Any]:
    """Render a Strengths / Weaknesses / Risks / Recommendations section."""
    heading = Paragraph(
        f'<font color="{accent_color.hexval()}">&#9632;</font>&nbsp;&nbsp;{html.escape(title)}',
        styles["sub_heading"],
    )
    if not items:
        return [KeepTogether([heading, Paragraph("None recorded.", styles["muted"])])]

    flowables: list[Any] = []
    for idx, item in enumerate(items, start=1):
        prefix = f"<b>{idx}.</b>&nbsp;&nbsp;" if numbered else "&bull;&nbsp;&nbsp;"
        flowables.append(
            Paragraph(f"{prefix}{_format_inline_markdown(item)}", styles["bullet"])
        )

    # Keep heading attached to at least the first item, while allowing long lists to split
    first_item = flowables[0]
    rest = flowables[1:]
    return [KeepTogether([heading, first_item]), *rest, Spacer(1, 4)]


def generate_evaluation_pdf(evaluation: dict[str, Any]) -> bytes:
    """Generate a formatted PDF byte payload from a Final Evaluation report dict."""
    buffer = BytesIO()
    startup_name = _sanitize_text(str(evaluation.get("startupName") or "Startup Pitch"))
    industry = _sanitize_text(str(evaluation.get("industry") or "General"))
    readiness = _sanitize_text(str(evaluation.get("readiness") or "Evaluation"))
    generated_at = _format_display_date(str(evaluation.get("generatedAt") or ""))
    overall_score = evaluation.get("overallScore", 0)
    is_mocked = bool(evaluation.get("isMocked", False))
    dimensions = evaluation.get("dimensions") or []
    assessments = evaluation.get("agentAssessments") or {}

    def on_later_pages(c: canvas.Canvas, doc: SimpleDocTemplate) -> None:
        c.saveState()
        width, height = A4
        c.setFont("Helvetica", 8)
        c.setFillColor(COLOR_MUTED)
        c.drawString(18 * mm, height - 13 * mm, f"{startup_name} — Final Evaluation")
        c.setStrokeColor(COLOR_BORDER)
        c.setLineWidth(0.5)
        c.line(18 * mm, height - 15.5 * mm, width - 18 * mm, height - 15.5 * mm)
        c.restoreState()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        title=f"{startup_name} - Final Evaluation",
        author="Devil's Advocate Panel",
    )

    styles = _build_styles()
    story: list[Any] = []

    # 1. Header
    story.append(Paragraph("DEVIL'S ADVOCATE PANEL · FINAL REPORT", styles["eyebrow"]))
    story.append(Paragraph(f"{html.escape(startup_name)} — Final Evaluation", styles["title"]))
    meta_parts = [industry]
    if generated_at:
        meta_parts.append(f"Generated {generated_at}")
    meta_parts.append(f"Verdict: {readiness}")
    story.append(Paragraph(html.escape("  ·  ".join(meta_parts)), styles["subtitle"]))
    story.append(HRFlowable(width="100%", thickness=1, color=COLOR_BORDER, spaceAfter=10))

    # 2. Transparency Notice (if mocked)
    if is_mocked:
        notice_para = Paragraph(
            "<b>Simulated Scorecard Notice:</b> The backend currently exposes live multi-agent "
            "interrogation endpoints (/analyze and /chat/{agent_id}) without a dedicated numeric "
            "scoring endpoint. Quantitative scores below are structured client-side estimates "
            "derived from your session transcript.",
            styles["notice"],
        )
        notice_table = Table([[notice_para]], colWidths=[174 * mm])
        notice_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EBF4FF")),
                    ("BOX", (0, 0), (-1, -1), 0.75, COLOR_INFO),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.extend([notice_table, Spacer(1, 10)])

    # 3. Composite Verdict & Diligence Dimension Profile
    story.append(Paragraph("Composite Verdict & Diligence Dimension Profile", styles["section_heading"]))
    story.append(
        Paragraph(
            "Weighted synthesis across strategic moat, unit economics, and market realism.",
            styles["muted"],
        )
    )

    summary_rows: list[list[Any]] = [
        [
            Paragraph("<b>Overall Pitch Score</b>", styles["body"]),
            Paragraph(f"<b>{html.escape(str(overall_score))} / 100</b>", styles["body"]),
            Paragraph(f"<b>{html.escape(readiness)}</b>", styles["body"]),
        ]
    ]
    for dim in dimensions:
        label = html.escape(_sanitize_text(str(dim.get("label", ""))))
        score = html.escape(str(dim.get("score", 0)))
        summary_rows.append(
            [
                Paragraph(label, styles["body"]),
                Paragraph(f"{score} / 100", styles["body"]),
                Paragraph("Diligence Axis", styles["muted"]),
            ]
        )

    summary_table = Table(summary_rows, colWidths=[72 * mm, 38 * mm, 64 * mm], repeatRows=1)
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), COLOR_BG_GOLD),
                ("BACKGROUND", (0, 1), (-1, -1), COLOR_BG_SUBTLE),
                ("BOX", (0, 0), (-1, -1), 0.75, COLOR_BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.extend([summary_table, Spacer(1, 10)])

    # 4. Investor Panel Assessments (VERDICT, QUANT, INSIGHT)
    story.append(Paragraph("Investor Panel Assessments", styles["section_heading"]))

    for agent_id in ("vc_agent", "finance_agent", "market_agent"):
        meta = PERSONA_META[agent_id]
        assessment = assessments.get(agent_id) or {}
        score = assessment.get("score", 0)
        verdict_summary = str(assessment.get("verdictSummary") or "No feedback recorded.")
        key_findings = assessment.get("keyFindings") or []

        header_left = Paragraph(
            f'<font color="{meta["color"].hexval()}"><b>{meta["code"]}</b></font>'
            f' &nbsp;&middot;&nbsp; {html.escape(meta["role"])}',
            styles["sub_heading"],
        )
        header_right = Paragraph(
            f"<b>{html.escape(str(score))}</b> / 100",
            ParagraphStyle(
                f"Score_{agent_id}",
                parent=styles["sub_heading"],
                alignment=2,
            ),
        )
        agent_header = Table([[header_left, header_right]], colWidths=[134 * mm, 40 * mm])
        agent_header.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), COLOR_BG_SUBTLE),
                    ("LINEBELOW", (0, 0), (-1, -1), 1.2, meta["color"]),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )

        body_flowables = _markdown_to_flowables(verdict_summary, styles)
        # Keep the agent header attached to the first paragraph/block of its response
        story.append(KeepTogether([agent_header, Spacer(1, 5), body_flowables[0]]))
        story.extend(body_flowables[1:])

        if key_findings:
            story.append(Paragraph("<b>Key Findings</b>", styles["muted"]))
            for finding in key_findings:
                story.append(
                    Paragraph(
                        f"&bull;&nbsp;&nbsp;{_format_inline_markdown(str(finding))}",
                        styles["bullet"],
                    )
                )

        story.append(Spacer(1, 8))

    # 5. Strengths, Weaknesses, Major Risks, Recommendations
    story.append(Paragraph("Strategic Takeaways & Action Plan", styles["section_heading"]))
    story.extend(
        _build_bullet_section(
            "Business Strengths",
            [str(x) for x in (evaluation.get("strengths") or [])],
            COLOR_SUCCESS,
            styles,
        )
    )
    story.extend(
        _build_bullet_section(
            "Identified Weaknesses",
            [str(x) for x in (evaluation.get("weaknesses") or [])],
            COLOR_WARNING,
            styles,
        )
    )
    story.extend(
        _build_bullet_section(
            "Major Risks",
            [str(x) for x in (evaluation.get("majorRisks") or [])],
            COLOR_ERROR,
            styles,
        )
    )
    story.extend(
        _build_bullet_section(
            "Improvement Recommendations",
            [str(x) for x in (evaluation.get("recommendations") or [])],
            COLOR_GOLD,
            styles,
            numbered=True,
        )
    )

    doc.build(story, onLaterPages=on_later_pages, canvasmaker=NumberedCanvas)
    return buffer.getvalue()


def build_report_filename(startup_name: str) -> str:
    """Return a safe, clean PDF filename for Content-Disposition."""
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", _sanitize_text(startup_name)).strip("_")
    if not slug:
        slug = "startup"
    return f"{slug}_final_evaluation.pdf"
