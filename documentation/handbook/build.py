#!/usr/bin/env python3
"""Builds the bilingual IQAMA team handbook (HTML, then PDF with headless Chrome).

    python3 documentation/handbook/build.py
Output: documentation/IQAMA-Team-Handbook.pdf (+ handbook.html next to this file).
"""
import shutil
import subprocess
import sys
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import content_ar  # noqa: E402
import content_en  # noqa: E402
import diagrams  # noqa: E402

OUT_HTML = HERE / "handbook.html"
OUT_PDF = HERE.parent / "IQAMA-Team-Handbook.pdf"


def state_diagram(name, C):
    S = C.STATE
    n = S.get("names", {})
    lab = lambda code: n.get(code, code)  # noqa: E731
    rtl = C.DIR == "rtl"
    if name == "listing":
        t = S["listing_t"]
        return diagrams.state_machine(
            [("CLOSED", lab("CLOSED"), 40, 70, "n"), ("ACTIVE", lab("ACTIVE"), 330, 70, "g"), ("HIDDEN", lab("HIDDEN"), 620, 70, "r")],
            [("ACTIVE", "CLOSED", t["close"], -9), ("CLOSED", "ACTIVE", t["reopen"], 9),
             ("ACTIVE", "HIDDEN", t["hide"], -9), ("HIDDEN", "ACTIVE", t["restore"], 9)], rtl, h=190)
    if name == "offer":
        t = S["offer_t"]
        return diagrams.state_machine(
            [("DRAFT", lab("DRAFT"), 10, 70, "n"), ("PENDING_REVIEW", lab("PENDING_REVIEW"), 225, 70, "w"),
             ("PUBLISHED", lab("PUBLISHED"), 440, 70, "g"), ("ARCHIVED", lab("ARCHIVED"), 655, 70, "n")],
            [("DRAFT", "PENDING_REVIEW", t["submit"], -9), ("PENDING_REVIEW", "DRAFT", t["reject"], 9),
             ("PENDING_REVIEW", "PUBLISHED", t["publish"], -9), ("PUBLISHED", "PENDING_REVIEW", t["edit"], 9),
             ("PUBLISHED", "ARCHIVED", t["archive"], 0)], rtl, w=810, h=190)
    if name == "residence":
        t = S["res_t"]
        return diagrams.state_machine(
            [("NEW", lab("NEW"), 30, 40, "b"), ("IN_PROGRESS", lab("IN_PROGRESS"), 330, 40, "w"),
             ("RESOLVED", lab("RESOLVED"), 630, 40, "g"), ("REJECTED", lab("REJECTED"), 330, 170, "r")],
            [("NEW", "IN_PROGRESS", t["take"], 0), ("IN_PROGRESS", "RESOLVED", t["resolve"], 0),
             ("NEW", "REJECTED", t["reject"], 0), ("IN_PROGRESS", "REJECTED", "", 0)], rtl, h=240)
    if name == "support":
        t = S["support_t"]
        return diagrams.state_machine(
            [("OPEN", lab("OPEN"), 40, 60, "w"), ("ASSIGNED", lab("ASSIGNED"), 330, 60, "b"), ("CLOSED", lab("CLOSED"), 620, 60, "n")],
            [("OPEN", "ASSIGNED", t["claim"], 0), ("ASSIGNED", "CLOSED", t["close"], 0)], rtl, h=150)
    if name == "event":
        t = S["event_t"]
        return diagrams.state_machine(
            [("DRAFT", lab("DRAFT"), 40, 60, "n"), ("PUBLISHED", lab("PUBLISHED"), 330, 60, "g"), ("CANCELLED", lab("CANCELLED"), 620, 60, "r")],
            [("DRAFT", "PUBLISHED", t["publish"], 0), ("PUBLISHED", "CANCELLED", t["cancel"], 0)], rtl, h=150)
    if name == "report":
        t = S["report_t"]
        return diagrams.state_machine(
            [("RESOLVED", lab("RESOLVED"), 40, 70, "g"), ("OPEN", lab("OPEN"), 330, 70, "b"), ("HIDDEN", lab("HIDDEN"), 620, 70, "r")],
            [("OPEN", "RESOLVED", t["resolve"], 0), ("OPEN", "HIDDEN", t["hide"], -9), ("HIDDEN", "OPEN", t["restore"], 9)], rtl, h=190)
    raise KeyError(name)


def render_blocks(blocks, C, counters):
    out = []
    for block in blocks:
        kind = block[0]
        if kind == "h":
            out.append(f"<h3>{escape(block[1])}</h3>")
        elif kind == "p":
            out.append(f"<p>{escape(block[1])}</p>")
        elif kind in ("ul", "ol"):
            items = "".join(f"<li>{escape(i)}</li>" for i in block[1])
            out.append(f"<{kind}>{items}</{kind}>")
        elif kind == "table":
            head = "".join(f"<th>{escape(h)}</th>" for h in block[1])
            rows = "".join("<tr>" + "".join(f"<td>{escape(c)}</td>" for c in r) + "</tr>" for r in block[2])
            out.append(f'<table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>')
        elif kind == "note":
            _, tone, title, text = block
            out.append(f'<aside class="note note-{tone}"><strong>{escape(title)}</strong><p>{escape(text)}</p></aside>')
        elif kind == "code":
            out.append(f'<pre dir="ltr">{escape(block[1])}</pre>')
        elif kind in ("fig", "state"):
            counters["fig"] += 1
            rtl = C.DIR == "rtl"
            svg = getattr(diagrams, block[1])(C.D[block[1]], rtl) if kind == "fig" else state_diagram(block[1], C)
            out.append(f'<figure>{svg}<figcaption>{C.META["figure"]} {counters["fig"]}. {escape(block[2])}</figcaption></figure>')
        else:
            raise ValueError(kind)
    return "\n".join(out)


def render_language(C):
    toc, body = [], []
    counters = {"ch": 0, "fig": 0}
    for entry in C.CHAPTERS:
        if entry[0] == "part":
            title = C.META[entry[1]]
            toc.append(f'<li class="toc-part">{escape(title)}</li>')
            body.append(f'<section class="part-page"><h1 class="part-title">{escape(title)}</h1></section>')
            continue
        counters["ch"] += 1
        n = counters["ch"]
        anchor = f"{C.LANG}-{entry[1]}"
        if entry[0] == "svc":
            _, key, title, sub, blocks = entry
            header = (f'<header class="ch-head"><span class="ch-num">{n}</span><div><h2 id="{anchor}">{escape(title)}</h2>'
                      f'<p class="ch-sub" dir="ltr">{escape(sub)}</p></div></header>')
        else:
            _, key, title, blocks = entry
            header = f'<header class="ch-head"><span class="ch-num">{n}</span><div><h2 id="{anchor}">{escape(title)}</h2></div></header>'
        toc.append(f'<li><a href="#{anchor}"><span class="toc-n">{n}</span>{escape(title)}</a></li>')
        body.append(f'<section class="chapter">{header}{render_blocks(blocks, C, counters)}</section>')

    cover = f"""
    <section class="cover">
      <div class="brand"><span class="mark">IQ</span><span>IQAMA</span></div>
      <h1>{escape(C.META["title"])}</h1>
      <p class="subtitle">{escape(C.META["subtitle"])}</p>
      <p class="for">{escape(C.META["for"])}</p>
      <div class="cover-fig">{diagrams.architecture(C.D["architecture"], C.DIR == "rtl")}</div>
      <p class="lang-tag">{escape(C.META["lang_name"])}</p>
    </section>
    <section class="toc"><h2>{escape(C.META["toc"])}</h2><ol>{''.join(toc)}</ol></section>"""
    return f'<div class="lang" lang="{C.LANG}" dir="{C.DIR}">{cover}{"".join(body)}</div>'


CSS = """
@page { size: A4; margin: 16mm 15mm 18mm; }
:root { --teal:#1d5653; --teal-soft:#e3f1ef; --ink:#14262b; --muted:#5b6b70; --line:#d5e0df; }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin:0; font-family: "Geist", "IBM Plex Sans Arabic", "Noto Sans Arabic", sans-serif; color: var(--ink); font-size: 10.6pt; line-height: 1.55; }
[lang="ar"] { font-family: "IBM Plex Sans Arabic", "Noto Sans Arabic", "Geist", sans-serif; font-size: 11pt; line-height: 1.75; }
h1,h2,h3 { line-height:1.2; margin:0; }
p { margin: 0 0 8pt; }
.cover { break-after: page; min-height: 255mm; display:flex; flex-direction:column; justify-content:center; gap: 10pt; }
.brand { display:flex; align-items:center; gap:8pt; font-weight:700; letter-spacing:.12em; color:var(--teal); }
.mark { display:inline-grid; place-items:center; width:30pt; height:30pt; border-radius:7pt; background:var(--teal); color:#fff; font-size:11pt; letter-spacing:0; }
.cover h1 { font-size: 30pt; color: var(--ink); margin-top: 6pt; }
.subtitle { font-size: 14pt; color: var(--muted); }
.for { max-width: 150mm; }
.cover-fig { margin-top: 10pt; border:1px solid var(--line); border-radius: 10pt; padding: 8pt; }
.lang-tag { color: var(--teal); font-weight: 600; }
.toc { break-after: page; }
.toc h2 { font-size: 20pt; margin-bottom: 12pt; }
.toc ol { list-style:none; padding:0; margin:0; }
.toc li { border-bottom: 1px solid var(--line); }
.toc li a { display:flex; gap: 10pt; padding: 5pt 0; color: var(--ink); text-decoration:none; }
.toc-n { color: var(--teal); font-weight: 700; min-width: 18pt; }
.toc-part { font-weight:700; color: var(--teal); padding: 12pt 0 4pt; border-bottom: 2px solid var(--teal) !important; }
.part-page { break-before: page; break-after: page; min-height: 250mm; display:flex; align-items:center; }
.part-title { font-size: 26pt; color: var(--teal); border-inline-start: 6pt solid var(--teal); padding-inline-start: 14pt; }
.chapter { break-before: page; }
.ch-head { display:flex; gap: 12pt; align-items:flex-start; margin-bottom: 12pt; padding-bottom: 8pt; border-bottom: 2px solid var(--teal); }
.ch-num { display:inline-grid; place-items:center; min-width: 26pt; height: 26pt; border-radius: 6pt; background: var(--teal); color:#fff; font-weight:700; }
.ch-head h2 { font-size: 18pt; }
.ch-sub { color: var(--muted); font-family: "Geist Mono", monospace; font-size: 9pt; margin: 3pt 0 0; text-align: start; }
[dir="rtl"] .ch-sub { text-align: right; }
h3 { font-size: 12.5pt; color: var(--teal); margin: 14pt 0 6pt; break-after: avoid; }
ul, ol { margin: 0 0 8pt; padding-inline-start: 18pt; }
li { margin-bottom: 3pt; }
table { width:100%; border-collapse: collapse; margin: 4pt 0 10pt; font-size: 9.4pt; break-inside: auto; }
[lang="ar"] table { font-size: 9.8pt; }
th { background: var(--teal-soft); color: var(--teal); text-align: start; padding: 5pt 6pt; font-weight: 650; }
td { border-bottom: 1px solid var(--line); padding: 5pt 6pt; vertical-align: top; unicode-bidi: plaintext; text-align: start; }
[dir="rtl"] td { text-align: right; }
tr { break-inside: avoid; }
pre { background: #f3f6f6; border: 1px solid var(--line); border-radius: 6pt; padding: 8pt 10pt; font-family: "Geist Mono", ui-monospace, monospace; font-size: 8.4pt; line-height: 1.45; white-space: pre-wrap; break-inside: avoid; text-align: left; direction: ltr; }
figure { margin: 8pt 0 12pt; break-inside: avoid; }
figure svg { width: 100%; height: auto; display:block; }
figcaption { font-size: 9pt; color: var(--muted); text-align: center; margin-top: 4pt; }
.note { border-radius: 7pt; padding: 8pt 11pt; margin: 6pt 0 10pt; break-inside: avoid; border-inline-start: 4pt solid; }
.note strong { display:block; margin-bottom: 2pt; }
.note p { margin:0; }
.note-info { background:#e6f0f8; border-color:#1f5f8b; }
.note-tip { background: var(--teal-soft); border-color: var(--teal); }
.note-warn { background:#fdf1e0; border-color:#a8590c; }
.lang + .lang .cover { break-before: page; }
"""


def build():
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>IQAMA Team Handbook</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Geist:wght@400..700&family=Geist+Mono:wght@400;500&family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&display=block">
<style>{CSS}</style></head><body>
{render_language(content_en)}
{render_language(content_ar)}
</body></html>"""
    OUT_HTML.write_text(html, encoding="utf-8")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        print(f"HTML written to {OUT_HTML}; no Chrome found to print the PDF.")
        return
    subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-sandbox", "--no-pdf-header-footer",
                    "--virtual-time-budget=20000", "--run-all-compositor-stages-before-draw",
                    f"--print-to-pdf={OUT_PDF}", OUT_HTML.as_uri()], check=True, capture_output=True)
    print(f"PDF written to {OUT_PDF}")


if __name__ == "__main__":
    build()
