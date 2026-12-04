"""Action registry mapping file extensions to radial menu conversion actions."""

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from . import data_ops, doc_ops, image_ops, pdf_ops

ProgressFn = Optional[Callable[[int, str], None]]
HandlerFn = Callable[[Path, list[Path], ProgressFn], Path]


@dataclass(frozen=True)
class ActionItem:
    """Single option displayed on the radial floating wheel."""

    id: str
    label: str
    badge: str
    color: str
    handler: HandlerFn
    needs_extra_files: bool = False
    extra_title: str = "Select additional files"
    extra_filter: str = "All Files (*.*)"


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".gif", ".ico"}


def _wrap_simple(fn: Callable[[Path, ProgressFn], Path]) -> HandlerFn:
    def _runner(src: Path, _extra: list[Path], progress: ProgressFn) -> Path:
        return fn(src, progress=progress)

    return _runner


def _wrap_arg(fn: Callable[..., Path], *args) -> HandlerFn:
    def _runner(src: Path, _extra: list[Path], progress: ProgressFn) -> Path:
        return fn(src, *args, progress=progress)

    return _runner


def _wrap_multi(fn: Callable[[Path, list[Path], ProgressFn], Path]) -> HandlerFn:
    def _runner(src: Path, extra: list[Path], progress: ProgressFn) -> Path:
        return fn(src, extra, progress=progress)

    return _runner


def get_file_category(src: Path) -> str:
    """Return a short human-readable badge for the source file type."""
    ext = src.suffix.lower()
    if ext == ".pdf":
        return "PDF"
    if ext in IMAGE_EXTS:
        return ext.lstrip(".").upper()
    if ext in (".docx", ".doc"):
        return "WORD"
    if ext == ".xlsx":
        return "EXCEL"
    if ext in (".md", ".markdown"):
        return "MD"
    if ext in (".html", ".htm"):
        return "HTML"
    if ext in (".csv", ".json", ".txt"):
        return ext.lstrip(".").upper()
    return ext.lstrip(".").upper() or "FILE"


def get_actions_for_file(src: Path) -> list[ActionItem]:
    """Return all supported radial menu actions for the given file."""
    ext = src.suffix.lower()

    if ext == ".pdf":
        return [
            ActionItem("pdf_jpg", "To JPG", "JPG", "#F59E0B", _wrap_arg(pdf_ops.pdf_to_images, "jpg")),
            ActionItem("pdf_png", "To PNG", "PNG", "#10B981", _wrap_arg(pdf_ops.pdf_to_images, "png")),
            ActionItem("pdf_docx", "To Word", "DOC", "#3B82F6", _wrap_simple(pdf_ops.pdf_to_word)),
            ActionItem(
                "pdf_merge",
                "Merge PDF",
                "+PDF",
                "#8B5CF6",
                _wrap_multi(pdf_ops.merge_pdfs),
                needs_extra_files=True,
                extra_title="Select PDFs to merge with this file",
                extra_filter="PDF Files (*.pdf)",
            ),
            ActionItem("pdf_split", "Split Pages", "CUT", "#EC4899", _wrap_simple(pdf_ops.split_pdf)),
            ActionItem("pdf_compress", "Compress", "ZIP", "#06B6D4", _wrap_simple(pdf_ops.compress_pdf)),
            ActionItem("pdf_txt", "To Text", "TXT", "#64748B", _wrap_simple(pdf_ops.pdf_to_text)),
        ]

    if ext in IMAGE_EXTS:
        actions: list[ActionItem] = [
            ActionItem("img_pdf", "To PDF", "PDF", "#EF4444", _wrap_simple(image_ops.image_to_pdf)),
            ActionItem(
                "img_merge_pdf",
                "Merge PDF",
                "+PDF",
                "#8B5CF6",
                _wrap_multi(image_ops.merge_images_to_pdf),
                needs_extra_files=True,
                extra_title="Select additional images to combine into PDF",
                extra_filter="Images (*.jpg *.jpeg *.png *.webp *.bmp *.tif *.tiff)",
            ),
        ]
        if ext not in (".jpg", ".jpeg"):
            actions.append(
                ActionItem("img_jpg", "To JPG", "JPG", "#F59E0B", _wrap_arg(image_ops.convert_image, "jpg"))
            )
        if ext != ".png":
            actions.append(
                ActionItem("img_png", "To PNG", "PNG", "#10B981", _wrap_arg(image_ops.convert_image, "png"))
            )
        if ext != ".webp":
            actions.append(
                ActionItem("img_webp", "To WEBP", "WBP", "#06B6D4", _wrap_arg(image_ops.convert_image, "webp"))
            )
        if ext != ".ico":
            actions.append(
                ActionItem("img_ico", "To ICO", "ICO", "#EC4899", _wrap_arg(image_ops.convert_image, "ico"))
            )
        actions.append(
            ActionItem("img_compress", "Compress", "OPT", "#3B82F6", _wrap_simple(image_ops.compress_image))
        )
        return actions

    if ext in (".docx", ".doc"):
        actions = [
            ActionItem("doc_pdf", "To PDF", "PDF", "#EF4444", _wrap_simple(doc_ops.docx_to_pdf)),
        ]
        if ext == ".docx":
            actions.extend([
                ActionItem("doc_txt", "To Text", "TXT", "#64748B", _wrap_simple(doc_ops.docx_to_text)),
                ActionItem("doc_html", "To HTML", "HTM", "#F59E0B", _wrap_simple(doc_ops.docx_to_html)),
                ActionItem("doc_md", "To MD", "MD", "#8B5CF6", _wrap_simple(doc_ops.docx_to_markdown)),
            ])
        return actions

    if ext in (".md", ".markdown"):
        return [
            ActionItem("md_pdf", "To PDF", "PDF", "#EF4444", _wrap_simple(doc_ops.markdown_to_pdf)),
            ActionItem("md_docx", "To Word", "DOC", "#3B82F6", _wrap_simple(doc_ops.markdown_to_docx)),
            ActionItem("md_html", "To HTML", "HTM", "#F59E0B", _wrap_simple(doc_ops.markdown_to_html)),
        ]

    if ext in (".html", ".htm"):
        return [
            ActionItem("html_pdf", "To PDF", "PDF", "#EF4444", _wrap_simple(doc_ops.html_to_pdf)),
        ]

    if ext == ".txt":
        return [
            ActionItem("txt_pdf", "To PDF", "PDF", "#EF4444", _wrap_simple(doc_ops.text_to_pdf)),
            ActionItem("txt_docx", "To Word", "DOC", "#3B82F6", _wrap_simple(doc_ops.text_to_docx)),
        ]

    if ext == ".xlsx":
        return [
            ActionItem("xlsx_csv", "To CSV", "CSV", "#10B981", _wrap_simple(data_ops.xlsx_to_csv)),
            ActionItem("xlsx_json", "To JSON", "JSN", "#F59E0B", _wrap_simple(data_ops.xlsx_to_json)),
            ActionItem("xlsx_pdf", "To PDF", "PDF", "#EF4444", _wrap_simple(data_ops.xlsx_to_pdf)),
        ]

    if ext == ".csv":
        return [
            ActionItem("csv_xlsx", "To Excel", "XLS", "#10B981", _wrap_simple(data_ops.csv_to_xlsx)),
            ActionItem("csv_json", "To JSON", "JSN", "#F59E0B", _wrap_simple(data_ops.csv_to_json)),
            ActionItem("csv_pdf", "To PDF", "PDF", "#EF4444", _wrap_simple(data_ops.csv_to_pdf)),
        ]

    if ext == ".json":
        return [
            ActionItem("json_csv", "To CSV", "CSV", "#10B981", _wrap_simple(data_ops.json_to_csv)),
            ActionItem("json_xlsx", "To Excel", "XLS", "#3B82F6", _wrap_simple(data_ops.json_to_xlsx)),
        ]

    return []
