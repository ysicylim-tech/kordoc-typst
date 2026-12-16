# KORDOC-Typst v1.0.3
Independent Codex skill integrating the documented KORDOC CLI with an independent JSON-to-Typst renderer. Not affiliated with upstream KORDOC. See references/integration.md for upstream links.

## Setup

### macOS

Install [Homebrew](https://brew.sh/) on Apple Silicon or Intel. Download the ZIP and `SHA256SUMS.txt` from the [latest release](https://github.com/ysicylim-tech/kordoc-typst/releases/latest) into the same directory, then run:

```sh
shasum -a 256 -c SHA256SUMS.txt
unzip kordoc-typst-v1.0.3.zip
./kordoc-typst/scripts/install-macos.sh
```

The installer puts the skill in `~/.agents/skills/` and prepares a per-user runtime with Typst, Noto Sans CJK KR, KORDOC, and PyMuPDF. It uses Homebrew for missing Python or Node.js. It reuses Homebrew Poppler when present. Otherwise it downloads the official Xpdf `pdftotext` for the text check and uses PyMuPDF for previews. Homebrew can also install or update their dependencies. Setup needs network access. Once setup finishes, invoke `$kordoc-typst` from any Codex project and ask for PDF and HWPX. The skill launcher connects the tools and fonts automatically.

For an update, run the installer from the newly extracted ZIP with `--replace`. It backs up the previous skill outside the discovery paths before replacement.

### Windows x64

Extract the release ZIP. In PowerShell, from the directory containing the extracted `kordoc-typst` folder, run:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\kordoc-typst\scripts\install-windows.ps1
```

The installer places the skill in the user's `.agents\skills` and configures a private Python, Typst, Korean fonts, Node.js, KORDOC, PyMuPDF and Poppler runtime. It requires internet access during setup. Reopen Codex, then invoke `$kordoc-typst` from any project. To update an existing Windows installation, add `-Replace` to retain a backup.

For a terminal check from a separate project, use:

```powershell
$launcher = Join-Path $env:USERPROFILE '.agents\skills\kordoc-typst\scripts\run-local.ps1'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $launcher doctor
```

### Manual setup on Linux or Windows

Install Python 3.10 or later, Typst and Noto Sans CJK KR. For HWPX, install Node.js and KORDOC. For strict PDF validation, install PyMuPDF. Install Poppler for `pdftotext` title validation and page previews. Verify the ZIP with the release checksum and extract `kordoc-typst` into a project's `.agents/skills/` or into `~/.agents/skills/` for user-wide discovery. [Codex skill discovery](https://learn.chatgpt.com/docs/build-skills)

```sh
S="./kordoc-typst"
"$S/scripts/run-local" doctor
"$S/scripts/run-local" build "$S/assets/examples/report.json" --out ./kordoc-test --hwpx --strict-pdf
```

In Windows PowerShell, use `py -3` or `python` to invoke the Python CLI. Place `typst.exe`, Node.js, and the npm-installed KORDOC command on `PATH`. If the font is not installed system-wide, point `TYPST_FONT_PATHS` at the directory containing the Korean font files.

```powershell
$env:TYPST_FONT_PATHS = 'C:\fonts\noto-cjk-kr'
py -3 -m pip install PyMuPDF
npm.cmd install --global kordoc@4.25.37
py -3 .\kordoc-typst\scripts\kordoc.py doctor
py -3 .\kordoc-typst\scripts\kordoc.py build .\kordoc-typst\assets\examples\budget.json --out .\kordoc-test --hwpx --strict-pdf
```

Use `--hwpx` on build to additionally request KORDOC output and lint. Check `hwpx_upstream_gate` in `qa.json` for the raw exit code and `hwpx_question_exceptions` for any verified exceptions. Use `--prepare-only` to generate the source bundle without compiling a PDF. Use a new output directory. Inspect all pages and reconcile sources manually. `extract input.hwpx --out output.md` uses the installed upstream CLI.

For automated PDF checks, verify `pdf_quality: true` and `pdftotext: true` in `doctor`. With `pdftotext` available, the build records UTF-8 title extraction as `pdf_text_check` in `qa.json`, alongside the strict PDF result. Read [PDF quality checks](references/pdf-quality.md) for strict builds, standalone checks, findings and preview requirements.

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

The [compatibility workflow](https://github.com/ysicylim-tech/kordoc-typst/actions/workflows/compatibility.yml) tests release ZIPs on macOS (Apple Silicon and Intel), Windows Server 2025, and Ubuntu 24.04, generates PDF and HWPX, and uploads verification artifacts.

## License

KORDOC-Typst is available under the [MIT License](LICENSE).
