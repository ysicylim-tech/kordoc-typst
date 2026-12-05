#let document = json("document.json")
#let meta = document.metadata
#let kind = document.document_type
#let layout = (
  report: (label: none, title: 26pt, body: 11pt, leading: 0.8em),
  budget: (label: "예산 검토", title: 24pt, body: 11pt, leading: 0.75em),
  audit: (label: "감사 검토", title: 24pt, body: 11pt, leading: 0.8em),
  hearing: (label: "청문 질의", title: 25pt, body: 12pt, leading: 0.85em),
  policy: (label: "정책 검토", title: 27pt, body: 11pt, leading: 0.82em),
  briefing: (label: "브리핑", title: 23pt, body: 10.5pt, leading: 0.7em),
  ebook: (label: none, title: 32pt, body: 11.5pt, leading: 0.95em),
).at(kind)
#let accent = (
  government: rgb("24435d"),
  professional: rgb("176a70"),
  academic: rgb("42474e"),
  editorial: rgb("99533e"),
).at(document.theme)
#let ink = rgb("202830")
#let muted = rgb("4d5964")
#let rule = rgb("d5dce2")
#let tint = accent.lighten(91%)
#let margin-x = 22mm
#let body-width = 210mm - 2 * margin-x

#set page(
  paper: "a4",
  margin: (x: margin-x, top: 21mm, bottom: 20mm),
  footer: context [
    #line(length: 100%, stroke: 0.45pt + rule)
    #align(if kind == "ebook" { center } else { right },
      text(size: 8.5pt, fill: muted, counter(page).display("1")))
  ],
)
#set text(
  font: document.font,
  lang: "ko",
  region: "KR",
  size: layout.body,
  fill: ink,
  cjk-latin-spacing: auto,
  hyphenate: false,
)
#set par(leading: layout.leading, spacing: 1em, linebreaks: "optimized")
#set heading(numbering: "1.")
#show heading.where(level: 1): set text(
  size: if kind == "ebook" { 19pt } else { 15pt },
  weight: "bold",
  fill: accent,
)
#show heading.where(level: 1): set block(above: 16pt, below: 7pt, sticky: true)

#let word-wrap(body, limit: 12) = {
  // Keep short words intact and allow longer strings to wrap in narrow columns.
  show regex("\\S+"): token => if token.text.clusters().len() <= limit { box(token) } else { token }
  body
}

#let title-text(color: accent) = [
  #if layout.label != none {
    text(size: 9pt, fill: color, weight: "bold", layout.label)
    linebreak()
  }
  #text(size: layout.title, weight: "bold", fill: color, word-wrap(meta.title))
  #if meta.subtitle.trim() != "" {
    v(4pt)
    text(size: 11pt, fill: if color == white { white } else { muted }, meta.subtitle)
  }
]

#let metadata-line = {
  let date = document.at("display_date", default: meta.date)
  let details = (meta.author, date, meta.classification)
  text(size: 9pt, fill: muted, details.filter(s => s.trim() != "").join("  |  "))
}

#let title-block = block(width: 100%, above: 0pt, below: 17pt, sticky: true)[
  #if kind == "ebook" {
    align(center)[
      #v(20pt)
      #title-text()
      #v(9pt)
      #metadata-line
      #v(10pt)
      #line(length: 26mm, stroke: 1pt + accent)
      #v(16pt)
    ]
  } else if kind == "briefing" {
    block(width: 100%, fill: accent, inset: (x: 13pt, y: 9pt), title-text(color: white))
    metadata-line
  } else if kind == "hearing" {
    block(width: 100%, stroke: (left: 3pt + accent), inset: (left: 12pt, y: 4pt))[
      #title-text()
      #v(8pt)
      #metadata-line
    ]
  } else if kind == "policy" {
    title-text()
    v(8pt)
    metadata-line
    line(length: 100%, stroke: 1pt + accent)
  } else {
    line(length: 100%, stroke: 2pt + accent)
    v(10pt)
    title-text()
    v(8pt)
    if kind == "budget" {
      block(width: 100%, fill: tint, inset: (x: 8pt, y: 5pt), metadata-line)
    } else { metadata-line }
  }
]

#let citations(ids) = text(size: 8.5pt, fill: muted, "[" + ids.join(", ") + "]")
#let inline-citations(ids) = if ids.len() > 0 {
  h(0.35em)
  citations(ids)
}

#let cell-inset = 5pt
#let cell-size = 9.5pt
#let budget-widths = (30%, 17%, 17%, 17%, 19%)
#let budget-value(value, width) = context {
  set text(size: cell-size, number-width: "tabular")
  let available = body-width * width - 2 * cell-inset
  if measure(value).width <= available {
    box(value)
  } else {
    // The schema's longest amounts fit on two lines when split at a thousands separator.
    let groups = value.split(",")
    let middle = calc.ceil(groups.len() / 2)
    block(breakable: false, par(leading: 0.45em)[
      #groups.slice(0, middle).join(","),
      #linebreak()
      #groups.slice(middle).join(",")
    ])
  }
}

#let document-table(b) = {
  let budget = b.type == "budget"
  let chart = b.type == "chart"
  let columns = b.headers.len()
  let widths = if budget { budget-widths } else if chart { (0.45fr, 2.05fr, 1fr) } else if columns == 2 {
    (1fr, 2fr)
  } else {
    (auto,) * columns
  }
  let cells = b.rows.map(row => row.enumerate().map(((column, value)) => {
    if budget and column > 0 {
      budget-value(value, widths.at(column))
    } else if chart and column == 2 {
      text(number-width: "tabular", value)
    } else {
      word-wrap(value, limit: 4)
    }
  })).flatten()

  set text(size: cell-size)
  set par(leading: 0.63em, spacing: 0.5em)
  table(
    columns: widths,
    align: (x, y) => if (budget and x > 0) or (chart and x == 2) { right + top } else { left + top },
    inset: (x: cell-inset, y: 5pt),
    stroke: 0.4pt + rule,
    fill: (x, y) => if y == 0 { accent.lighten(89%) }
    else if kind == "budget" and budget and x >= 3 { tint }
    else if calc.even(y) {
      rgb("f7f9fa")
    } else { white },
    table.header(
      repeat: true,
      ..b.headers.map(h => table.cell(breakable: false, text(weight: "bold", fill: accent, h))),
      table.hline(stroke: 0.65pt + accent),
    ),
    ..cells,
    table.footer(
      repeat: false,
      table.cell(
        colspan: columns,
        fill: white,
        stroke: none,
        inset: (top: 4pt, bottom: 2pt),
        align: left,
        text(size: 8.5pt, fill: muted, [출처 #citations(b.source_ids)]),
      ),
    ),
  )
}

#let chart-block(b) = {
  let values = b.points.map(point => point.value)
  let lower = b.axis.lower
  let upper = b.axis.upper
  let left-edge = 108pt
  let top-edge = 9pt
  let plot-height = 78pt
  let plot-width = body-width - left-edge - 8pt
  let step = plot-width / values.len()
  let x(index) = left-edge + step * (index + 0.5)
  let y(value) = top-edge + plot-height * ((upper - value) / (upper - lower))
  let bar-width = calc.min(31pt, step * 0.56)

  let title = block(above: 0pt, below: 3pt)[
    #text(weight: "bold", size: 12pt, fill: accent, word-wrap(b.title))
    #h(0.45em)#text(size: 8.5pt, fill: muted, "(" + b.unit.trim() + ")")
  ]

  let plot = block(width: 100%, height: top-edge + plot-height + 20pt)[
    #for (level, label) in b.axis.ticks {
      place(top + left, line(start: (left-edge, y(level)),
        end: (left-edge + plot-width, y(level)), stroke: 0.45pt + rule))
      place(top + left, dx: 0pt, dy: y(level) - 4pt,
        block(width: left-edge - 8pt, align(right, text(size: 8pt, fill: muted, label))))
    }
    #place(top + left, line(start: (left-edge, y(0)),
      end: (left-edge + plot-width, y(0)), stroke: 0.7pt + muted))

    #for (index, value) in values.enumerate() {
      let px = x(index)
      let py = y(value)
      if b.chart_type == "bar" {
        if value == 0 {
          place(top + left, dx: px - 1.5pt, dy: py - 1.5pt,
            circle(radius: 1.5pt, stroke: none, fill: accent))
        } else {
          place(top + left, dx: px - bar-width / 2, dy: calc.min(py, y(0)),
            rect(width: bar-width, height: calc.abs(py - y(0)), stroke: none, fill: accent))
        }
      } else {
        if index > 0 {
          place(top + left, line(start: (x(index - 1), y(values.at(index - 1))),
            end: (px, py), stroke: 1.6pt + accent))
        }
        place(top + left, dx: px - 2.2pt, dy: py - 2.2pt,
          circle(radius: 2.2pt, stroke: none, fill: accent))
      }
      place(top + left, dx: px - 10pt, dy: top-edge + plot-height + 3pt,
        block(width: 20pt, align(center, text(size: 8pt, fill: muted, str(index + 1)))))
    }
  ]
  // A chart and its short value table belong on the same page.
  block(width: 100%, above: 7pt, below: 0pt, breakable: false)[
    #title
    #plot
    #document-table(b)
  ]
}

#let body-paragraph(b) = {
  let body = {
    if b.kind == "inference" { text(weight: "bold", fill: accent, "[분석] ") }
    if b.kind == "proposal" { text(weight: "bold", fill: accent, "[제안] ") }
    word-wrap(b.text)
    inline-citations(b.source_ids)
  }
  if (kind == "policy" and b.kind == "proposal") or (kind == "audit" and b.kind == "inference") {
    block(width: 100%, fill: tint, inset: (x: 10pt, y: 7pt), body)
  } else { body }
  parbreak()
}

#let question-block(b) = {
  let has-premise = b.premise.trim() != ""
  let spoken = kind == "hearing"
  block(
    width: 100%,
    breakable: true,
    stroke: (left: 1.5pt + accent),
    fill: if spoken { tint } else { none },
    inset: if spoken { (x: 13pt, y: 9pt) } else { (x: 9pt, y: 5pt) },
  )[
    #if has-premise {
      word-wrap(b.premise)
      inline-citations(b.source_ids)
      parbreak()
    }
    #text(weight: "bold", fill: accent, "질문: ")#if spoken {
      text(weight: "bold", word-wrap(b.question))
    } else { word-wrap(b.question) }
    #if not has-premise { inline-citations(b.source_ids) }
    #if b.followup.trim() != "" {
      parbreak()
      text(weight: "bold", fill: accent, "후속 질문: ")
      word-wrap(b.followup)
    }
  ]
}

#let show-sources(sources) = {
  heading(level: 1, "근거 자료")
  set text(size: 9.5pt)
  set par(leading: 0.72em, spacing: 0.7em, hanging-indent: 1.2em)
  for source in sources {
    text(weight: "bold", fill: accent, "[" + source.id + "]")
    word-wrap([ #source.title, #source.locator])
    parbreak()
  }
}

#title-block
#for (index, section) in document.sections.enumerate() {
  if kind == "ebook" and index > 0 { pagebreak(weak: true) }
  heading(level: 1, word-wrap(section.title))
  for b in section.blocks {
    if b.type == "paragraph" { body-paragraph(b) }
    if b.type in ("table", "budget") { document-table(b) }
    if b.type == "chart" { chart-block(b) }
    if b.type == "question" { question-block(b) }
  }
}
#if document.sources.len() > 0 { show-sources(document.sources) }
