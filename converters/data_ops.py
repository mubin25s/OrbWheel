"""Spreadsheet and structured data conversions (XLSX, CSV, JSON, PDF)."""

import csv
import html
import json
from pathlib import Path
from typing import Callable, Optional

import openpyxl

from .doc_ops import _html_to_pdf_via_fitz
from .utils import unique_output_path

ProgressFn = Optional[Callable[[int, str], None]]


def _emit(progress: ProgressFn, pct: int, msg: str) -> None:
    if progress:
        progress(pct, msg)


def _rows_to_pdf(rows: list[list[str]], title: str, out_path: Path) -> None:
    parts = [
        "<!DOCTYPE html><html><head><meta charset='utf-8'>",
        "<style>"
        "body { font-family: Segoe UI, Arial, sans-serif; font-size: 9pt; }"
        "h2 { font-size: 13pt; margin-bottom: 8pt; }"
        "table { border-collapse: collapse; width: 100%; }"
        "th, td { border: 1px solid #cbd5e1; padding: 4pt 6pt; text-align: left; }"
        "tr:first-child td { font-weight: bold; background: #f1f5f9; }"
        "</style></head><body>",
        f"<h2>{html.escape(title)}</h2><table>",
    ]
    for row in rows[:500]:
        parts.append("<tr>")
        for cell in row:
            parts.append(f"<td>{html.escape(str(cell))}</td>")
        parts.append("</tr>")
    parts.append("</table></body></html>")
    _html_to_pdf_via_fitz("\n".join(parts), out_path)


def xlsx_to_csv(src: Path, progress: ProgressFn = None) -> Path:
    """Convert the active sheet of an Excel (.xlsx) file to CSV."""
    _emit(progress, 35, "Reading Excel workbook...")
    wb = openpyxl.load_workbook(src, data_only=True)
    ws = wb.active
    out_path = unique_output_path(src.with_suffix(".csv"))
    with out_path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        for row in ws.iter_rows(values_only=True):
            writer.writerow(["" if v is None else v for v in row])
    wb.close()
    _emit(progress, 100, "Done")
    return out_path


def xlsx_to_json(src: Path, progress: ProgressFn = None) -> Path:
    """Convert the active sheet of an Excel (.xlsx) file to JSON."""
    _emit(progress, 35, "Reading Excel workbook...")
    wb = openpyxl.load_workbook(src, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    if not rows:
        data: list = []
    else:
        headers = [str(h) if h is not None else f"col_{i+1}" for i, h in enumerate(rows[0])]
        data = [
            {headers[i]: (row[i] if i < len(row) else None) for i in range(len(headers))}
            for row in rows[1:]
        ]
    out_path = unique_output_path(src.with_suffix(".json"))
    out_path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
    _emit(progress, 100, "Done")
    return out_path


def xlsx_to_pdf(src: Path, progress: ProgressFn = None) -> Path:
    """Render the active sheet of an Excel (.xlsx) file to PDF."""
    _emit(progress, 35, "Rendering Excel to PDF...")
    wb = openpyxl.load_workbook(src, data_only=True)
    ws = wb.active
    rows = [["" if v is None else str(v) for v in r] for r in ws.iter_rows(values_only=True)]
    wb.close()
    out_path = unique_output_path(src.with_suffix(".pdf"))
    _rows_to_pdf(rows, src.stem, out_path)
    _emit(progress, 100, "Done")
    return out_path


def csv_to_xlsx(src: Path, progress: ProgressFn = None) -> Path:
    """Convert CSV to Excel (.xlsx)."""
    _emit(progress, 35, "Converting CSV to Excel...")
    wb = openpyxl.Workbook()
    ws = wb.active
    with src.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
        for row in csv.reader(f):
            ws.append(row)
    out_path = unique_output_path(src.with_suffix(".xlsx"))
    wb.save(out_path)
    _emit(progress, 100, "Done")
    return out_path


def csv_to_json(src: Path, progress: ProgressFn = None) -> Path:
    """Convert CSV to JSON array of objects."""
    _emit(progress, 35, "Converting CSV to JSON...")
    with src.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
        rows = list(csv.DictReader(f))
    out_path = unique_output_path(src.with_suffix(".json"))
    out_path.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    _emit(progress, 100, "Done")
    return out_path


def csv_to_pdf(src: Path, progress: ProgressFn = None) -> Path:
    """Render CSV table to PDF."""
    _emit(progress, 35, "Rendering CSV to PDF...")
    with src.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
        rows = list(csv.reader(f))
    out_path = unique_output_path(src.with_suffix(".pdf"))
    _rows_to_pdf(rows, src.stem, out_path)
    _emit(progress, 100, "Done")
    return out_path


def json_to_csv(src: Path, progress: ProgressFn = None) -> Path:
    """Convert JSON (list of dicts or dict) to CSV."""
    _emit(progress, 35, "Converting JSON to CSV...")
    data = json.loads(src.read_text(encoding="utf-8", errors="replace"))
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list) or not data:
        raise ValueError("JSON must be a non-empty object or array of objects.")

    keys: list[str] = []
    seen: set[str] = set()
    for item in data:
        if isinstance(item, dict):
            for k in item.keys():
                ks = str(k)
                if ks not in seen:
                    seen.add(ks)
                    keys.append(ks)
    if not keys:
        raise ValueError("JSON array does not contain object records.")

    out_path = unique_output_path(src.with_suffix(".csv"))
    with out_path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        for item in data:
            if isinstance(item, dict):
                writer.writerow({k: item.get(k, "") for k in keys})
    _emit(progress, 100, "Done")
    return out_path


def json_to_xlsx(src: Path, progress: ProgressFn = None) -> Path:
    """Convert JSON (list of dicts or dict) to Excel (.xlsx)."""
    _emit(progress, 35, "Converting JSON to Excel...")
    data = json.loads(src.read_text(encoding="utf-8", errors="replace"))
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list) or not data:
        raise ValueError("JSON must be a non-empty object or array of objects.")

    keys: list[str] = []
    seen: set[str] = set()
    for item in data:
        if isinstance(item, dict):
            for k in item.keys():
                ks = str(k)
                if ks not in seen:
                    seen.add(ks)
                    keys.append(ks)
    if not keys:
        raise ValueError("JSON array does not contain object records.")

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(keys)
    for item in data:
        if isinstance(item, dict):
            ws.append([str(item.get(k, "")) if item.get(k) is not None else "" for k in keys])

    out_path = unique_output_path(src.with_suffix(".xlsx"))
    wb.save(out_path)
    _emit(progress, 100, "Done")
    return out_path
