# Document model v1
Use `assets/examples/report.json` as the canonical example. Top-level: schema_version ("1.0"), document_type (report, budget, audit, hearing, policy, briefing, ebook), theme (government, professional, academic, editorial), metadata (title, subtitle, author, date, classification), sources (id, title, locator), sections (title, blocks). Each block has type and source_ids. A paragraph has text and kind (fact, inference, proposal, note); a table has headers and rows of strings; a question has premise, question, followup; a budget has items with name, previous, current (integer won or null). Fact, table, budget and question premise require source IDs; question premise may be empty. Source IDs identify specific page/table/section locators, not merely filenames. Do not claim that the existence of source IDs verifies the facts. Use a fresh output directory for each build. The build copies normalized JSON, main.typ, Markdown, PDF if compiled, and qa.json. Keep them together for reproduction. Styles are proposed defaults, not official government requirements. HWPX output is content-oriented and may have a different layout. No arbitrary executable Typst input is accepted by the JSON renderer.

## Charts

See [Charts and batch builds](charts-and-batch.md) for the optional `chart` block in schema 1.0.

## Budget labels

For a `budget` block, use `label_header` to name the first column for the subject being compared. This optional field accepts a single line of at most 20 characters after trimming. Its default is `사업명`. Use sources and the document subtitle to identify both fiscal years, budget stages and any unit conversions.
