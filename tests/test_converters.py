"""End-to-end tests for OrbConvert conversion operations and radial UI."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from PySide6.QtWidgets import QApplication

from converters import get_actions_for_file
from converters import data_ops, doc_ops, image_ops, pdf_ops
from ui import RadialMenuWindow


class TestConverters(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _make_sample_image(self, name: str = "sample.png", color=(52, 152, 219)) -> Path:
        p = self.tmp_dir / name
        Image.new("RGB", (200, 150), color=color).save(p)
        return p

    def test_image_conversions_and_pdf(self) -> None:
        png = self._make_sample_image("photo.png")
        jpg = image_ops.convert_image(png, "jpg")
        self.assertTrue(jpg.exists() and jpg.suffix == ".jpg")

        webp = image_ops.convert_image(jpg, "webp")
        self.assertTrue(webp.exists() and webp.suffix == ".webp")

        ico = image_ops.convert_image(png, "ico")
        self.assertTrue(ico.exists() and ico.suffix == ".ico")

        pdf = image_ops.image_to_pdf(jpg)
        self.assertTrue(pdf.exists() and pdf.suffix == ".pdf")

        png2 = self._make_sample_image("photo2.png", color=(231, 76, 60))
        merged_pdf = image_ops.merge_images_to_pdf(png, [png2])
        self.assertTrue(merged_pdf.exists() and merged_pdf.suffix == ".pdf")

    def test_pdf_operations(self) -> None:
        img1 = self._make_sample_image("p1.png", (20, 120, 220))
        img2 = self._make_sample_image("p2.png", (220, 120, 20))
        pdf1 = image_ops.image_to_pdf(img1)
        pdf2 = image_ops.image_to_pdf(img2)

        merged = pdf_ops.merge_pdfs(pdf1, [pdf2])
        self.assertTrue(merged.exists())

        split_dir = pdf_ops.split_pdf(merged)
        self.assertTrue(split_dir.is_dir())
        self.assertEqual(len(list(split_dir.glob("*.pdf"))), 2)

        jpg_out = pdf_ops.pdf_to_images(pdf1, fmt="jpg")
        self.assertTrue(jpg_out.exists() and jpg_out.suffix == ".jpg")

        compressed = pdf_ops.compress_pdf(merged)
        self.assertTrue(compressed.exists())

    def test_word_and_markdown_roundtrip(self) -> None:
        md = self.tmp_dir / "notes.md"
        md.write_text("# Hello OrbConvert\n\nThis is a **test** document.\n", encoding="utf-8")

        docx_path = doc_ops.markdown_to_docx(md)
        self.assertTrue(docx_path.exists() and docx_path.suffix == ".docx")

        pdf_from_md = doc_ops.markdown_to_pdf(md)
        self.assertTrue(pdf_from_md.exists() and pdf_from_md.suffix == ".pdf")

        pdf_from_docx = doc_ops.docx_to_pdf(docx_path)
        self.assertTrue(pdf_from_docx.exists() and pdf_from_docx.suffix == ".pdf")

        docx_from_pdf = pdf_ops.pdf_to_word(pdf_from_docx)
        self.assertTrue(docx_from_pdf.exists() and docx_from_pdf.suffix == ".docx")

        txt_from_docx = doc_ops.docx_to_text(docx_path)
        self.assertIn("Hello OrbConvert", txt_from_docx.read_text(encoding="utf-8"))

    def test_data_conversions(self) -> None:
        csv_file = self.tmp_dir / "data.csv"
        csv_file.write_text("name,score\nAlice,95\nBob,88\n", encoding="utf-8")

        xlsx_file = data_ops.csv_to_xlsx(csv_file)
        self.assertTrue(xlsx_file.exists() and xlsx_file.suffix == ".xlsx")

        json_file = data_ops.xlsx_to_json(xlsx_file)
        parsed = json.loads(json_file.read_text(encoding="utf-8"))
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0]["name"], "Alice")

        csv_back = data_ops.json_to_csv(json_file)
        self.assertTrue(csv_back.exists())

        pdf_out = data_ops.csv_to_pdf(csv_file)
        self.assertTrue(pdf_out.exists() and pdf_out.suffix == ".pdf")

    def test_radial_ui_instantiation(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        app = QApplication.instance() or QApplication([])
        sample = self._make_sample_image("ui_test.jpg")
        actions = get_actions_for_file(sample)
        self.assertGreaterEqual(len(actions), 4)
        win = RadialMenuWindow(sample)
        win.show()
        win.repaint()
        win.close()
        app.processEvents()


if __name__ == "__main__":
    unittest.main()
