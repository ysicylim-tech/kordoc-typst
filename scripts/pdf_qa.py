"""Local checks for PDFs produced by the KORDOC-Typst template."""
import re
import unicodedata
from collections import Counter

HANGUL = re.compile(r"[\u1100-\u11ff\u3130-\u318f\uac00-\ud7a3]")
TOLERANCE = 1  # pt, to allow rounding in extracted bounds


def backend():
    try:
        import pymupdf
    except ImportError:
        return None
    if not hasattr(pymupdf.Page, "find_tables") or not hasattr(pymupdf, "TEXT_USE_CID_FOR_UNKNOWN_UNICODE"):
        return None
    return pymupdf


def compact(value):
    return re.sub(r"\s+", "", unicodedata.normalize("NFC", value or ""))


def font_key(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def citation(ids):
    return "[" + ", ".join(ids) + "]"


def document_checks(document, text, findings):
    expected = [(f"metadata.{key}", value) for key, value in document["metadata"].items()
                if key in {"title", "subtitle", "author", "classification"}]
    expected.append(("metadata.date", document["display_date"]))
    citations = Counter()
    tables = []

    for si, section in enumerate(document["sections"], 1):
        section_path = f"sections[{si}]"
        expected.append((section_path + ".title", section["title"]))
        for bi, block in enumerate(section["blocks"], 1):
            path = f"{section_path}.blocks[{bi}]"
            ids = block["source_ids"]
            if ids:
                citations[compact(citation(ids))] += 1
            if block["type"] == "paragraph":
                expected.append((path + ".text", block["text"]))
            elif block["type"] == "question":
                for key in ("premise", "question", "followup"):
                    expected.append((path + "." + key, block[key]))
            else:
                if block["type"] == "chart":
                    expected.append((path + ".title", block["title"]))
                headers = tuple(map(compact, block["headers"]))
                rows = [tuple(map(compact, row)) for row in block["rows"]]
                footer = compact("출처 " + citation(ids))
                tables.append((path, headers, rows, footer))

    for si, source in enumerate(document["sources"], 1):
        marker = citation([source["id"]])
        expected.append((f"sources[{si}]", f"{marker} {source['title']}, {source['locator']}"))
        citations[marker] += 1

    stream = compact(text)
    for path, value in expected:
        if compact(value) not in stream:
            findings.append({"code": "MISSING_TEXT", "location": path})
    for si, (marker, count) in enumerate(citations.items(), 1):
        actual = stream.count(marker)
        if actual < count:
            findings.append({"code": "MISSING_CITATION", "group": si,
                             "expected": count, "observed": actual})
    return tables


def table_checks(pdf, expected, findings):
    if not expected:
        return
    # Only table grids with the declared headers are eligible for comparison.
    signatures = {headers for _, headers, _, _ in expected}
    fragments = []
    for page in pdf:
        # The detector may return a lower table before an upper table on the same page.
        for table in sorted(page.find_tables().tables, key=lambda item: (item.bbox[1], item.bbox[0])):
            rows = [tuple(map(compact, row)) for row in table.extract()]
            if rows and rows[0] in signatures:
                fragments.append((page.number + 1, rows[0], rows[1:]))

    cursor = 0
    for path, headers, rows, footer in expected:
        row_index = 0
        pending = None
        last_page = None
        matched = False
        while cursor < len(fragments):
            page, header, data = fragments[cursor]
            if header != headers or (last_page is not None and page != last_page + 1):
                break
            cursor += 1
            last_page = page
            if data and data[-1] == (footer, *("" for _ in headers[1:])):
                data = data[:-1]

            for i, row in enumerate(data):
                if pending is not None:
                    row = tuple(left + right for left, right in zip(pending, row))
                    pending = None
                if row_index == len(rows):
                    break
                expected_row = rows[row_index]
                if row == expected_row:
                    row_index += 1
                elif i == len(data) - 1 and any(row) and all(
                    value.startswith(part) for value, part in zip(expected_row, row)
                ):
                    # Typst repeats the header and continues the last row on the next page.
                    pending = row
                else:
                    break
            else:
                if row_index == len(rows):
                    matched = True
                    break
                continue
            break

        if not matched:
            finding = {"code": "TABLE_CONTENT", "location": path, "verified_rows": row_index}
            if last_page is not None:
                finding["page"] = last_page
            findings.append(finding)
    if cursor < len(fragments):
        findings.append({"code": "EXTRA_TABLE_FRAGMENT", "page": fragments[cursor][0]})


def check_pdf(path, document):
    engine = backend()
    if engine is None:
        return {"status": "SKIPPED", "findings": [{"code": "PYMUPDF_UNAVAILABLE"}]}

    result = {"status": "ERROR", "engine": "PyMuPDF", "findings": []}
    findings = result["findings"]
    content = []
    try:
        with engine.open(path, filetype="pdf") as pdf:
            if not pdf.is_pdf or pdf.needs_pass or not pdf.page_count or pdf.is_repaired:
                findings.append({"code": "UNREADABLE_PDF"})
                return result
            result["page_count"] = pdf.page_count
            flags = engine.TEXTFLAGS_DICT & ~(
                engine.TEXT_PRESERVE_IMAGES | engine.TEXT_MEDIABOX_CLIP |
                engine.TEXT_USE_CID_FOR_UNKNOWN_UNICODE
            )
            expected_font = font_key(document["font"])
            for index, page in enumerate(pdf, 1):
                if page.rotation:
                    findings.append({"code": "ROTATED_PAGE", "page": index})
                limit = page.rect + (-TOLERANCE, -TOLERANCE, TOLERANCE, TOLERANCE)
                data = page.get_text("dict", flags=flags, clip=engine.INFINITE_RECT())
                spans = [span for block in data["blocks"] for line in block.get("lines", [])
                         for span in line["spans"] if span["text"].strip()]
                footer = [span["text"].strip() for span in spans
                          if span["bbox"][1] > page.rect.height - 35]
                body = [span["text"] for span in spans
                        if span["bbox"][1] <= page.rect.height - 35]
                content.extend(body)
                if footer != [str(index)]:
                    findings.append({"code": "PAGE_NUMBER", "page": index})
                if not body:
                    findings.append({"code": "EMPTY_PAGE", "page": index})
                if any(not limit.contains(engine.Rect(span["bbox"])) for span in spans):
                    findings.append({"code": "TEXT_OUTSIDE_PAGE", "page": index})
                if any("\ufffd" in span["text"] for span in spans):
                    findings.append({"code": "UNMAPPED_GLYPH", "page": index})
                if any(HANGUL.search(span["text"]) and expected_font not in font_key(span["font"])
                       for span in spans):
                    findings.append({"code": "KOREAN_FONT_FALLBACK", "page": index})

            expected = document_checks(document, "".join(content), findings)
            table_checks(pdf, expected, findings)
    except (OSError, ValueError, RuntimeError):
        findings.append({"code": "PDF_INSPECTION_FAILED"})
        return result

    result["status"] = "REVIEW" if findings else "PASS"
    return result
