# Charts and batch builds

## Chart input

Start from [charts.json](../assets/examples/charts.json). A `chart` block belongs in a section alongside paragraphs and tables. Fill in `chart_type` (`bar` or `line`), `title`, `unit`, `points` and `source_ids`. Each point has a `label` and a signed integer `value` from −10¹⁸ to 10¹⁸. Use 1–10 points for bars and 2–10 for a line. Enter points in display order, using time order for a timeline. Labels must be unique after trimming and at most 24 characters. Titles and units are single lines of at most 100 and 16 characters. All points share the stated unit. Use the original source values or document the scaling in the unit and source.

The PDF draws a vector plot and shows a numbered table of exact values with a source marker. Both plot types include a zero baseline. The table ties each axis number to the point label and value. Automatic PDF QA compares the chart title, data table and citations with JSON. Review the plot scaling and shapes in the preview. Editable HWPX contains the chart title, value table and sources.

## Batch generation

```sh
python3 scripts/kordoc.py batch report.json budget.json charts.json \
  --out output-batch --strict-pdf --hwpx
```

Use a fresh output directory. Pass paths in the order you want to build them. Each input uses a numbered subdirectory such as `001` and `002`, even when basenames are identical. Use a single build if only one document needs different settings. The batch accepts the normal build flags, including `--prepare-only` when you need sources without a compiled PDF.

Read `batch.json` for per-document status and links to available `qa.json` files. A failed document leaves successful siblings available and the CLI exits 1 after trying all inputs. `BUILT` means the requested build completed. Inspect its QA before delivery. An interrupted batch has `INCOMPLETE` status and preserves the entries committed before the interruption. Rebuild outstanding inputs in a new directory.
