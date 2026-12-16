# v1.0.3

- Added a Windows x64 installer and user-scoped Codex launcher with private Python, Typst, Korean fonts, Node.js, KORDOC, PyMuPDF and Poppler.
- Added Windows tests from an installed ZIP with a clean PATH, including PDF and HWPX generation and the pdftotext check.
- Unified the release ZIP across the platform verification jobs and added a published-asset verification path.

# v1.0.2

- Corrected strict PDF validation when the table detector includes a following question below a chart’s source footer.
- Added regression checks for changed values, missing rows, and extra rows in rendered PDF tables.

# v1.0.1

- Added a macOS installer that configures the user-scoped Codex skill and discovers its runtime automatically from any project.
- Connected existing Poppler or installed Xpdf `pdftotext` for the UTF-8 title extraction check on macOS.
- Added installation and document generation checks on Apple Silicon and Intel macOS.

# v1.0

- Added CLI version reporting and an optional budget label-column heading for comparisons across fiscal aggregates or sectors.
- Validated the release with public budget, birth-registration and employment data and exercised the packaged skill in an isolated Codex workspace.
- Documented dependency checks, archive verification and scoped installation.

# v0.5

- Added sourced bar and line charts drawn with native Typst vectors. PDF and HWPX include a table of the source values.
- Added sequential batch builds with per-document QA, isolated numbered directories, and a manifest that records partial progress.

# v0.4

- Added local PDF checks for page numbers, blank pages, text bounds, Korean glyph extraction, document text, citations and table cells.
- Added the standalone `check-pdf` command and the optional build gate `--strict-pdf`.
- Enabled page previews with either Poppler or PyMuPDF.

# v0.3

- Selected PDF layouts for seven existing document types independently of the four theme palettes.
- Added synthetic audit, hearing, policy, briefing and ebook examples.
- Verified all layouts, long-table pagination and HWPX export with the v0.2 toolchain.

# v0.2

- Clarified the Korean PDF hierarchy, title and paragraph wrapping, question labels and source references across all four themes.
- Improved table spacing, repeat headers and long-row pagination. Kept won amounts and rates aligned and split oversized figures at a thousands separator.
- Verified report, budget and three-page stress output using the v0.1-beta toolchain and report gate.

# v0.1-beta

- Applied report-style example wording, Korean date display and explicit budget-rate labels.
- Recorded the raw KORDOC report gate and limited question punctuation exceptions to verified structured HWPX lines.
- Exercised PDF and HWPX generation, HWPX extraction and report-gate regressions with local tools.

# v0.1.0-alpha

- Core schema checks, budget calculations, reproducible source preparation.
- Shared Korean Typst template, theme palettes, KORDOC CLI bridge.
- QA manifest, missing dependency guard and preview command.
- Real Typst and KORDOC execution not verified; unit and mock tests only.
