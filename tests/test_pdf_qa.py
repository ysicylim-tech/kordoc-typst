"""Regression checks for build gating and the extracted PDF content."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from test_core import ROOT, k
from pdf_qa import backend, check_pdf, document_checks, table_checks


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

    def test_only_declared_merged_question_text_after_footer_is_ignored(self):
        document = k.read(ROOT / "assets/examples/charts.json")
        chart = document["sections"][0]["blocks"][0]
        question = k.read(ROOT / "assets/examples/budget.json")["sections"][0]["blocks"][1]
        document["sections"] = [{"title": "검증", "blocks": [chart, question]}]
        expected = document_checks(document, "", [])
        data = chart["rows"]
        footer = ["출처 [S1]", None, None]
        lines = [
            question["premise"] + " [S1]",
            "질문: " + question["question"],
            "후속 질문: " + question["followup"],
        ]
        merged = ["\n".join(lines), None, None]
        split = [[line, None, None] for line in lines]

        cases = [
            ("normal", [*data, footer], True),
            ("merged question", [*data, footer, merged], True),
            ("separate question lines", [*data, footer, *split], True),
            ("extra data before footer", [*data, ["5", "추가 항목", "100"], footer, merged], False),
            ("extra data after footer", [*data, footer, merged, ["5", "추가 항목", "100"]], False),
            ("unmerged row", [*data, footer, [merged[0], "", ""]], False),
            ("incomplete row shape", [*data, footer, merged[:1]], False),
            ("unexpected merged text", [*data, footer, [merged[0] + " 다른 문구", None, None]], False),
            ("wrong footer", [*data, ["출처 [S2]", None, None], merged], False),
            ("missing footer", [*data, merged], False),
        ]
        for name, extracted, passed in cases:
            with self.subTest(name=name):
                table = SimpleNamespace(bbox=(0, 0, 100, 100), extract=lambda: [chart["headers"], *extracted])
                page = SimpleNamespace(number=0, find_tables=lambda: SimpleNamespace(tables=[table]))
                findings = []
                table_checks([page], expected, findings)
                self.assertEqual(findings, [] if passed else [{
                    "code": "TABLE_CONTENT", "location": "sections[1].blocks[1]",
                    "page": 1, "verified_rows": len(data),
                }])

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

    def test_chart_followed_by_question_and_errors_in_the_rendered_table(self):
        if not k.doctor()["korean_font"]:
            self.skipTest("local Korean font unavailable")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "input.json"
            document = json.loads((ROOT / "assets/examples/charts.json").read_text(encoding="utf-8"))
            budget = k.read(ROOT / "assets/examples/budget.json")
            document["sections"][0]["blocks"].append(budget["sections"][0]["blocks"][1])
            k.dump(source, document)
            output = root / "build"
            self.assertEqual(k.build(source, output, strict_pdf=True)["pdf_quality"]["status"], "PASS")

            expected = k.read(source)
            table = expected["sections"][0]["blocks"][0]
            incorrect_value = [table["rows"][0][:-1] + ["1,250,001"], *table["rows"][1:]]
            missing_row = table["rows"][:-1]
            extra_row = [*table["rows"], ["5", "추가 항목", "100"]]
            for name, rows in (("wrong-value", incorrect_value), ("missing-row", missing_row),
                               ("extra-row", extra_row)):
                with self.subTest(name=name):
                    altered = copy.deepcopy(expected)
                    altered["sections"][0]["blocks"][0]["rows"] = rows
                    k.dump(output / "document.json", altered)
                    pdf = output / f"{name}.pdf"
                    k.run(["typst", "compile", "--root", output, output / "main.typ", pdf])
                    result = check_pdf(pdf, expected)
                    self.assertEqual(result["status"], "REVIEW")
                    self.assertTrue(any(finding["code"] == "TABLE_CONTENT"
                                        and finding["location"] == "sections[1].blocks[1]"
                                        for finding in result["findings"]), result)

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
