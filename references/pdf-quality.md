# PDF quality checks

Run the CLI with the Python environment that has PyMuPDF. Check `doctor` for a true `pdf_quality` capability. The CLI uses the PyMuPDF table detector and its unknown-Unicode extraction flag. PyMuPDF is an optional dependency for ordinary builds. Preview accepts either `pdftoppm` or PyMuPDF.

```sh
python3 scripts/kordoc.py build document.json --out build --strict-pdf
python3 scripts/kordoc.py check-pdf build/report.pdf --document build/document.json
python3 scripts/kordoc.py preview build/report.pdf --out build/preview
```

Ordinary builds report findings in `qa.json` under `pdf_quality`. With `--strict-pdf`, only `PASS` satisfies the PDF gate. Failed strict builds keep their artifacts and QA report for review. `check-pdf` prints the same check results and exits 0 for `PASS` and 1 otherwise. Use the JSON for the PDF being checked. The existing `pdf_text_check` field reports the separate Poppler-based title check.

| Status | Meaning |
| --- | --- |
| `PASS` | The automated checks found no issues |
| `REVIEW` | A check found a discrepancy or could not confirm a table |
| `ERROR` | The PDF could not be inspected |
| `SKIPPED` | Required PyMuPDF capabilities are unavailable |
| `NOT_RUN` | No PDF was compiled |

Findings use page numbers or one-based JSON section, block and source indexes. The checks assume the KORDOC-Typst page-number footer and expected Korean font. They compare extractable text and citation markers with JSON and compare table cells in order, rejoining supported page continuations and numeric wraps. A table finder can merge adjacent grids, including header-only and wide tables, and return `TABLE_CONTENT` for a valid layout. Check those pages visually and compare the affected cells with JSON.

Use the report alongside page rendering and source review. Position checks flag extracted text outside the page. Assess overlap, hierarchy, font appearance and the truth of underlying claims separately.
