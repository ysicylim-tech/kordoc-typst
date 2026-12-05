# KORDOC-Typst v1.0
Independent Codex skill integrating the documented KORDOC CLI with an independent JSON-to-Typst renderer. Not affiliated with upstream KORDOC. See references/integration.md for upstream links.

## Setup

Use Python 3.10 or later, Typst and Noto Sans CJK KR for PDF output. Strict PDF checks require PyMuPDF in the Python environment used to run the CLI. Preview uses Poppler or PyMuPDF. HWPX export and extraction require a separately installed KORDOC CLI and its compatible Node.js runtime. Dependencies and fonts are installed separately.

Verify the SHA-256 digest against the release checksum before unzipping `kordoc-typst-v1.0.zip` into a temporary directory. Run the checks below against that extracted copy. After review, place the `kordoc-typst` directory under `.agents/skills/` in one project or under `~/.agents/skills/` for user-wide discovery. Back up any previous copy outside Codex's skill search paths before replacing it. Invoke `$kordoc-typst` from the intended workspace. [Codex skill discovery](https://learn.chatgpt.com/docs/build-skills)

```sh
S="./kordoc-typst"
python3 "$S/scripts/kordoc.py" --version
python3 "$S/scripts/kordoc.py" doctor
python3 "$S/scripts/kordoc.py" validate "$S/assets/examples/budget.json"
python3 "$S/scripts/kordoc.py" build "$S/assets/examples/budget.json" --out ./kordoc-test
python3 "$S/scripts/kordoc.py" preview ./kordoc-test/report.pdf --out ./kordoc-test/preview
```

On Windows PowerShell, use `py -3` or `python` instead of `python3`. Place `typst.exe`, Node.js, and the npm-installed KORDOC command on `PATH`. If the font is not installed system-wide, point `TYPST_FONT_PATHS` at the directory containing the Korean font files.

```powershell
$env:TYPST_FONT_PATHS = 'C:\fonts\noto-cjk-kr'
py -3 -m pip install PyMuPDF
npm.cmd install --global kordoc@4.25.37
py -3 .\kordoc-typst\scripts\kordoc.py doctor
py -3 .\kordoc-typst\scripts\kordoc.py build .\kordoc-typst\assets\examples\budget.json --out .\kordoc-test --hwpx --strict-pdf
```

Use `--hwpx` on build to additionally request KORDOC output and lint. Check `hwpx_upstream_gate` in `qa.json` for the raw exit code and `hwpx_question_exceptions` for any verified exceptions. Use `--prepare-only` to generate the source bundle without compiling a PDF. Use a new output directory. Inspect all pages and reconcile sources manually. `extract input.hwpx --out output.md` uses the installed upstream CLI.

For automated PDF checks, run the script with a Python environment that has PyMuPDF and verify `pdf_quality: true` in `doctor`. Read [PDF quality checks](references/pdf-quality.md) for strict builds, standalone checks, findings and preview requirements.

[Charts and batch builds](references/charts-and-batch.md) describes the sourced bar and line graphs in `assets/examples/charts.json` and running `batch` with multiple JSON paths.

## Document layouts

`document_type` selects the layout and `theme` selects the palette. Start with the corresponding file in `assets/examples/`.

| Type | PDF layout |
| --- | --- |
| `report` | General report with numbered sections |
| `budget` | Metadata strip and highlighted budget change columns |
| `audit` | Highlighted analysis and separate question blocks |
| `hearing` | Larger type and prominent primary questions for spoken delivery |
| `policy` | Policy memo with highlighted proposals |
| `briefing` | Compact layout with a solid heading panel |
| `ebook` | Centered title and page numbers, with new pages for subsequent chapters |

All layouts use the same Korean wrapping, table continuation and citation rules. Budget figures use right-aligned tabular digits and break at a thousands separator when needed. JSON fields and HWPX export rules follow the existing schema and report gate.

The v1.0 macOS release check used Python 3.11, Typst 0.14.2, Noto Sans CJK KR and KORDOC 4.25.37. The budget, audit, hearing and stress fixtures use question exceptions under the scoped policy in `references/integration.md` and return exit 1 from the raw report gate. Check `qa.json` for the result on your machine.

Run `python3 -m unittest discover -s tests -v` in the skill directory. The report-gate integration tests run when `kordoc` is on `PATH`. Verify content and layout in the recipient’s viewer before delivery.

The [compatibility workflow](https://github.com/ysicylim-tech/kordoc-typst/actions/workflows/compatibility.yml) tests the release ZIP on Windows Server 2025 and Ubuntu 24.04, generates PDF and HWPX, and uploads verification artifacts.

## License

KORDOC-Typst is available under the [MIT License](LICENSE).
