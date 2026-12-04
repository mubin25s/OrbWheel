"""Document conversion operations (Word, Markdown, HTML, TXT, PDF)."""

import html
import subprocess
from pathlib import Path
from typing import Callable, Optional

import docx
import fitz  # PyMuPDF
import markdown as md_lib

from .utils import unique_output_path

ProgressFn = Optional[Callable[[int, str], None]]


def _emit(progress: ProgressFn, pct: int, msg: str) -> None:
    if progress:
        progress(pct, msg)


def _html_to_pdf_via_fitz(html_content: str, out_path: Path) -> None:
    """Render HTML string to a multi-page A4 PDF using PyMuPDF Story."""
    mediabox = fitz.paper_rect("a4")
    where = mediabox + (36, 36, -36, -36)  # 0.5-inch margins
    story = fitz.Story(html=html_content)
    writer = fitz.DocumentWriter(str(out_path))
    more = True
    while more:
        dev = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(dev, None)
        writer.end_page()
    writer.close()


def _try_word_com_to_pdf(src: Path, out_path: Path) -> bool:
    """Try converting DOCX/DOC to PDF via Microsoft Word COM if installed."""
    src_str = str(src.resolve()).replace("'", "''")
    out_str = str(out_path.resolve()).replace("'", "''")
    ps_script = (
        "$ErrorActionPreference='Stop';"
        "$word = New-Object -ComObject Word.Application;"
        "$word.Visible = $false;"
        "try {"
        f"  $doc = $word.Documents.Open('{src_str}', $false, $true);"
        f"  $doc.SaveAs([ref]'{out_str}', [ref]17);"
        "  $doc.Close($false);"
        "} finally { $word.Quit(); }"
    )
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=60,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return res.returncode == 0 and out_path.exists()
    except Exception:
        return False


def _docx_to_html_string(src: Path) -> str:
    """Convert a .docx file to styled HTML."""
    document = docx.Document(str(src))
    parts = [
        "<!DOCTYPE html><html><head><meta charset='utf-8'>",
        "<style>"
        "body { font-family: Calibri, Arial, sans-serif; font-size: 11pt; line-height: 1.45; color: #1f2937; }"
        "h1 { font-size: 18pt; margin: 14pt 0 6pt; color: #111827; }"
        "h2 { font-size: 14pt; margin: 12pt 0 5pt; color: #111827; }"
        "h3 { font-size: 12pt; margin: 10pt 0 4pt; color: #1f2937; }"
        "p { margin: 0 0 8pt; }"
        "table { border-collapse: collapse; width: 100%; margin: 10pt 0; }"
        "td, th { border: 1px solid #cbd5e1; padding: 5pt 8pt; text-align: left; }"
        "</style></head><body>",
    ]

    for para in document.paragraphs:
        text = html.escape(para.text)
        if not text.strip():
            continue
        style_name = (para.style.name or "").lower()
        if "heading 1" in style_name or style_name == "title":
            parts.append(f"<h1>{text}</h1>")
        elif "heading 2" in style_name:
            parts.append(f"<h2>{text}</h2>")
        elif "heading 3" in style_name:
            parts.append(f"<h3>{text}</h3>")
        else:
            parts.append(f"<p>{text}</p>")

    for table in document.tables:
        parts.append("<table>")
        for row in table.rows:
            parts.append("<tr>")
            for cell in row.cells:
                parts.append(f"<td>{html.escape(cell.text)}</td>")
            parts.append("</tr>")
        parts.append("</table>")

    parts.append("</body></html>")
    return "\n".join(parts)


def docx_to_pdf(src: Path, progress: ProgressFn = None) -> Path:
    """Convert Word (.docx/.doc) to PDF using MS Word if available, else PyMuPDF."""
    out_path = unique_output_path(src.with_suffix(".pdf"))
    _emit(progress, 25, "Converting Word to PDF...")
    if _try_word_com_to_pdf(src, out_path):
        _emit(progress, 100, "Done")
        return out_path

    if src.suffix.lower() == ".doc":
        raise RuntimeError(
            "Legacy .doc files require Microsoft Word installed. "
            "Please save as .docx first."
        )

    _emit(progress, 55, "Rendering document to PDF...")
    html_str = _docx_to_html_string(src)
    _html_to_pdf_via_fitz(html_str, out_path)
    _emit(progress, 100, "Done")
    return out_path


def docx_to_text(src: Path, progress: ProgressFn = None) -> Path:
    """Extract text from a .docx file."""
    _emit(progress, 35, "Extracting text...")
    document = docx.Document(str(src))
    lines = [p.text for p in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            lines.append("\t".join(c.text.strip() for c in row.cells))
    out_path = unique_output_path(src.with_suffix(".txt"))
    out_path.write_text("\n".join(lines), encoding="utf-8")
    _emit(progress, 100, "Done")
    return out_path


def docx_to_html(src: Path, progress: ProgressFn = None) -> Path:
    """Convert a .docx file to .html."""
    _emit(progress, 40, "Converting to HTML...")
    out_path = unique_output_path(src.with_suffix(".html"))
    out_path.write_text(_docx_to_html_string(src), encoding="utf-8")
    _emit(progress, 100, "Done")
    return out_path


def docx_to_markdown(src: Path, progress: ProgressFn = None) -> Path:
    """Convert a .docx file to Markdown (.md)."""
    _emit(progress, 40, "Converting to Markdown...")
    document = docx.Document(str(src))
    lines: list[str] = []
    for para in document.paragraphs:
        text = para.text.strip()
        if not text:
            lines.append("")
            continue
        style = (para.style.name or "").lower()
        if "heading 1" in style or style == "title":
            lines.append(f"# {text}")
        elif "heading 2" in style:
            lines.append(f"## {text}")
        elif "heading 3" in style:
            lines.append(f"### {text}")
        else:
            lines.append(text)
    out_path = unique_output_path(src.with_suffix(".md"))
    out_path.write_text("\n\n".join(lines), encoding="utf-8")
    _emit(progress, 100, "Done")
    return out_path


def markdown_to_html(src: Path, progress: ProgressFn = None) -> Path:
    """Convert Markdown (.md) to styled HTML."""
    _emit(progress, 40, "Rendering Markdown...")
    raw = src.read_text(encoding="utf-8", errors="replace")
    body = md_lib.markdown(raw, extensions=["tables", "fenced_code"])
    full_html = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        "<style>"
        "body { font-family: -apple-system, Segoe UI, Arial, sans-serif; "
        "font-size: 11pt; line-height: 1.5; color: #1f2937; max-width: 820px; margin: 24px auto; }"
        "pre, code { background: #f1f5f9; padding: 2px 5px; border-radius: 4px; font-family: Consolas, monospace; }"
        "pre { padding: 10px; overflow-x: auto; }"
        "table { border-collapse: collapse; width: 100%; margin: 12px 0; }"
        "th, td { border: 1px solid #cbd5e1; padding: 6px 10px; }"
        "</style></head><body>"
        f"{body}</body></html>"
    )
    out_path = unique_output_path(src.with_suffix(".html"))
    out_path.write_text(full_html, encoding="utf-8")
    _emit(progress, 100, "Done")
    return out_path


def markdown_to_pdf(src: Path, progress: ProgressFn = None) -> Path:
    """Convert Markdown (.md) to PDF."""
    _emit(progress, 35, "Converting Markdown to PDF...")
    raw = src.read_text(encoding="utf-8", errors="replace")
    body = md_lib.markdown(raw, extensions=["tables", "fenced_code"])
    full_html = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        "<style>"
        "body { font-family: Segoe UI, Arial, sans-serif; font-size: 10.5pt; line-height: 1.45; color: #1f2937; }"
        "pre, code { background: #f1f5f9; font-family: Consolas, monospace; font-size: 9.5pt; }"
        "table { border-collapse: collapse; width: 100%; margin: 8pt 0; }"
        "th, td { border: 1px solid #cbd5e1; padding: 5pt 8pt; }"
        "</style></head><body>"
        f"{body}</body></html>"
    )
    out_path = unique_output_path(src.with_suffix(".pdf"))
    _html_to_pdf_via_fitz(full_html, out_path)
    _emit(progress, 100, "Done")
    return out_path


def markdown_to_docx(src: Path, progress: ProgressFn = None) -> Path:
    """Convert Markdown (.md) to Word (.docx)."""
    _emit(progress, 40, "Converting Markdown to Word...")
    raw = src.read_text(encoding="utf-8", errors="replace")
    document = docx.Document()
    for line in raw.splitlines():
        stripped = line.strip()
        if stripped.startswith("### "):
            document.add_heading(stripped[4:], level=3)
        elif stripped.startswith("## "):
            document.add_heading(stripped[3:], level=2)
        elif stripped.startswith("# "):
            document.add_heading(stripped[2:], level=1)
        elif stripped:
            document.add_paragraph(line)
    out_path = unique_output_path(src.with_suffix(".docx"))
    document.save(str(out_path))
    _emit(progress, 100, "Done")
    return out_path


def html_to_pdf(src: Path, progress: ProgressFn = None) -> Path:
    """Convert HTML file to PDF."""
    _emit(progress, 40, "Rendering HTML to PDF...")
    raw = src.read_text(encoding="utf-8", errors="replace")
    out_path = unique_output_path(src.with_suffix(".pdf"))
    _html_to_pdf_via_fitz(raw, out_path)
    _emit(progress, 100, "Done")
    return out_path


def text_to_pdf(src: Path, progress: ProgressFn = None) -> Path:
    """Convert plain text (.txt) to PDF."""
    _emit(progress, 40, "Converting text to PDF...")
    raw = src.read_text(encoding="utf-8", errors="replace")
    escaped = html.escape(raw)
    html_str = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        "<style>body { font-family: Consolas, monospace; font-size: 10pt; white-space: pre-wrap; }</style>"
        f"</head><body><pre>{escaped}</pre></body></html>"
    )
    out_path = unique_output_path(src.with_suffix(".pdf"))
    _html_to_pdf_via_fitz(html_str, out_path)
    _emit(progress, 100, "Done")
    return out_path


def text_to_docx(src: Path, progress: ProgressFn = None) -> Path:
    """Convert plain text (.txt) to Word (.docx)."""
    _emit(progress, 40, "Converting text to Word...")
    raw = src.read_text(encoding="utf-8", errors="replace")
    document = docx.Document()
    for line in raw.splitlines():
        document.add_paragraph(line)
    out_path = unique_output_path(src.with_suffix(".docx"))
    document.save(str(out_path))
    _emit(progress, 100, "Done")
    return out_path
