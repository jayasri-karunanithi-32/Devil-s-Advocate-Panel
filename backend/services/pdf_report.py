"""PDF report generator for Final Evaluation reports using ReportLab."""

from __future__ import annotations

import html
import os
import re
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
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

_PRINTABLE_WIDTH = A4[0] - 36 * mm

_INLINE_CODE_RE = re.compile(r"`([^`]+)`")
_LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
_BOLD_ITALIC_RE = re.compile(r"\*\*\*(.+?)\*\*\*")
_BOLD_RE = re.compile(r"\*\*(.+?)\*\*|__(.+?)__")
_ITALIC_RE = re.compile(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)|(?<!\w)_([^_]+?)_(?!\w)")
_STRIKE_RE = re.compile(r"~~(.+?)~~")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
_HR_RE = re.compile(r"^\s*([-*_])(?:\s*\1){2,}\s*$")
_BLOCKQUOTE_RE = re.compile(r"^\s*>\s?(.*)$")
_BULLET_RE = re.compile(r"^[-*+\u2022]\s+(.*)$")
_NUMBERED_RE = re.compile(r"^(\d+)[.)]\s+(.*)$")
_TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)*\|?\s*$")

_UNICODE_SYMBOL_FALLBACKS = {
    "\u2705": "\u2713",  # ✅ -> ✓
    "\u274c": "\u2717",  # ❌ -> ✗
    "\u26a0": "[!]",     # ⚠ -> [!]
    "\ufe0f": "",        # variation selector
    "\u200b": "",        # zero-width space
    "\u200c": "",
    "\u200d": "",
    "\ufeff": "",
}

_UNICODE_FONTS_READY = False
_UNICODE_FONT_MAP: dict[str, str] = {}
_UNICODE_GLYPH_SETS: dict[str, set[int]] = {}


def _ensure_unicode_fonts() -> None:
    """Register Unicode-capable TTF fonts once if available on the host OS."""
    global _UNICODE_FONTS_READY
    if _UNICODE_FONTS_READY:
        return
    _UNICODE_FONTS_READY = True

    font_dirs = [
        Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts",
        Path("/usr/share/fonts/truetype/dejavu"),
        Path("/usr/share/fonts/truetype/liberation"),
        Path("/usr/share/fonts/dejavu"),
    ]

    candidates = {
        "regular": ["DejaVuSans.ttf", "arial.ttf", "segoeui.ttf", "LiberationSans-Regular.ttf"],
        "bold": ["DejaVuSans-Bold.ttf", "arialbd.ttf", "segoeuib.ttf", "LiberationSans-Bold.ttf"],
        "italic": ["DejaVuSans-Oblique.ttf", "ariali.ttf", "segoeuii.ttf", "LiberationSans-Italic.ttf"],
        "bold_italic": [
            "DejaVuSans-BoldOblique.ttf",
            "arialbi.ttf",
            "segoeuiz.ttf",
            "LiberationSans-BoldItalic.ttf",
        ],
        "mono": ["DejaVuSansMono.ttf", "consola.ttf", "LiberationMono-Regular.ttf"],
    }

    for variant, filenames in candidates.items():
        for directory in font_dirs:
            if not directory.is_dir():
                continue
            found = False
            for fname in filenames:
                path = directory / fname
                if path.is_file():
                    font_name = f"DEVIL_Unicode_{variant}"
                    try:
                        tt = TTFont(font_name, str(path))
                        pdfmetrics.registerFont(tt)
                        _UNICODE_FONT_MAP[variant] = font_name
                        _UNICODE_GLYPH_SETS[font_name] = set(tt.face.charToGlyph.keys())
                        found = True
                        break
                    except Exception:
                        continue
            if found:
                break


def _is_winansi(ch: str) -> bool:
    try:
        ch.encode("cp1252")
        return True
    except UnicodeEncodeError:
        return False


def _pick_unicode_font(bold: bool = False, italic: bool = False, mono: bool = False) -> str | None:
    _ensure_unicode_fonts()
    if mono and "mono" in _UNICODE_FONT_MAP:
        return _UNICODE_FONT_MAP["mono"]
    if bold and italic and "bold_italic" in _UNICODE_FONT_MAP:
        return _UNICODE_FONT_MAP["bold_italic"]
    if bold and "bold" in _UNICODE_FONT_MAP:
        return _UNICODE_FONT_MAP["bold"]
    if italic and "italic" in _UNICODE_FONT_MAP:
        return _UNICODE_FONT_MAP["italic"]
    return _UNICODE_FONT_MAP.get("regular")


def _wrap_unicode_chars(text: str, bold: bool = False, italic: bool = False, mono: bool = False) -> str:
    """Wrap non-WinAnsi characters in a Unicode TTF <font> tag so they never render as tofu."""
    if all(_is_winansi(ch) for ch in text):
        return text

    font_name = _pick_unicode_font(bold=bold, italic=italic, mono=mono)
    glyphs = _UNICODE_GLYPH_SETS.get(font_name or "", set())

    out: list[str] = []
    unicode_buf: list[str] = []

    def flush_unicode() -> None:
        if not unicode_buf:
            return
        run = "".join(unicode_buf)
        unicode_buf.clear()
        if font_name:
            out.append(f'<font name="{font_name}">{run}</font>')
        else:
            out.append(run)

    for ch in text:
        mapped = _UNICODE_SYMBOL_FALLBACKS.get(ch, ch)
        if not mapped:
            continue
        for sub_ch in mapped:
            if _is_winansi(sub_ch):
                flush_unicode()
                out.append(sub_ch)
            elif font_name and (not glyphs or ord(sub_ch) in glyphs):
                unicode_buf.append(sub_ch)
            else:
                flush_unicode()
                # Skip unrenderable emoji/tofu glyphs cleanly
                if ord(sub_ch) < 0x1F000:
                    out.append("?")
    flush_unicode()
    return "".join(out)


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


def _format_inline_markdown(text: str, *, base_bold: bool = False) -> str:
    """Convert inline markdown (**bold**, *italic*, `code`, links) to ReportLab XML."""
    clean = _sanitize_text(text)
    code_tokens: list[str] = []

    def _stash_code(match: re.Match[str]) -> str:
        idx = len(code_tokens)
        escaped_code = html.escape(match.group(1), quote=False)
        wrapped_code = _wrap_unicode_chars(escaped_code, mono=True)
        code_tokens.append(f'<font name="Courier" size="8.5">{wrapped_code}</font>')
        return f"\x00CODE{idx}\x00"

    tokenized = _INLINE_CODE_RE.sub(_stash_code, clean)

    link_tokens: list[str] = []

    def _stash_link(match: re.Match[str]) -> str:
        idx = len(link_tokens)
        label = _wrap_unicode_chars(html.escape(match.group(1), quote=False), bold=base_bold)
        href = html.escape(match.group(2), quote=True)
        link_tokens.append(f'<link href="{href}" color="#2B6CB0"><u>{label}</u></link>')
        return f"\x00LINK{idx}\x00"

    tokenized = _LINK_RE.sub(_stash_link, tokenized)
    escaped = html.escape(tokenized, quote=False)

    # Bold + italic, bold, italic, strikethrough
    escaped = _BOLD_ITALIC_RE.sub(
        lambda m: f"<b><i>{_wrap_unicode_chars(m.group(1), bold=True, italic=True)}</i></b>",
        escaped,
    )
    escaped = _BOLD_RE.sub(
        lambda m: f"<b>{_wrap_unicode_chars(m.group(1) or m.group(2) or '', bold=True)}</b>",
        escaped,
    )
    escaped = _ITALIC_RE.sub(
        lambda m: f"<i>{_wrap_unicode_chars(m.group(1) or m.group(2) or '', bold=base_bold, italic=True)}</i>",
        escaped,
    )
    escaped = _STRIKE_RE.sub(r"<strike>\1</strike>", escaped)
    # Remove any stray/unmatched ** markers so raw markdown never leaks
    escaped = escaped.replace("**", "")

    # Wrap remaining top-level non-WinAnsi characters outside tags
    parts = re.split(r"(<[^>]+>|\x00(?:CODE|LINK)\d+\x00)", escaped)
    for i, part in enumerate(parts):
        if not part or part.startswith("<") or part.startswith("\x00"):
            continue
        parts[i] = _wrap_unicode_chars(part, bold=base_bold)
    result = "".join(parts)

    for idx, token in enumerate(code_tokens):
        result = result.replace(f"\x00CODE{idx}\x00", token)
    for idx, token in enumerate(link_tokens):
        result = result.replace(f"\x00LINK{idx}\x00", token)
    return result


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
        "cell_heading": ParagraphStyle(
            "CellHeading",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10.5,
            leading=14,
            textColor=COLOR_TEXT,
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
        "blockquote": ParagraphStyle(
            "BlockQuote",
            parent=base["Normal"],
            fontName="Helvetica-Oblique",
            fontSize=9.2,
            leading=13.5,
            textColor=COLOR_MUTED,
            leftIndent=12,
            rightIndent=6,
            spaceBefore=3,
            spaceAfter=5,
        ),
        "code_block": ParagraphStyle(
            "CodeBlock",
            parent=base["Normal"],
            fontName="Courier",
            fontSize=8.2,
            leading=11.5,
            textColor=COLOR_TEXT,
        ),
        "table_header": ParagraphStyle(
            "TableHeader",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11.5,
            textColor=COLOR_TEXT,
        ),
        "table_cell": ParagraphStyle(
            "TableCell",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11.5,
            textColor=COLOR_TEXT,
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


def _split_table_row(line: str) -> list[str]:
    """Split a Markdown pipe-table row into trimmed cell strings."""
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|") and not stripped.endswith("\\|"):
        stripped = stripped[:-1]
    cells = re.split(r"(?<!\\)\|", stripped)
    return [cell.replace(r"\|", "|").strip() for cell in cells]


def _parse_table_alignments(sep_line: str, col_count: int) -> list[int]:
    """Return ReportLab alignment constants for each column from a Markdown separator row."""
    raw_cells = _split_table_row(sep_line)
    alignments: list[int] = []
    for idx in range(col_count):
        token = raw_cells[idx].strip() if idx < len(raw_cells) else ""
        left = token.startswith(":")
        right = token.endswith(":")
        if left and right:
            alignments.append(TA_CENTER)
        elif right:
            alignments.append(TA_RIGHT)
        else:
            alignments.append(TA_LEFT)
    return alignments


def _compute_table_col_widths(rows: list[list[str]], col_count: int) -> list[float]:
    """Distribute _PRINTABLE_WIDTH across columns based on content length with safe bounds."""
    if col_count <= 0:
        return []
    if col_count == 1:
        return [_PRINTABLE_WIDTH]

    weights: list[float] = []
    for col_idx in range(col_count):
        max_len = 4
        for row_idx, row in enumerate(rows):
            cell = row[col_idx] if col_idx < len(row) else ""
            plain = re.sub(r"[*_`~|]", "", cell)
            # Give header row slightly more weight so headers don't wrap awkwardly
            eff_len = len(plain) + (3 if row_idx == 0 else 0)
            if eff_len > max_len:
                max_len = min(eff_len, 42)
        weights.append(max_len**0.65)

    total_weight = sum(weights) or 1.0
    min_col = min(18 * mm, _PRINTABLE_WIDTH / col_count)
    raw_widths = [_PRINTABLE_WIDTH * (w / total_weight) for w in weights]

    # Clamp to minimum width and re-normalize so total == _PRINTABLE_WIDTH
    clamped = [max(w, min_col) for w in raw_widths]
    scale = _PRINTABLE_WIDTH / sum(clamped)
    return [w * scale for w in clamped]


def _build_markdown_table(
    header_cells: list[str],
    sep_line: str,
    body_rows: list[list[str]],
    styles: dict[str, ParagraphStyle],
) -> Table:
    """Convert parsed Markdown table rows into a styled ReportLab Table."""
    col_count = max(
        len(header_cells),
        *(len(r) for r in body_rows),
        1,
    )
    norm_header = [header_cells[i] if i < len(header_cells) else "" for i in range(col_count)]
    norm_body = [[r[i] if i < len(r) else "" for i in range(col_count)] for r in body_rows]

    alignments = _parse_table_alignments(sep_line, col_count)
    col_widths = _compute_table_col_widths([norm_header, *norm_body], col_count)

    table_data: list[list[Paragraph]] = []
    header_row_paras: list[Paragraph] = []
    for col_idx, cell_text in enumerate(norm_header):
        cell_style = ParagraphStyle(
            f"TblHdr_{col_idx}_{alignments[col_idx]}",
            parent=styles["table_header"],
            alignment=alignments[col_idx],
        )
        header_row_paras.append(
            Paragraph(_format_inline_markdown(cell_text, base_bold=True), cell_style)
        )
    table_data.append(header_row_paras)

    for row in norm_body:
        row_paras: list[Paragraph] = []
        for col_idx, cell_text in enumerate(row):
            cell_style = ParagraphStyle(
                f"TblCell_{col_idx}_{alignments[col_idx]}",
                parent=styles["table_cell"],
                alignment=alignments[col_idx],
            )
            row_paras.append(Paragraph(_format_inline_markdown(cell_text), cell_style))
        table_data.append(row_paras)

    style_cmds: list[tuple[Any, ...]] = [
        ("BACKGROUND", (0, 0), (-1, 0), COLOR_BG_GOLD),
        ("LINEBELOW", (0, 0), (-1, 0), 1.0, COLOR_GOLD),
        ("BOX", (0, 0), (-1, -1), 0.75, COLOR_BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    for row_idx in range(1, len(table_data)):
        bg = COLOR_BG_SUBTLE if row_idx % 2 == 1 else colors.white
        style_cmds.append(("BACKGROUND", (0, row_idx), (-1, row_idx), bg))

    tbl = Table(table_data, colWidths=col_widths, repeatRows=1, splitByRow=1)
    tbl.setStyle(TableStyle(style_cmds))
    return tbl


def _make_list_paragraph(
    prefix_xml: str,
    text: str,
    level: int,
    styles: dict[str, ParagraphStyle],
    *,
    numbered: bool = False,
) -> Paragraph:
    """Create a bullet or numbered list Paragraph with proper hanging indent."""
    indent_step = 12 * level
    bullet_indent = 3 + indent_step
    left_indent = (18 if numbered else 15) + indent_step
    list_style = ParagraphStyle(
        f"ListItem_{'num' if numbered else 'bul'}_{level}",
        parent=styles["bullet"],
        bulletIndent=bullet_indent,
        leftIndent=left_indent,
        firstLineIndent=0,
    )
    return Paragraph(
        f"<bullet>{prefix_xml}</bullet>{_format_inline_markdown(text)}",
        list_style,
    )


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

    idx = 0
    n_lines = len(lines)
    while idx < n_lines:
        raw_line = lines[idx]
        line = raw_line.strip()

        if not line:
            flush_paragraph()
            idx += 1
            continue

        # Fenced code block (```)
        if line.startswith("```"):
            flush_paragraph()
            code_lines: list[str] = []
            idx += 1
            while idx < n_lines and not lines[idx].strip().startswith("```"):
                code_lines.append(lines[idx])
                idx += 1
            if idx < n_lines:
                idx += 1  # consume closing ```
            code_text = "<br/>".join(
                _wrap_unicode_chars(html.escape(cl, quote=False), mono=True) or "&nbsp;"
                for cl in code_lines
            )
            if code_text:
                code_box = Table(
                    [[Paragraph(code_text, styles["code_block"])]],
                    colWidths=[_PRINTABLE_WIDTH],
                )
                code_box.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, -1), COLOR_BG_SUBTLE),
                            ("BOX", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                            ("LEFTPADDING", (0, 0), (-1, -1), 8),
                            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                            ("TOPPADDING", (0, 0), (-1, -1), 6),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                        ]
                    )
                )
                flowables.extend([Spacer(1, 3), code_box, Spacer(1, 5)])
            continue

        # Markdown table (header row + separator row + 0+ body rows)
        if "|" in line and idx + 1 < n_lines and _TABLE_SEP_RE.match(lines[idx + 1].strip()):
            flush_paragraph()
            header_cells = _split_table_row(line)
            sep_line = lines[idx + 1].strip()
            idx += 2
            body_rows: list[list[str]] = []
            while idx < n_lines:
                row_line = lines[idx].strip()
                if not row_line or "|" not in row_line:
                    break
                if _TABLE_SEP_RE.match(row_line):
                    idx += 1
                    continue
                body_rows.append(_split_table_row(row_line))
                idx += 1
            flowables.extend(
                [
                    Spacer(1, 3),
                    _build_markdown_table(header_cells, sep_line, body_rows, styles),
                    Spacer(1, 6),
                ]
            )
            continue

        # Horizontal rule (---, ***, ___)
        if _HR_RE.match(line):
            flush_paragraph()
            flowables.append(
                HRFlowable(
                    width="100%",
                    thickness=0.6,
                    color=COLOR_BORDER,
                    spaceBefore=4,
                    spaceAfter=6,
                )
            )
            idx += 1
            continue

        # Headings (# .. ######)
        heading_match = _HEADING_RE.match(line)
        if heading_match:
            flush_paragraph()
            level = len(heading_match.group(1))
            h_style = styles["section_heading"] if level <= 2 else styles["sub_heading"]
            flowables.append(
                Paragraph(_format_inline_markdown(heading_match.group(2), base_bold=True), h_style)
            )
            idx += 1
            continue

        # Blockquote (> ...)
        quote_match = _BLOCKQUOTE_RE.match(line)
        if quote_match:
            flush_paragraph()
            quote_lines = [quote_match.group(1)]
            idx += 1
            while idx < n_lines:
                next_q = _BLOCKQUOTE_RE.match(lines[idx].strip())
                if not next_q:
                    break
                quote_lines.append(next_q.group(1))
                idx += 1
            quote_text = " ".join(part.strip() for part in quote_lines if part.strip())
            if quote_text:
                flowables.append(Paragraph(_format_inline_markdown(quote_text), styles["blockquote"]))
            continue

        # Indented / top-level bullet or numbered list
        expanded = raw_line.replace("\t", "  ")
        indent_spaces = len(expanded) - len(expanded.lstrip(" "))
        list_level = min(indent_spaces // 2, 3)

        bullet_match = _BULLET_RE.match(line)
        if bullet_match:
            flush_paragraph()
            if list_level == 0:
                bullet_char = "&bull;"
            elif list_level == 1:
                bullet_char = _wrap_unicode_chars("\u25e6")
            else:
                bullet_char = "&ndash;"
            flowables.append(
                _make_list_paragraph(
                    bullet_char,
                    bullet_match.group(1),
                    list_level,
                    styles,
                )
            )
            idx += 1
            continue

        numbered_match = _NUMBERED_RE.match(line)
        if numbered_match:
            flush_paragraph()
            num, item_text = numbered_match.groups()
            flowables.append(
                _make_list_paragraph(f"<b>{num}.</b>", item_text, list_level, styles, numbered=True)
            )
            idx += 1
            continue

        paragraph_buf.append(line)
        idx += 1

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
    square = _wrap_unicode_chars("\u25a0")
    heading = Paragraph(
        f'<font color="{accent_color.hexval()}">{square}</font>&nbsp;&nbsp;{html.escape(title)}',
        styles["sub_heading"],
    )
    if not items:
        return [KeepTogether([heading, Paragraph("None recorded.", styles["muted"])])]

    flowables: list[Any] = []
    for idx, item in enumerate(items, start=1):
        prefix = f"<b>{idx}.</b>" if numbered else "&bull;"
        flowables.append(
            _make_list_paragraph(prefix, item, 0, styles, numbered=numbered)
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
        header_name = startup_name if len(startup_name) <= 55 else f"{startup_name[:52]}..."
        header_text = f"{header_name} — Final Evaluation"
        if all(_is_winansi(ch) for ch in header_text):
            c.setFont("Helvetica", 8)
        else:
            c.setFont(_pick_unicode_font() or "Helvetica", 8)
        c.setFillColor(COLOR_MUTED)
        c.drawString(18 * mm, height - 13 * mm, header_text)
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
    story.append(
        Paragraph(
            f"{_wrap_unicode_chars(html.escape(startup_name), bold=True)} — Final Evaluation",
            styles["title"],
        )
    )
    meta_parts = [industry]
    if generated_at:
        meta_parts.append(f"Generated {generated_at}")
    meta_parts.append(f"Verdict: {readiness}")
    story.append(
        Paragraph(_wrap_unicode_chars(html.escape("  ·  ".join(meta_parts))), styles["subtitle"])
    )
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
            Paragraph(
                f"<b>{_wrap_unicode_chars(html.escape(readiness), bold=True)}</b>",
                styles["body"],
            ),
        ]
    ]
    for dim in dimensions:
        label = _wrap_unicode_chars(html.escape(_sanitize_text(str(dim.get("label", "")))))
        score = html.escape(str(dim.get("score", 0)))
        summary_rows.append(
            [
                Paragraph(label, styles["body"]),
                Paragraph(f"{score} / 100", styles["body"]),
                Paragraph("Diligence Axis", styles["muted"]),
            ]
        )

    summary_table = Table(
        summary_rows,
        colWidths=[72 * mm, 38 * mm, 64 * mm],
        repeatRows=1,
        splitByRow=1,
    )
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
            styles["cell_heading"],
        )
        header_right = Paragraph(
            f"<b>{html.escape(str(score))}</b> / 100",
            ParagraphStyle(
                f"Score_{agent_id}",
                parent=styles["cell_heading"],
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
        # Keep the agent header attached to the first paragraph if it is a Paragraph
        if isinstance(body_flowables[0], Paragraph):
            story.append(KeepTogether([agent_header, Spacer(1, 5), body_flowables[0]]))
            story.extend(body_flowables[1:])
        else:
            story.extend([agent_header, Spacer(1, 5), *body_flowables])

        if key_findings:
            kf_heading = Paragraph("<b>Key Findings</b>", styles["muted"])
            kf_items = [
                _make_list_paragraph("&bull;", str(finding), 0, styles)
                for finding in key_findings
            ]
            story.append(KeepTogether([kf_heading, kf_items[0]]))
            story.extend(kf_items[1:])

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
