// BookForge Typst template. build.py copies this to 06_build/book.typ, writes
// 06_build/build_config.json, converts manuscript.md to 06_build/body.typ with
// Pandoc, inlines it in place of the #include line below, then runs
// `typst compile --root books/<slug> 06_build/book.typ`.
// Do not hand-edit files in 06_build/: change this template and re-run 11_build.

#let cfg = json("build_config.json")
#let is-print = cfg.trim != "screen"

#set document(title: cfg.title, author: cfg.author)
#set text(font: ("Libertinus Serif", "New Computer Modern"), size: 11pt, lang: cfg.lang, hyphenate: true)
#set par(justify: true, leading: 0.68em, first-line-indent: (amount: 1.2em, all: false), spacing: 0.9em)

#set page(
  width: cfg.page_width_in * 1in,
  height: cfg.page_height_in * 1in,
  margin: if is-print {
    (inside: 0.875in, outside: 0.625in, top: 0.75in, bottom: 0.85in)
  } else {
    (x: 0.8in, top: 0.8in, bottom: 0.85in)
  },
  numbering: none,
  footer: context {
    let n = counter(page).display()
    if page.numbering != none {
      if is-print and calc.even(counter(page).get().first()) { align(left, n) }
      else if is-print { align(right, n) }
      else { align(center, n) }
    }
  },
)

// Links: visible and clickable on screen; plain ink for print.
#show link: it => if is-print { it } else { text(fill: rgb("#1f4e8c"), it) }

// Chapter openings.
#show heading.where(level: 1): it => {
  pagebreak(weak: true)
  v(1.6in)
  set par(justify: false, first-line-indent: 0pt)
  block(text(size: 22pt, weight: "regular", it.body))
  v(0.6in)
}
#show heading.where(level: 2): it => {
  v(0.8em)
  block(text(size: 13.5pt, weight: "bold", it.body))
  v(0.3em)
}
#show heading.where(level: 3): it => block(text(size: 11.5pt, style: "italic", it.body))

// Callouts (> blockquotes).
#show quote.where(block: true): it => block(
  inset: (left: 1em, y: 0.5em), stroke: (left: 1.5pt + luma(150)), width: 100%,
  text(style: "italic", it.body),
)

#show figure: set block(breakable: false)
#show figure.caption: set text(size: 9.5pt)
#set footnote.entry(separator: line(length: 30%, stroke: 0.5pt))
#show footnote.entry: set text(size: 9pt)

// Pandoc emits #divider() for horizontal rules.
#let divider() = align(center, block(above: 1.2em, below: 1.2em, text(fill: luma(120))[#sym.ast.op #h(1em) #sym.ast.op #h(1em) #sym.ast.op]))
#let horizontalrule = divider()

// ---- front-matter helpers, called from raw ```{=typst}``` blocks in manuscript.md
#let bf-half-title() = {
  page(numbering: none, align(center + horizon, text(size: 20pt, cfg.title)))
}
#let bf-title-page() = {
  page(numbering: none, {
    set par(justify: false, first-line-indent: 0pt)
    v(2in)
    align(center, text(size: 28pt, cfg.title))
    if cfg.subtitle != "" { v(0.4em); align(center, text(size: 14pt, style: "italic", cfg.subtitle)) }
    v(1fr)
    align(center, text(size: 14pt, cfg.author))
    if cfg.publisher != "" { v(0.5em); align(center, text(size: 10pt, cfg.publisher)) }
    v(0.6in)
  })
}
#let bf-toc() = {
  pagebreak(weak: true)
  outline(title: [Contents], depth: 1, indent: auto)
}
#let bf-start-body() = {
  pagebreak(weak: true)
  counter(page).update(1)
}

#include "body.typ"
