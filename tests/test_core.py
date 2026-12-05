import json, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import kordoc as k
class Core(unittest.TestCase):
    def setUp(self): self.d=json.loads((ROOT/'assets/examples/budget.json').read_text(encoding='utf-8'))
    def test_budget(self):
        rows=k.normalize(self.d)['sections'][0]['blocks'][0]['rows']; self.assertEqual(rows[0][3:],['250,000','+25.0%']); self.assertEqual(rows[1][-1],'신규'); self.assertEqual(rows[2][2:],['미확인','미확인','미확인']); self.assertEqual(rows[3][-1],'-100.0%')
    def test_optional_budget_label_header(self):
        block = self.d['sections'][0]['blocks'][0]
        self.assertEqual(k.normalize(self.d)['sections'][0]['blocks'][0]['headers'][0], '사업명')
        block['label_header'] = ' 비교 항목 '
        normalized = k.normalize(self.d)
        self.assertEqual(normalized['sections'][0]['blocks'][0]['headers'][0], '비교 항목')
        self.assertIn('| 비교 항목 |', k.markdown(normalized))
        for value in ('', '여러\n줄', '길' * 21, 1, None):
            with self.subTest(value=value):
                block['label_header'] = value
                with self.assertRaises(k.Invalid):
                    k.normalize(self.d)
    def test_both_zero(self): self.assertEqual(k.budget_row({'name':'x','previous':0,'current':0})[-1],'산정 불가')
    def test_rounding(self): self.assertEqual(k.budget_row({'name':'x','previous':2000,'current':2001})[-1],'+0.1%')
    def test_missing(self):
        del self.d['sections'][0]['blocks'][0]['items'][0]['current']; self.assertRaises(k.Invalid,k.normalize,self.d)
    def test_bad_numeric(self):
        for v in [True,-1,1.2,'100']:
            self.d['sections'][0]['blocks'][0]['items'][0]['current']=v; self.assertRaises(k.Invalid,k.normalize,self.d)
    def test_source(self):
        self.d['sections'][0]['blocks'][0]['source_ids']=['unknown']; self.assertRaises(k.Invalid,k.normalize,self.d)
    def test_duplicate_source(self):
        self.d['sources']*=2; self.assertRaises(k.Invalid,k.normalize,self.d)
    def test_duplicate_item(self):
        self.d['sections'][0]['blocks'][0]['items']*=2; self.assertRaises(k.Invalid,k.normalize,self.d)
    def test_table(self):
        d=json.loads((ROOT/'assets/examples/report.json').read_text(encoding='utf-8')); d['sections'][0]['blocks'][1]['rows'][0].append('x'); self.assertRaises(k.Invalid,k.normalize,d)
    def test_literal(self): self.assertEqual(k.mdtext('#x | <x>'),'\\#x \\| \\<x\\>')
    def test_build_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/'build'; src=ROOT/'assets/examples/budget.json'; old=k.sha(src); qa=k.build(src,out,True); self.assertEqual(qa['pdf'],'NOT_RUN'); self.assertTrue((out/'main.typ').exists()); self.assertIn('250,000',(out/'report.md').read_text(encoding='utf-8')); self.assertEqual(old,k.sha(src)); self.assertRaises(FileExistsError,k.build,src,out,True)
    def test_missing_compiler(self):
        with tempfile.TemporaryDirectory() as t, patch.object(k,'doctor',return_value={'korean_font':False}):
            out=Path(t)/'build'; self.assertRaises(k.Invalid,k.build,ROOT/'assets/examples/budget.json',out); self.assertIn('error',json.loads((out/'qa.json').read_text(encoding='utf-8'))); self.assertFalse((out/'report.pdf').exists())
    def test_cli_bridge(self):
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/'build'; calls=[]
            def fake(args, **kwargs):
                calls.append(args)
                if args[1]=='generate': Path(args[-1]).write_bytes(b'mock')
                else:
                    report = {'findings': [], 'slop': [], 'logic': [],
                              'summary': {'total': 0, 'errors': 0, 'ok': True, 'gate': True}}
                    return subprocess.CompletedProcess(args, 0, json.dumps(report), '')
            with patch.object(k,'run',side_effect=fake): qa=k.build(ROOT/'assets/examples/report.json',out,True,True)
            self.assertEqual(qa['hwpx'],'LINT_PASSED'); self.assertEqual(calls[0][0:2],['kordoc','generate']); self.assertEqual(calls[1][0:2],['kordoc','lint'])
    def test_date_format_keeps_metadata(self):
        normalized = k.normalize(self.d)
        self.assertEqual(normalized['metadata']['date'], '2026-12-01')
        self.assertEqual(normalized['display_date'], '2026. 12. 1.')
        self.d['metadata']['date'] = '발행일 미정'
        self.assertEqual(k.normalize(self.d)['display_date'], '발행일 미정')

    def test_roundtrip_change_blocks_exception(self):
        lines = {}
        source = k.markdown(k.normalize(self.d), lines)
        line = next(iter(lines))
        finding = {'line': line, 'kind': 'para', 'rule': 'QUESTION_EXCLAIM', 'severity': 'error'}
        report = {'findings': [], 'slop': [], 'logic': [], 'munche': [finding],
                  'summary': {'total': 1, 'errors': 1, 'ok': False, 'gate': False}}
        changed = {'success': True, 'fileType': 'hwpx', 'markdown': source.replace('1,250,000', '1,250,001')}
        results = [subprocess.CompletedProcess([], code, json.dumps(data), '')
                   for code, data in [(1, report), (0, changed)]]
        with patch.object(k, 'run', side_effect=results):
            with self.assertRaisesRegex(k.Invalid, 'round trip differs'):
                k.lint_hwpx(Path('sample.hwpx'), source, lines, {})

    def test_invalid_upstream_response_fails_closed(self):
        result = subprocess.CompletedProcess([], 1, '{"summary": {"ok": false}}', '')
        qa = {}
        with patch.object(k, 'run', return_value=result):
            with self.assertRaisesRegex(k.Invalid, 'unexpected KORDOC report gate checks'):
                k.lint_hwpx(Path('sample.hwpx'), '', {1: 'question'}, qa)
        self.assertEqual(qa['hwpx_upstream_gate'], {'status': 'ERROR', 'exit_code': 1})


@unittest.skipUnless(shutil.which('kordoc'), 'local KORDOC CLI unavailable')
class ReportGateIntegration(unittest.TestCase):
    def setUp(self):
        self.d = k.read(ROOT/'assets/examples/budget.json')
        self.blocks = self.d['sections'][0]['blocks']

    def build(self, should_pass):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)/'input.json'
            output = Path(tmp)/'build'
            k.dump(source, self.d)
            if should_pass:
                return k.build(source, output, prepare=True, hwpx=True)
            with self.assertRaises(k.Invalid):
                k.build(source, output, prepare=True, hwpx=True)
            qa = json.loads((output/'qa.json').read_text(encoding='utf-8'))
            self.assertEqual(qa['hwpx_upstream_gate']['exit_code'], 1)
            self.assertEqual(qa['hwpx'], 'GENERATED')
            self.assertNotIn('hwpx_question_exceptions', qa)
            return qa

    def test_structured_questions_have_two_scoped_exceptions(self):
        qa = self.build(should_pass=True)
        self.assertEqual(qa['hwpx'], 'LINT_PASSED_WITH_QUESTION_EXCEPTIONS')
        self.assertEqual(qa['hwpx_upstream_gate'], {'status': 'FAILED', 'exit_code': 1, 'errors': 2, 'warnings': 0})
        self.assertEqual([item['field'] for item in qa['hwpx_question_exceptions']], ['question', 'followup'])

    def test_optional_followup_omitted(self):
        self.blocks[1]['premise'] = ''
        self.blocks[1]['followup'] = '  '
        self.assertNotIn('후속 질문', k.markdown(self.d))
        qa = self.build(should_pass=True)
        self.assertEqual([item['field'] for item in qa['hwpx_question_exceptions']], ['question'])

    def test_body_question_and_exclamation_still_fail(self):
        for text in ['현황 확인?', '현황 확인!', '질문: ' + self.blocks[1]['question']]:
            with self.subTest(text=text):
                self.blocks[:] = self.blocks[:2] + [{'type': 'paragraph', 'kind': 'note', 'text': text, 'source_ids': []}]
                self.assertIn('outside verified question lines', self.build(should_pass=False)['error'])

    def test_premise_and_unrelated_style_errors_still_fail(self):
        for text in ['예산 비교 결과?', '지난해보다 예산이 증가했습니다.']:
            with self.subTest(text=text):
                self.blocks[1]['premise'] = text
                self.build(should_pass=False)

    def test_nonterminal_question_and_exclamation_are_not_exempt(self):
        for text in ['증액? 가상 검토', '예산이 증가했습니까?!', '예산이 증가했습니까!']:
            with self.subTest(text=text):
                self.blocks[1]['question'] = text
                self.build(should_pass=False)

if __name__=='__main__': unittest.main()
