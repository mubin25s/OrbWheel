"""PDF conversion and manipulation operations."""

from pathlib import Path
from typing import Callable, Optional
import fitz  # PyMuPDF
from pypdf import PdfReader, PdfWriter
from pdf2docx import Converter as Pdf2DocxConverter

from .utils import unique_dir_path, unique_output_path


ProgressFn = Optional[Callable[[int, str], None]]


def _emit(progress: ProgressFn, pct: int, msg: str) -> None:
    if progress:
        progress(pct, msg)


def pdf_to_images(
    src: Path,
    fmt: str = "jpg",
    dpi: int = 200,
    progress: ProgressFn = None,
) -> Path:
    """Render PDF pages to JPG or PNG. Returns output file (1 page) or folder (multi-page)."""
    doc = fitz.open(src)
    total = len(doc)
    if total == 0:
        doc.close()
        raise ValueError("PDF has no pages.")

    zoom = dpi / 72.0
    matrix = fitz.Matrix(zoom, zoom)
    ext = fmt.lower().lstrip(".")

    if total == 1:
        _emit(progress, 30, "Rendering page 1/1...")
        pix = doc[0].get_pixmap(matrix=matrix, alpha=(ext == "png"))
        out_path = unique_output_path(src.with_suffix(f".{ext}"))
        pix.save(str(out_path))
        doc.close()
        _emit(progress, 100, "Done")
        return out_path

    out_dir = unique_dir_path(src.parent / f"{src.stem}_{ext}_pages")
    out_dir.mkdir(parents=True, exist_ok=True)
    for idx, page in enumerate(doc):
        pct = int(((idx + 1) / total) * 90)
        _emit(progress, pct, f"Rendering page {idx + 1}/{total}...")
        pix = page.get_pixmap(matrix=matrix, alpha=(ext == "png"))
        page_file = out_dir / f"{src.stem}_page_{idx + 1}.{ext}"
        pix.save(str(page_file))
    doc.close()
    _emit(progress, 100, "Done")
    return out_dir


def pdf_to_word(src: Path, progress: ProgressFn = None) -> Path:
    """Convert PDF to Word (.docx) using pdf2docx."""
    out_path = unique_output_path(src.with_suffix(".docx"))
    _emit(progress, 15, "Analyzing PDF layout...")
    cv = Pdf2DocxConverter(str(src))
    try:
        cv.convert(str(out_path))
    finally:
        cv.close()
    _emit(progress, 100, "Done")
    return out_path


def pdf_to_text(src: Path, progress: ProgressFn = None) -> Path:
    """Extract all text from a PDF into a .txt file."""
    doc = fitz.open(src)
    total = len(doc)
    chunks: list[str] = []
    for idx, page in enumerate(doc):
        pct = int(((idx + 1) / max(total, 1)) * 90)
        _emit(progress, pct, f"Extracting page {idx + 1}/{total}...")
        chunks.append(page.get_text("text"))
    doc.close()

    out_path = unique_output_path(src.with_suffix(".txt"))
    out_path.write_text("\n\n".join(chunks), encoding="utf-8")
    _emit(progress, 100, "Done")
    return out_path


def merge_pdfs(
    src: Path,
    extra_files: list[Path],
    progress: ProgressFn = None,
) -> Path:
    """Merge the source PDF with one or more selected PDFs."""
    if not extra_files:
        raise ValueError("No additional PDF files selected.")

    all_files = [src, *extra_files]
    writer = PdfWriter()
    total = len(all_files)
    for idx, pdf_path in enumerate(all_files):
        _emit(progress, int(((idx + 1) / total) * 85), f"Adding {pdf_path.name}...")
        writer.append(str(pdf_path))

    out_path = unique_output_path(src.parent / f"{src.stem}_merged.pdf")
    _emit(progress, 92, "Writing merged PDF...")
    with out_path.open("wb") as f:
        writer.write(f)
    writer.close()
    _emit(progress, 100, "Done")
    return out_path


def split_pdf(src: Path, progress: ProgressFn = None) -> Path:
    """Split a PDF into individual single-page PDFs inside a new folder."""
    reader = PdfReader(str(src))
    total = len(reader.pages)
    if total == 0:
        raise ValueError("PDF has no pages.")

    out_dir = unique_dir_path(src.parent / f"{src.stem}_split")
    out_dir.mkdir(parents=True, exist_ok=True)
    for idx, page in enumerate(reader.pages):
        _emit(progress, int(((idx + 1) / total) * 95), f"Splitting page {idx + 1}/{total}...")
        writer = PdfWriter()
        writer.add_page(page)
        page_path = out_dir / f"{src.stem}_page_{idx + 1}.pdf"
        with page_path.open("wb") as f:
            writer.write(f)
        writer.close()

    _emit(progress, 100, "Done")
    return out_dir


def compress_pdf(src: Path, progress: ProgressFn = None) -> Path:
    """Compress PDF streams and remove unused objects."""
    _emit(progress, 25, "Optimizing PDF...")
    doc = fitz.open(src)
    out_path = unique_output_path(src.parent / f"{src.stem}_compressed.pdf")
    doc.save(str(out_path), garbage=4, deflate=True, clean=True)
    doc.close()
    _emit(progress, 100, "Done")
    return out_path
