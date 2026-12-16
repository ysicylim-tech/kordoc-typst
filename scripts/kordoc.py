#!/usr/bin/env python3
"""Independent local document pipeline; no implicit installs or network calls."""
import argparse, copy, hashlib, json, re, shutil, subprocess, sys
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from pdf_qa import backend as pdf_backend, check_pdf
ROOT = Path(__file__).resolve().parents[1]
VERSION = '1.0.3'
TYPES = {'report','budget','audit','hearing','policy','briefing','ebook'}
THEMES = {'government','professional','academic','editorial'}
FONT = 'Noto Sans CJK KR'
class Invalid(ValueError): pass
BUILD_ERRORS = (ValueError, TypeError, OSError, RuntimeError, subprocess.TimeoutExpired)

def require(ok, msg):
    if not ok: raise Invalid(msg)
def string(x, label, empty=False):
    require(isinstance(x,str) and (empty or bool(x.strip())) and '\x00' not in x, f'{label}: invalid text')
def arr(x, label):
    require(isinstance(x,list), f'{label}: expected array'); return x
def obj(x, label):
    require(isinstance(x,dict), f'{label}: expected object'); return x
def money(n): return '미확인' if n is None else f'{n:,}'
def budget_row(i):
    p,c=i['previous'],i['current']
    delta=None if p is None or c is None else c-p
    rate='미확인' if delta is None else '산정 불가'
    if delta is not None and p:
        rate=f'{(Decimal(delta)*100/Decimal(p)).quantize(Decimal("0.1"),rounding=ROUND_HALF_UP):+,.1f}%'
    elif delta is not None and c>0: rate='신규'
    return [i['name'],money(p),money(c),money(delta),rate]

def normalize_chart(block):
    chart_type = block.get('chart_type')
    require(chart_type in ('bar', 'line'), 'chart_type must be bar or line')
    for key, limit in (('title', 100), ('unit', 16)):
        value = block.get(key)
        string(value, 'chart ' + key)
        require(len(value) <= limit and value.splitlines() == [value],
                f'chart {key}: use one line of at most {limit} characters')
    points = arr(block.get('points'), 'chart points')
    minimum = 2 if chart_type == 'line' else 1
    require(minimum <= len(points) <= 10, f'{chart_type} chart requires {minimum} to 10 points')
    rows = []
    labels = set()
    for index, point in enumerate(points, 1):
        obj(point, 'chart point')
        label = point.get('label')
        string(label, 'chart point label')
        label = label.strip()
        require(len(label) <= 24 and len(label.splitlines()) == 1 and label not in labels,
                'chart point labels must be unique and fit on one line of at most 24 characters')
        labels.add(label)
        value = point.get('value')
        require(type(value) is int and abs(value) <= 10**18,
                'chart point value must be an integer between -10^18 and 10^18')
        rows.append([str(index), label, f'{value:,}'])
    block['headers'] = ['번호', '항목', f"값 ({block['unit'].strip()})"]
    block['rows'] = rows
    lower = min(0, *(point['value'] for point in points))
    upper = max(0, *(point['value'] for point in points))
    if lower == upper:
        upper = 1
    ticks = [upper, lower]
    if lower < 0 < upper and min(upper, -lower) * 6 >= upper - lower:
        ticks.append(0)
    block['axis'] = {'lower': lower, 'upper': upper,
                     'ticks': [[tick, f'{tick:,}'] for tick in ticks]}
def normalize(data):
    d=copy.deepcopy(obj(data,'document'))
    require(d.get('schema_version')=='1.0','schema_version must be 1.0')
    require(d.get('document_type') in TYPES,'unknown document_type')
    require(d.get('theme') in THEMES,'unknown theme')
    m=obj(d.get('metadata'),'metadata')
    for k in ['title','subtitle','author','date','classification']: string(m.get(k),k,empty=k in {'subtitle','author'})
    d['display_date'] = m['date']
    if re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', m['date']):
        try:
            day = date.fromisoformat(m['date'])
        except ValueError:
            pass
        else:
            d['display_date'] = f'{day.year}. {day.month}. {day.day}.'
    ids=set()
    for s in arr(d.get('sources'),'sources'):
        obj(s,'source')
        for k in ['id','title','locator']: string(s.get(k),k)
        require(bool(re.fullmatch(r'[A-Za-z0-9_-]{1,40}',s['id'])),'invalid source id')
        require(s['id'] not in ids,'duplicate source id'); ids.add(s['id'])
    sections=arr(d.get('sections'),'sections'); require(bool(sections),'no sections')
    for s in sections:
        obj(s,'section'); string(s.get('title'),'section title')
        blocks=arr(s.get('blocks'),'blocks'); require(bool(blocks),'empty section')
        for b in blocks:
            obj(b,'block'); t=b.get('type'); refs=arr(b.get('source_ids'),'source_ids')
            require(all(isinstance(r,str) and r in ids for r in refs),'unknown source id')
            if t=='paragraph':
                string(b.get('text'),'paragraph text'); require(b.get('kind') in {'fact','inference','proposal','note'},'unknown paragraph kind')
                if b['kind'] in {'fact','inference'}: require(bool(refs),'fact/inference requires a source')
            elif t=='table':
                h=arr(b.get('headers'),'headers'); require(1<=len(h)<=8,'table requires 1–8 columns')
                for x in h: string(x,'header')
                for row in arr(b.get('rows'),'rows'):
                    require(len(arr(row,'row'))==len(h),'table row width mismatch')
                    for x in row: string(x,'cell',True)
                require(bool(refs),'table requires a source')
            elif t=='budget':
                require(bool(refs),'budget requires a source'); names=set(); items=arr(b.get('items'),'items'); require(bool(items),'empty budget')
                label_header = b.get('label_header', '사업명')
                string(label_header, 'budget label_header')
                require(label_header.splitlines() == [label_header] and len(label_header.strip()) <= 20,
                        'budget label_header must fit on one line of at most 20 characters')
                for i in items:
                    obj(i,'budget item'); string(i.get('name'),'budget name'); require(i['name'] not in names,'duplicate budget name'); names.add(i['name'])
                    for k in ['previous','current']:
                        require(k in i and (i[k] is None or type(i[k]) is int and 0<=i[k]<=10**18),'amount must be nonnegative integer won or null')
                b['headers']=[label_header.strip(),'전년도(원)','당해년도(원)','증감(원)','증감률']; b['rows']=[budget_row(i) for i in items]
            elif t=='chart':
                require(bool(refs),'chart requires a source')
                normalize_chart(b)
            elif t=='question':
                for k in ['premise','question','followup']: string(b.get(k),k,k!='question')
                if b['premise']: require(bool(refs),'question premise requires a source')
            else: raise Invalid('unsupported block type')
    d['font']=FONT
    return d

def read(p): return normalize(json.loads(Path(p).read_text(encoding='utf-8')))
def dump(p,x): Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
MD_ESCAPE = re.compile(r'([\\`*_{}\[\]()#+.!|<>])')
QUESTION_LABELS = {'question': '질문', 'followup': '후속 질문'}

def mdtext(s):
    # Preserve text without allowing Markdown HTML, links or headings from inputs.
    return MD_ESCAPE.sub(r'\\\1',s).replace('\r\n',' ').replace('\r',' ').replace('\n',' ')

def markdown(d, question_lines=None):
    m=d['metadata']; lines=['# '+mdtext(m['title']), '',mdtext(m['subtitle']),'',mdtext(' | '.join((m['author'], d['display_date'], m['classification']))), '']
    for s in d['sections']:
        lines += ['## '+mdtext(s['title']),'']
        for b in s['blocks']:
            if b['type']=='paragraph': lines += [({'inference':'[분석] ','proposal':'[제안] '}.get(b['kind'],''))+mdtext(b['text'])]
            elif b['type'] in {'table','budget','chart'}:
                if b['type'] == 'chart':
                    lines += [mdtext(b['title']), '']
                lines += ['| '+' | '.join(map(mdtext,b['headers']))+' |','| '+' | '.join(['---']*len(b['headers']))+' |']
                lines += ['| '+' | '.join(map(mdtext,row))+' |' for row in b['rows']]
            else:
                if b['premise'].strip():
                    lines += [mdtext(b['premise']), '']
                for field, label in QUESTION_LABELS.items():
                    value = b[field].strip()
                    if not value:
                        continue
                    lines += [f'**{label}:** {mdtext(value)}', '']
                    if question_lines is not None and re.fullmatch(r'[^?!？！\r\n]+[?？]', value):
                        question_lines[len(lines) - 1] = field
            if b['source_ids']: lines += ['',mdtext('['+', '.join(b['source_ids'])+']')]
            lines += ['']
    if d['sources']:
        lines += ['## 근거 자료','']+[mdtext(f"[{s['id']}] {s['title']}, {s['locator']}") for s in d['sources']]
    return '\n'.join(lines)+'\n'
def run(args, timeout=180, check=True):
    exe = shutil.which('kordoc.cmd') if sys.platform == 'win32' and args[0] == 'kordoc' else None
    exe = exe or shutil.which(args[0])
    require(exe is not None, f'missing executable: {args[0]}')
    command = [exe]
    if sys.platform == 'win32' and args[0] == 'kordoc' and Path(exe).suffix.lower() in {'.cmd', '.bat'}:
        # npm places the global shim next to node_modules and the local shim in node_modules/.bin.
        shim_dir = Path(exe).parent
        modules = shim_dir.parent if shim_dir.name == '.bin' else shim_dir / 'node_modules'
        package = modules / 'kordoc'
        manifest = package / 'package.json'
        require(manifest.is_file(), 'install KORDOC with npm so its Windows entry point is available')
        entry = json.loads(manifest.read_text(encoding='utf-8'))['bin']['kordoc']
        node = shutil.which('node')
        require(node is not None and (package / entry).is_file(), 'Node.js or KORDOC entry point unavailable')
        # Launch Node directly so Windows does not interpret file paths as batch commands.
        command = [node, str(package / entry)]
    result = subprocess.run([*command, *map(str, args[1:])], capture_output=True, encoding='utf-8', timeout=timeout)
    if check:
        require(result.returncode == 0, f'{args[0]} exited {result.returncode}; inspect local command (diagnostics may contain sensitive data)')
    return result

def lint_hwpx(path, source, question_lines, qa):
    result = run(['kordoc', 'lint', path, '--gate', '--preset', 'report', '--json'], check=False)
    qa['hwpx_upstream_gate'] = raw = {'status': 'ERROR', 'exit_code': result.returncode}
    require(result.returncode in (0, 1) and not result.stderr.strip(), 'KORDOC report gate execution failed')
    report = obj(json.loads(result.stdout), 'KORDOC report gate result')
    allowed = {'findings', 'munche', 'slop', 'logic', 'summary'}
    require(allowed - {'munche'} <= report.keys() <= allowed, 'unexpected KORDOC report gate checks')
    findings = {key: arr(report.get(key, []), key) for key in ('findings', 'munche', 'slop', 'logic')}
    all_findings = [f for group in findings.values() for f in group]
    require(all(isinstance(f, dict) and f.get('severity') in ('error', 'warning') for f in all_findings),
            'unexpected KORDOC report gate finding')
    errors = sum(f['severity'] == 'error' for f in all_findings)
    passed = not (errors or findings['slop'] or findings['logic'])
    summary = {'total': len(all_findings), 'errors': errors, 'ok': passed, 'gate': passed}
    require(report['summary'] == summary and result.returncode == int(not passed), 'inconsistent KORDOC report gate result')
    raw.update(status='PASSED' if passed else 'FAILED', errors=errors, warnings=len(all_findings) - errors)
    if passed:
        qa['hwpx'] = 'LINT_PASSED'
        return

    question_errors = [f for f in findings['munche'] if f['severity'] == 'error']
    require(question_lines and question_errors and len(question_errors) == errors
            and not findings['slop'] and not findings['logic']
            and all(f.get('rule') == 'QUESTION_EXCLAIM' and f.get('kind') == 'para'
                    and type(f.get('line')) is int for f in question_errors),
            'KORDOC report gate failed outside structured questions')

    extracted = obj(json.loads(run(['kordoc', path, '--format', 'json']).stdout), 'HWPX extraction')
    require(extracted.get('success') is True and extracted.get('fileType') == 'hwpx', 'HWPX extraction failed')
    string(extracted.get('markdown'), 'HWPX extracted Markdown')
    escaped = re.compile(r'\\' + MD_ESCAPE.pattern)

    def substantive_lines(markdown_text):
        return [(number, escaped.sub(r'\1', line)) for number, line in enumerate(markdown_text.split('\n'), 1)
                if line.strip()]

    original = substantive_lines(source)
    roundtrip = substantive_lines(extracted['markdown'])
    # Match all content in order so a prose line cannot borrow a question's exception.
    require([line for _, line in original] == [line for _, line in roundtrip],
            'HWPX round trip differs from generated Markdown')
    structured = {converted: question_lines[generated]
                  for (generated, _), (converted, _) in zip(original, roundtrip) if generated in question_lines}
    extracted_lines = extracted['markdown'].split('\n')
    lines = [f['line'] for f in question_errors]
    require(len(lines) == len(set(lines)) and set(lines) <= structured.keys()
            and all(extracted_lines[line - 1].startswith(f'**{QUESTION_LABELS[structured[line]]}:** ') for line in lines),
            'KORDOC report gate found punctuation outside verified question lines')
    qa['hwpx_question_exceptions'] = [{'line': line, 'field': structured[line]} for line in lines]
    qa['hwpx'] = 'LINT_PASSED_WITH_QUESTION_EXCEPTIONS'

def doctor():
    result={k: bool(shutil.which(k)) for k in ['typst','kordoc','node','pdftoppm','pdftotext','pdfinfo','pdffonts']}
    result['pdf_quality'] = pdf_backend() is not None
    if result['typst']:
        try: result['korean_font']=FONT in run(['typst','fonts']).stdout
        except Invalid: result['korean_font']=False
    else: result['korean_font']=False
    return result

def build(src,out,prepare=False,hwpx=False,strict_pdf=False):
    require(not (prepare and strict_pdf), '--strict-pdf requires a compiled PDF')
    d=read(src); out=Path(out).resolve(); out.mkdir(mode=0o700,parents=True,exist_ok=False)
    question_lines = {}
    source = markdown(d, question_lines)
    dump(out/'document.json',d); shutil.copyfile(ROOT/'assets/templates/main.typ',out/'main.typ'); (out/'report.md').write_text(source,encoding='utf-8')
    qa={'input_sha256':sha(src),'template_sha256':sha(out/'main.typ'),'data_validation':'PASS','pdf':'NOT_RUN','pdf_quality':{'status':'NOT_RUN'},'hwpx':'NOT_REQUESTED','visual_review':'REQUIRED','source_accuracy':'MANUAL_REVIEW','warnings':[]}
    try:
        if not prepare:
            require(doctor()['korean_font'],'Typst or required Korean font unavailable')
            r=run(['typst','compile','--root',out,out/'main.typ',out/'report.pdf'])
            require((out/'report.pdf').is_file() and (out/'report.pdf').stat().st_size>0,'PDF missing')
            qa['pdf']='COMPILED'; qa['pdf_sha256']=sha(out/'report.pdf')
            if r.stderr.strip(): qa['warnings'].append('Typst emitted diagnostics; inspect locally before approval')
            qa['pdf_quality'] = check_pdf(out/'report.pdf', d)
            if r.stderr.strip() and qa['pdf_quality']['status'] in {'PASS', 'REVIEW'}:
                qa['pdf_quality']['status'] = 'REVIEW'
                qa['pdf_quality']['findings'].append({'code': 'TYPST_DIAGNOSTICS'})
            if shutil.which('pdftotext'):
                text=run(['pdftotext','-enc','UTF-8',out/'report.pdf','-']).stdout
                qa['pdf_text_check']='PASS' if re.sub(r'\s+','',d['metadata']['title']) in re.sub(r'\s+','',text) and '\ufffd' not in text else 'REVIEW'
            else: qa['pdf_text_check']='SKIPPED'
        if hwpx:
            run(['kordoc','generate',out/'report.md','--preset','report','-o',out/'report.hwpx'])
            require((out/'report.hwpx').is_file() and (out/'report.hwpx').stat().st_size>0,'HWPX missing'); qa['hwpx']='GENERATED'
            lint_hwpx(out/'report.hwpx', source, question_lines, qa)
        if strict_pdf:
            require(qa['pdf_quality']['status'] == 'PASS', 'PDF quality gate did not pass; inspect qa.json')
    except Exception as e:
        qa['error']=str(e); raise
    finally: dump(out/'qa.json',qa)
    return qa

def batch(sources, out, prepare=False, hwpx=False, strict_pdf=False):
    require(not (prepare and strict_pdf), '--strict-pdf requires a compiled PDF')
    sources = tuple(sources)
    require(bool(sources), 'batch requires at least one input')
    out = Path(out).resolve()
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    documents = [
        {'input': Path(source).name, 'directory': f'{index:03d}', 'status': 'PENDING'}
        for index, source in enumerate(sources, 1)
    ]
    manifest = {'status': 'INCOMPLETE', 'documents': documents}
    pending = out / '.batch.json'
    destination = out / 'batch.json'

    def save_manifest():
        dump(pending, manifest)
        pending.replace(destination)

    save_manifest()
    for source, entry in zip(sources, documents):
        target = out / entry['directory']
        try:
            build(source, target, prepare=prepare, hwpx=hwpx, strict_pdf=strict_pdf)
        except BUILD_ERRORS as exc:
            entry.update(status='FAILED', error=str(exc))
        else:
            entry['status'] = 'BUILT'
        if (target / 'qa.json').is_file():
            entry['qa'] = f"{entry['directory']}/qa.json"
        save_manifest()

    manifest['status'] = 'FAILED' if any(entry['status'] == 'FAILED' for entry in documents) else 'COMPLETE'
    save_manifest()
    return manifest

def build_options(parser):
    parser.add_argument('--out', required=True)
    parser.add_argument('--prepare-only', action='store_true')
    parser.add_argument('--hwpx', action='store_true')
    parser.add_argument('--strict-pdf', action='store_true')

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--version', action='version', version=f'KORDOC-Typst {VERSION}')
    sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('doctor'); q=sub.add_parser('validate'); q.add_argument('input')
    q=sub.add_parser('build'); q.add_argument('input'); build_options(q)
    q=sub.add_parser('batch'); q.add_argument('inputs', nargs='+'); build_options(q)
    q=sub.add_parser('check-pdf'); q.add_argument('input'); q.add_argument('--document',required=True)
    q=sub.add_parser('extract'); q.add_argument('input'); q.add_argument('--out',required=True)
    q=sub.add_parser('preview'); q.add_argument('input'); q.add_argument('--out',required=True)
    try:
        a=p.parse_args()
        if a.cmd=='doctor': result=doctor()
        elif a.cmd=='validate': read(a.input); result={'data_validation':'PASS','source_accuracy':'MANUAL_REVIEW'}
        elif a.cmd=='build': result=build(a.input,a.out,a.prepare_only,a.hwpx,a.strict_pdf)
        elif a.cmd=='batch':
            result=batch(a.inputs,a.out,a.prepare_only,a.hwpx,a.strict_pdf)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result['status'] == 'COMPLETE' else 1
        elif a.cmd=='check-pdf':
            src=Path(a.input).resolve()
            require(src.is_file(),'PDF missing')
            result=check_pdf(src, read(a.document))
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result['status'] == 'PASS' else 1
        elif a.cmd=='extract':
            src=Path(a.input).resolve(); dest=Path(a.out).resolve(); require(src.is_file() and src!=dest and not dest.exists(),'invalid input or output exists'); require(dest.parent.is_dir(),'output parent missing'); run(['kordoc',src,'-o',dest]); require(dest.is_file(),'extraction output missing'); result={'output':str(dest),'source_sha256':sha(src)}
        else:
            src=Path(a.input).resolve(); require(src.is_file(),'PDF missing')
            out=Path(a.out).resolve(); out.mkdir(mode=0o700,parents=True,exist_ok=False)
            if shutil.which('pdftoppm'):
                run(['pdftoppm','-r','140','-png',src,out/'page'])
            else:
                engine = pdf_backend()
                require(engine is not None, 'preview requires Poppler or PyMuPDF')
                with engine.open(src, filetype='pdf') as pdf:
                    for index, page in enumerate(pdf, 1):
                        page.get_pixmap(dpi=140, alpha=False).save(out/f'page-{index}.png')
            pages = len(list(out.glob('page-*.png')))
            require(pages > 0, 'no page images')
            result={'pages':pages,'visual_review':'REQUIRED'}
        print(json.dumps(result,ensure_ascii=False,indent=2)); return 0
    except BUILD_ERRORS as e:
        print(f'ERROR: {e}',file=sys.stderr); return 1
if __name__ == '__main__':
    if sys.platform == 'win32':
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    sys.exit(main())
