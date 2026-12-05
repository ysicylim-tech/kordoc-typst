"""Regression checks for build gating and the extracted PDF content."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_core import ROOT, k
from pdf_qa import backend, check_pdf


class PdfGate(unittest.TestCase):
    def test_missing_engine_is_explicit(self):
        with patch("pdf_qa.backend", return_value=None):
            self.assertEqual(check_pdf(Path("unused.pdf"), {})["status"], "SKIPPED")

    def test_strict_build_persists_findings_and_artifact(self):
        source = ROOT / "assets/examples/budget.json"
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "build"

            def compile_pdf(args):
                Path(args[-1]).write_bytes(b"mock PDF")
                return type("Result", (), {"stderr": ""})()

            with patch.object(k, "doctor", return_value={"korean_font": True}), \
                    patch.object(k, "run", side_effect=compile_pdf), \
                    patch.object(k.shutil, "which", return_value=None), \
                    patch.object(k, "check_pdf", return_value={"status": "REVIEW",
                                                               "findings": [{"code": "TABLE_CONTENT"}]}):
                with self.assertRaisesRegex(k.Invalid, "PDF quality gate did not pass"):
                    k.build(source, out, strict_pdf=True)

            self.assertTrue((out / "report.pdf").exists())
            qa = k.json.loads((out / "qa.json").read_text(encoding='utf-8'))
            self.assertEqual(qa["pdf"], "COMPILED")
            self.assertEqual(qa["pdf_quality"]["findings"], [{"code": "TABLE_CONTENT"}])

    def test_prepare_only_and_strict_are_incompatible(self):
        with self.assertRaisesRegex(k.Invalid, "requires a compiled PDF"):
            k.build(Path("unused.json"), Path("unused"), prepare=True, strict_pdf=True)


@unittest.skipUnless(backend() and k.shutil.which("typst"), "local PDF toolchain unavailable")
class PdfIntegration(unittest.TestCase):
    def test_real_budget_detects_numeric_and_source_changes(self):
        if not k.doctor()["korean_font"]:
            self.skipTest("local Korean font unavailable")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = ROOT / "assets/examples/budget.json"
            out = root / "build"
            self.assertEqual(k.build(source, out, strict_pdf=True)["pdf_quality"]["status"], "PASS")

            expected = k.read(source)
            expected["sections"][0]["blocks"][0]["rows"][0][1] = "1,000,001"
            expected["sources"][0]["locator"] = "표 9"
            findings = check_pdf(out / "report.pdf", expected)["findings"]
            self.assertIn("TABLE_CONTENT", {finding["code"] for finding in findings})
            self.assertIn({"code": "MISSING_TEXT", "location": "sources[1]"}, findings)

    def test_unreadable_pdf_and_footer_only_page(self):
        engine = backend()
        expected = k.read(ROOT / "assets/examples/report.json")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "report.pdf"
            path.write_bytes(b"not a PDF")
            self.assertEqual(check_pdf(path, expected)["status"], "ERROR")
            with engine.open() as pdf:
                page = pdf.new_page()
                page.insert_text((500, 820), "1")
                pdf.save(path)
            findings = check_pdf(path, expected)["findings"]
            self.assertIn({"code": "EMPTY_PAGE", "page": 1}, findings)
