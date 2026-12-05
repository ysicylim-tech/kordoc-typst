import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from test_core import ROOT, k
from pdf_qa import ExpectedTable, table_checks


class ChartAndBatch(unittest.TestCase):
    def setUp(self):
        self.source = ROOT / "assets/examples/charts.json"
        self.document = json.loads(self.source.read_text(encoding='utf-8'))
        self.chart = self.document["sections"][0]["blocks"][0]

    def test_chart_uses_derived_values_and_citations(self):
        self.chart["rows"] = [["stale"]]
        self.chart["axis"] = {"upper": -100}
        normalized = k.normalize(self.document)
        chart = normalized["sections"][0]["blocks"][0]
        self.assertEqual(chart["rows"][:2],
                         [["1", "운영지원", "1,250,000"], ["2", "시설관리", "-320,000"]])
        self.assertEqual(chart["axis"]["upper"], 1250000)
        markdown = k.markdown(normalized)
        self.assertIn(r"| 2 | 시설관리 | -320,000 |", markdown)
        self.assertIn(r"\[S1\]", markdown)

    def test_signed_integer_values_and_chart_bounds(self):
        self.chart["points"] = [{"label": "하한", "value": -(10**18)}, {"label": "상한", "value": 10**18}]
        normalized = k.normalize(self.document)["sections"][0]["blocks"][0]
        self.assertEqual(normalized["axis"]["ticks"], [
            [10**18, "1,000,000,000,000,000,000"],
            [-(10**18), "-1,000,000,000,000,000,000"],
            [0, "0"],
        ])
        self.chart["points"] = [{"label": "영", "value": 0}]
        axis = k.normalize(self.document)["sections"][0]["blocks"][0]["axis"]
        self.assertEqual((axis["lower"], axis["upper"]), (0, 1))

    def test_invalid_chart_inputs(self):
        for key, value in (
            ("points", [{"label": "a", "value": True}]),
            ("points", [{"label": "a", "value": 1.5}]),
            ("points", [{"label": "a", "value": 10**18 + 1}]),
            ("points", [{"label": "a", "value": 1}, {"label": " a ", "value": 2}]),
            ("points", []),
            ("points", [{"label": str(i), "value": i} for i in range(11)]),
            ("title", "두 줄\n제목"),
            ("chart_type", "pie"),
            ("source_ids", []),
        ):
            with self.subTest(key=key, value=value), patch.dict(self.chart, {key: value}):
                with self.assertRaises(k.Invalid):
                    k.normalize(self.document)
        self.chart["chart_type"] = "line"
        self.chart["points"] = [{"label": "한 점", "value": 1}]
        with self.assertRaises(k.Invalid):
            k.normalize(self.document)

    def test_pdf_tables_follow_visual_order(self):
        def table(y, heading, value):
            return SimpleNamespace(bbox=(0, y, 100, y + 20), extract=lambda: [[heading], [value]])

        tables = [table(40, "B", "둘"), table(10, "A", "하나")]
        page = SimpleNamespace(number=0, find_tables=lambda: SimpleNamespace(tables=tables))
        expected = [ExpectedTable("A", ("A",), [("하나",)], "출처[S1]"),
                    ExpectedTable("B", ("B",), [("둘",)], "출처[S2]")]
        findings = []
        table_checks([page], expected, findings)
        self.assertEqual(findings, [])

    def test_batch_continues_and_keeps_same_named_inputs_separate(self):
        with tempfile.TemporaryDirectory() as temp:
            parent = Path(temp)
            inputs = [parent / side / "same.json" for side in ("1", "2", "3")]
            for item in inputs:
                item.parent.mkdir()
            inputs[0].write_bytes(self.source.read_bytes())
            inputs[1].write_text("{broken")
            inputs[2].write_bytes((ROOT / "assets/examples/budget.json").read_bytes())
            output = parent / "batch"
            result = k.batch(inputs, output, prepare=True)
            self.assertEqual(result["status"], "FAILED")
            self.assertEqual([entry["status"] for entry in result["documents"]], ["BUILT", "FAILED", "BUILT"])
            self.assertEqual([entry["directory"] for entry in result["documents"]], ["001", "002", "003"])
            self.assertFalse((output / "002").exists())
            self.assertEqual(json.loads((output / "batch.json").read_text(encoding='utf-8')), result)
            self.assertRaises(FileExistsError, k.batch, inputs, output, True)

    def test_batch_interruption_leaves_committed_progress(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "batch"
            with patch.object(k, "build", side_effect=[{}, KeyboardInterrupt]):
                with self.assertRaises(KeyboardInterrupt):
                    k.batch([self.source, self.source], output)
            result = json.loads((output / "batch.json").read_text(encoding='utf-8'))
            self.assertEqual(result["status"], "INCOMPLETE")
            self.assertEqual([entry["status"] for entry in result["documents"]], ["BUILT", "PENDING"])

    @unittest.skipUnless(k.shutil.which("kordoc"), "local KORDOC CLI unavailable")
    def test_chart_title_survives_scoped_question_roundtrip(self):
        budget = k.read(ROOT / "assets/examples/budget.json")
        self.document["sections"][0]["blocks"].append(budget["sections"][0]["blocks"][1])
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            source = directory / "chart-questions.json"
            k.dump(source, self.document)
            qa = k.build(source, directory / "output", prepare=True, hwpx=True)
            self.assertEqual(qa["hwpx"], "LINT_PASSED_WITH_QUESTION_EXCEPTIONS")
            self.assertEqual([item["field"] for item in qa["hwpx_question_exceptions"]],
                             ["question", "followup"])
