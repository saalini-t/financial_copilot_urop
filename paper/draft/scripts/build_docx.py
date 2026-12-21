"""Builds paper/draft/main.docx: a genuinely editable Word document of the
full manuscript, assembled directly from the same .tex section files that
are the canonical LaTeX source (single source of truth -- this script does
not duplicate manuscript prose, it converts it).

No pandoc or LaTeX-to-Word converter is installed in this environment (see
NOTES.md), so this is a purpose-built converter for exactly the bounded
LaTeX dialect used in paper/draft/sections/*.tex (this project's own,
hand-authored files -- not a general LaTeX parser). It handles: \\section,
\\subsection, \\subsection*, \\paragraph; \\textbf/\\emph/\\textit/\\texttt/
\\textsc; \\cite{} (resolved against references.bib and rendered as an
author-year-style bracketed citation); \\ref{}/\\label{} (resolved to the
referenced heading title or figure/table caption); itemize/enumerate;
table/tabular (including \\input{tables/*.tex} bodies) as native Word
tables; figure/subfigure/includegraphics as embedded images with editable
caption paragraphs; and a light, documented, best-effort flattening of
inline math to readable text (Word has no native TeX math -- this is the
documented limitation Phase 12 anticipates).

Usage:
    python paper/draft/scripts/build_docx.py
"""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

COUNTERS = {"table": 0, "figure": 0}

ROOT = Path(__file__).resolve().parent.parent
SECTIONS_DIR = ROOT / "sections"
TABLES_DIR = ROOT / "tables"
FIGURES_DIR = ROOT / "figures"
BIB_PATH = ROOT / "references.bib"
MAIN_TEX = ROOT / "main.tex"
OUT_PATH = ROOT / "Financial_Copilot_Research_Paper_Revised.docx"

SECTION_ORDER = [
    "00_abstract", "01_introduction", "02_related_work", "03_research_gaps",
    "04_problem_formulation", "05_architecture", "05b_worked_example", "05c_explanation",
    "06_benchmark_dataset", "06b_reference_policy",
    "07_retrieval", "08_methodology", "09_evaluation", "09b_statistics", "10_results",
    "10b_case_studies", "11_discussion", "12_limitations", "12b_validation_ethics", "13_conclusion",
    "14_reviewer_response",
]

# ---------------------------------------------------------------------------
# Bibliography parsing (references.bib -> {key: display string})
# ---------------------------------------------------------------------------

def parse_bib(path: Path) -> dict[str, dict[str, str]]:
    text = path.read_text(encoding="utf-8")
    entries = {}
    for m in re.finditer(r"@(\w+)\{([^,]+),(.*?)\n\}", text, re.S):
        _, key, body = m.groups()
        fields = {}
        for fm in re.finditer(r"(\w+)\s*=\s*\{(.*?)\}\s*,?\s*\n", body, re.S):
            fields[fm.group(1).lower()] = re.sub(r"\s+", " ", fm.group(2)).strip()
        entries[key.strip()] = fields
    return entries


_LATEX_ACCENTS = {
    '\\"u': "ü", '\\"o': "ö", '\\"a': "ä",
    "\\'e": "é", "\\'a": "á", "\\c{c}": "ç",
}


def _clean_bib_text(s: str) -> str:
    for lit, rep in _LATEX_ACCENTS.items():
        s = s.replace(lit, rep)
    s = re.sub(r"\\url\{([^}]*)\}", r"\1", s)
    return s.replace("{", "").replace("}", "")


def bib_display(fields: dict[str, str]) -> str:
    author = _clean_bib_text(fields.get("author", ""))
    title = _clean_bib_text(fields.get("title", ""))
    venue = _clean_bib_text(fields.get("booktitle") or fields.get("journal") or fields.get("howpublished", ""))
    year = fields.get("year", "")
    parts = [p for p in (author, f'"{title}."' if title else "", venue, year) if p]
    return ", ".join(parts) + "."


def bib_short(fields: dict[str, str], key: str) -> str:
    author = fields.get("author", "")
    first_author_last = re.split(r"\s+and\s+", author)[0].split(",")[0].strip() if author else key
    year = fields.get("year", "?")
    return f"{first_author_last} {year}"


# ---------------------------------------------------------------------------
# Label resolution (built in a first pass over all section texts)
# ---------------------------------------------------------------------------

HEADING_NUMBERS: list[str] = []  # consumed in document order by process_section
_HEADING_RE = re.compile(r"\\(section|subsection)(\*?)\{")
_BLOCK_RE = re.compile(r"\\begin\{(table|figure)\}")


def build_label_index(raw_texts: dict[str, str]) -> dict[str, str]:
    """Numbers sections, subsections, tables and figures in document order and maps
    every \\label to 'Section N', 'Section N.M', 'Table N' or 'Figure N'."""
    label_to_text: dict[str, str] = {}
    sec = sub = tab = fig = 0
    HEADING_NUMBERS.clear()
    for name in SECTION_ORDER:
        text = raw_texts[name]
        events = [(m.start(), "h", m) for m in _HEADING_RE.finditer(text)]
        events += [(m.start(), "b", m) for m in _BLOCK_RE.finditer(text)]
        for pos, kind, m in sorted(events, key=lambda e: e[0]):
            if kind == "h":
                level, star = m.group(1), m.group(2)
                if star:
                    HEADING_NUMBERS.append("")
                    number = None
                elif level == "section":
                    sec += 1; sub = 0
                    number = f"{sec}"
                    HEADING_NUMBERS.append(number)
                else:
                    sub += 1
                    number = f"{sec}.{sub}"
                    HEADING_NUMBERS.append(number)
                after = text[m.end():]
                lab = re.match(r"[^\n]*\}\s*\n\s*\\label\{([^}]*)\}", after) or re.match(r"[^\n]*\}\s*\\label\{([^}]*)\}", after)
                if lab and number:
                    label_to_text[lab.group(1)] = f"Section {number}"
            else:
                if m.group(1) == "table":
                    tab += 1; tag = f"Table {tab}"
                else:
                    fig += 1; tag = f"Figure {fig}"
                end = text.find("\\end{" + m.group(1) + "}", m.end())
                for lab in re.finditer(r"\\label\{([^}]*)\}", text[m.end():end]):
                    label_to_text[lab.group(1)] = tag
    return label_to_text


# ---------------------------------------------------------------------------
# Inline markup -> list[(text, {bold,italic,mono,smallcaps})]
# ---------------------------------------------------------------------------

_INLINE_CMDS = {
    "textbf": {"bold": True},
    "textit": {"italic": True},
    "emph": {"italic": True},
    "texttt": {"mono": True},
    "textsc": {"smallcaps": True},
}

LABEL_INDEX: dict[str, str] = {}
BIB_ENTRIES: dict[str, dict[str, str]] = {}
CITED_KEYS: set[str] = set()


def _strip_math(s: str) -> str:
    """Best-effort flattening of inline math to readable plain text -- Word
    has no native TeX math, so this is the documented limitation (see
    NOTES.md / the reproducibility doc), not a faithful render. Handles
    exactly the macros actually used in this manuscript's math spans."""
    s = s.replace("\\times", "x").replace("\\geq", ">=").replace("\\leq", "<=")
    s = s.replace("\\to", "->").replace("\\in", "in").replace("\\cup", "or")
    s = s.replace("\\bot", "NULL").replace("\\checkmark", "YES")
    s = s.replace("\\mathrm", "").replace("\\emph", "")
    for cmd in ("mathit", "mathcal", "textsc", "texttt", "textbf"):
        s = re.sub(r"\\" + cmd + r"\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\\hat\{([^}]*)\}", r"\1-hat", s)
    s = re.sub(r"_\{([^}]*)\}", r"_\1", s)
    s = re.sub(r"\^\{([^}]*)\}", r"^\1", s)
    s = s.replace("\\_", "_")
    s = s.replace("\\", "")
    return s


def clean_inline(s: str) -> str:
    """Flatten formatting to plain text (used only for labels/captions index
    and table cells where we don't need rich runs)."""
    return "".join(t for t, _ in parse_inline(s))


def parse_inline(s: str) -> list[tuple[str, dict]]:
    """Recursive-descent-ish parse of a bounded LaTeX inline dialect into
    (text, style) spans. style keys: bold/italic/mono/smallcaps (bool)."""
    spans: list[tuple[str, dict]] = []
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if ch == "%" and (i == 0 or s[i - 1] != "\\"):
            # rest of line is a comment
            nl = s.find("\n", i)
            i = nl if nl != -1 else n
            continue
        if ch == "$":
            j = s.find("$", i + 1)
            if j == -1:
                j = n
            spans.append((_strip_math(s[i + 1:j]), {"italic": True}))
            i = j + 1
            continue
        if ch == "\\":
            # known inline formatting commands
            matched = False
            for cmd, style in _INLINE_CMDS.items():
                pat = "\\" + cmd + "{"
                if s[i:i + len(pat)] == pat:
                    depth = 1
                    j = i + len(pat)
                    start = j
                    while j < n and depth > 0:
                        if s[j] == "{":
                            depth += 1
                        elif s[j] == "}":
                            depth -= 1
                        j += 1
                    inner = s[start:j - 1]
                    for t, st in parse_inline(inner):
                        merged = dict(st)
                        merged.update(style)
                        spans.append((t, merged))
                    i = j
                    matched = True
                    break
            if matched:
                continue
            if s[i:i + 5] == "\\cite":
                j = s.find("{", i)
                k = s.find("}", j) if j != -1 else -1
                if j == -1 or k == -1:
                    # malformed/truncated input (e.g. a caption cut off
                    # mid-command) -- never let i go backward or stall
                    i += 5
                    continue
                keys = [key.strip() for key in s[j + 1:k].split(",")]
                CITED_KEYS.update(keys)
                label = "; ".join(bib_short(BIB_ENTRIES.get(key, {}), key) for key in keys)
                spans.append((f"({label})", {"italic": True}))
                i = k + 1
                continue
            if s[i:i + 4] == "\\ref":
                j = s.find("{", i)
                k = s.find("}", j) if j != -1 else -1
                if j == -1 or k == -1:
                    i += 4
                    continue
                key = s[j + 1:k]
                resolved = LABEL_INDEX.get(key, key)
                spans.append((resolved, {}))
                i = k + 1
                continue
            if s[i:i + 6] == "\\label":
                j = s.find("{", i)
                k = s.find("}", j) if j != -1 else -1
                if j == -1 or k == -1:
                    i += 6
                    continue
                i = k + 1
                continue
            if s[i:i + 9] == "\\texttt{}":
                i += 9
                continue
            # escaped punctuation
            for lit, rep in (("\\%", "%"), ("\\_", "_"), ("\\&", "&"), ("\\#", "#"), ("\\$", "$")):
                if s[i:i + len(lit)] == lit:
                    spans.append((rep, {}))
                    i += len(lit)
                    matched = True
                    break
            if matched:
                continue
            if s[i:i + 2] == "\\\\":
                spans.append(("\n", {}))
                i += 2
                continue
            # unknown command: drop the backslash-word, keep going
            m = re.match(r"\\[a-zA-Z]+\*?", s[i:])
            if m:
                i += m.end()
                continue
            i += 1
            continue
        if s[i:i + 3] == "---":
            spans.append(("\u2014", {}))
            i += 3
            continue
        if s[i:i + 2] == "--":
            spans.append(("\u2013", {}))
            i += 2
            continue
        if ch == "~":
            spans.append((" ", {}))
            i += 1
            continue
        if ch in "{}":
            i += 1
            continue
        # plain run until next special char
        j = i
        while j < n and s[j] not in "\\$%~{}" and not (s[j] == "-" and s[j:j + 2] in ("--",)):
            j += 1
        if j == i:
            j = i + 1
        spans.append((s[i:j], {}))
        i = j
    return spans


def add_runs(paragraph, spans: list[tuple[str, dict]]):
    for text, style in spans:
        if text == "":
            continue
        parts = text.split("\n")
        for idx, part in enumerate(parts):
            if idx > 0:
                paragraph.add_run().add_break()
            if part == "":
                continue
            run = paragraph.add_run(part)
            run.bold = style.get("bold", False)
            run.italic = style.get("italic", False)
            if style.get("mono"):
                run.font.name = "Consolas"
            if style.get("smallcaps"):
                run.font.small_caps = True


# ---------------------------------------------------------------------------
# Block-level parsing
# ---------------------------------------------------------------------------

def find_block(text: str, start: int, env: str) -> tuple[int, int]:
    begin_tag = f"\\begin{{{env}}}"
    end_tag = f"\\end{{{env}}}"
    b = text.find(begin_tag, start)
    e = text.find(end_tag, b)
    return b, e + len(end_tag)


def _extract_braced(text: str, open_brace_pos: int) -> tuple[str, int]:
    """Given the index of a '{', return (content, index_just_after_the_matching
    '}'), correctly handling nested braces."""
    depth = 0
    for i in range(open_brace_pos, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[open_brace_pos + 1:i], i + 1
    return text[open_brace_pos + 1:], len(text)


def extract_tag(text: str, tag: str) -> str | None:
    """Brace-balanced extraction of \\tag{...} -- NOT a lookahead-based regex,
    which previously truncated at the first *inner* closing brace whenever a
    nested command (e.g. \\ref{...} or \\textsc{...}) was immediately
    followed by a line-wrap newline in the source .tex (a real bug this
    function used to have, caught by the infinite-loop it triggered
    downstream in parse_inline on the resulting malformed fragment)."""
    m = re.search(r"\\" + tag + r"\{", text)
    if not m:
        return None
    content, _ = _extract_braced(text, m.end() - 1)
    return content.strip()


def resolve_inputs(text: str) -> str:
    def repl(m):
        p = ROOT / (m.group(1) + ".tex")
        return p.read_text(encoding="utf-8") if p.exists() else ""
    return re.sub(r"\\input\{([^}]*)\}", repl, text)


def parse_table_rows(tabular_body: str) -> list[list[str]]:
    """Splits on literal '\\\\' (LaTeX row separator). \\toprule/\\midrule/
    \\bottomrule can appear glued onto the same chunk as real row text (no
    '\\\\' separates a rule from the row before/after it in this project's
    tables), so they are stripped out of each chunk rather than used to
    discard the whole chunk -- discarding by prefix previously ate the
    header row whenever \\toprule and the header shared one chunk."""
    body = resolve_inputs(tabular_body)
    rows = []
    for raw_row in body.split("\\\\"):
        raw_row = re.sub(r"\\(top|mid|bottom)rule", "", raw_row).strip()
        if not raw_row or "&" not in raw_row:
            continue
        protected = raw_row.replace("\\&", "\0AMP\0")  # escaped \& is cell content, not a column separator
        cells = [c.strip().replace("\0AMP\0", "\\&") for c in protected.split("&")]
        rows.append(cells)
    return rows


def add_table(doc, tabular_match_text: str):
    rows = parse_table_rows(tabular_match_text)
    if not rows:
        return
    ncols = max(len(r) for r in rows)
    table = doc.add_table(rows=0, cols=ncols)
    table.style = "Table Grid"
    last = len(rows) - 1
    for ridx, row in enumerate(rows):
        tr = table.add_row()
        cells = tr.cells
        trpr = tr._tr.get_or_add_trPr()
        trpr.append(OxmlElement("w:cantSplit"))  # a row never breaks across pages
        if ridx == 0:
            trpr.append(OxmlElement("w:tblHeader"))  # header repeats if the table ever spans pages
        for cidx in range(ncols):
            text = row[cidx] if cidx < len(row) else ""
            p = cells[cidx].paragraphs[0]
            add_runs(p, parse_inline(text))
            # keep the whole table on one page: every row except the last stays with the next
            p.paragraph_format.keep_with_next = ridx < last
            p.paragraph_format.space_after = Pt(1)
            for run in p.runs:
                run.font.size = Pt(8.5)
                if ridx == 0:
                    run.bold = True
            if ridx == 0:
                shd = OxmlElement("w:shd")
                shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), "D9E2F3")
                cells[cidx]._tc.get_or_add_tcPr().append(shd)
    doc.add_paragraph()


def add_code(doc, code: str):
    """Monospace, lightly shaded block for JSON / equations / terminal output."""
    for line in code.split("\n"):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.left_indent = Inches(0.15)
        run = p.add_run(line if line else " ")
        run.font.name = "Consolas"
        run.font.size = Pt(7.5)
        ppr = p._p.get_or_add_pPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), "F2F2F2")
        ppr.append(shd)
    doc.add_paragraph()


def _all_captions(fig_block: str) -> list[str]:
    """All \\caption{...} contents in document order, brace-balanced (handles
    nested commands inside a caption, e.g. \\texttt{...}, correctly -- unlike
    a single non-greedy regex)."""
    captions = []
    pos = 0
    while True:
        m = re.search(r"\\caption\{", fig_block[pos:])
        if not m:
            break
        start = pos + m.end() - 1
        content, after = _extract_braced(fig_block, start)
        captions.append(content.strip())
        pos = after
    return captions


def add_figure(doc, fig_block: str):
    images = re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]*)\}", fig_block)
    all_captions = _all_captions(fig_block)
    has_subfigures = "\\begin{subfigure}" in fig_block
    if has_subfigures and len(all_captions) > 1:
        subcaptions, outer_caption = all_captions[:-1], all_captions[-1]
    else:
        subcaptions, outer_caption = [], (all_captions[0] if all_captions else None)

    for idx, img_rel in enumerate(images):
        png_path = (ROOT / img_rel).with_suffix(".png")
        if not png_path.exists():
            continue  # no PNG sibling available (e.g. a .pdf with no PDF rendering in this environment)
        try:
            doc.add_picture(str(png_path), width=Inches(6.3 if not has_subfigures else 3.0))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            doc.paragraphs[-1].paragraph_format.keep_with_next = True
        except Exception as exc:  # pragma: no cover - defensive, reported not swallowed
            doc.add_paragraph(f"[image could not be embedded: {img_rel} ({exc})]")
            continue
        if idx < len(subcaptions):
            sp = doc.add_paragraph()
            sp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            add_runs(sp, parse_inline(subcaptions[idx]))
            for run in sp.runs:
                run.font.size = Pt(9)
                run.italic = True
    if outer_caption:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        COUNTERS["figure"] += 1
        run = p.add_run(f"Figure {COUNTERS['figure']}. ")
        run.bold = True
        add_runs(p, parse_inline(outer_caption))
        for run in p.runs:
            run.font.size = Pt(9.5)
    doc.add_paragraph()


def process_section(doc, name: str, raw_text: str):
    text = raw_text

    # Remove \label{...} that directly follows section/subsection (handled by index already)
    i = 0
    n = len(text)
    # We walk the text, dispatching on the next recognized construct.
    pending = text
    pos = 0

    # Matches only the OPENING of each construct -- never captures the
    # heading/paragraph text itself via a non-greedy ".*?" group, which
    # truncates at the first inner "}" whenever the text contains a nested
    # braced command (e.g. "Case Study A (\texttt{S001272})"). The actual
    # content is extracted afterward with brace-balanced _extract_braced.
    pattern = re.compile(
        r"\\section\*?\{"
        r"|\\subsection\*?\{"
        r"|\\begin\{verbatim\}"
        r"|\\paragraph\{"
        r"|\\label\{(?P<label>[^}]*)\}"
        r"|\\begin\{table\}"
        r"|\\begin\{figure\}"
        r"|\\begin\{itemize\}(?P<itemopts>\[[^\]]*\])?"
        r"|\\begin\{enumerate\}(?P<enumopts>\[[^\]]*\])?",
    )

    buf_paragraph = []

    def flush_paragraph():
        text_acc = "".join(buf_paragraph).strip()
        buf_paragraph.clear()
        if text_acc:
            spans = parse_inline(text_acc)
            if any(t.strip() for t, _ in spans):
                p = doc.add_paragraph()
                add_runs(p, spans)

    while pos < len(text):
        m = pattern.search(text, pos)
        if not m:
            buf_paragraph.append(text[pos:])
            break
        buf_paragraph.append(text[pos:m.start()])

        matched_cmd = text[m.start():m.end()]

        if matched_cmd.startswith("\\begin{verbatim}"):
            flush_paragraph()
            end = text.find("\\end{verbatim}", m.end())
            code = text[m.end():end].strip("\n")
            add_code(doc, code)
            pos = end + len("\\end{verbatim}")
        elif matched_cmd.startswith("\\section"):
            flush_paragraph()
            content, after = _extract_braced(text, m.end() - 1)
            h = doc.add_heading(level=1)
            num = HEADING_NUMBERS.pop(0) if HEADING_NUMBERS else ""
            add_runs(h, parse_inline((num + "  " if num else "") + content))
            pos = after
        elif matched_cmd.startswith("\\subsection"):
            flush_paragraph()
            open_brace_pos = m.end() - 1
            content, after = _extract_braced(text, open_brace_pos)
            h = doc.add_heading(level=2)
            num = HEADING_NUMBERS.pop(0) if HEADING_NUMBERS else ""
            add_runs(h, parse_inline((num + "  " if num else "") + content))
            pos = after
        elif matched_cmd.startswith("\\paragraph{"):
            flush_paragraph()
            content, after = _extract_braced(text, m.end() - 1)
            buf_paragraph.append("\\textbf{" + content + "} ")
            pos = after
        elif m.group("label") is not None:
            pos = m.end()  # already indexed globally; drop here
        elif text[m.start():m.start() + 13] == "\\begin{table}":
            flush_paragraph()
            b, e = find_block(text, m.start(), "table")
            block = text[b:e]
            caption = extract_tag(block, "caption")
            COUNTERS["table"] += 1
            if caption:
                p = doc.add_paragraph()
                p.paragraph_format.keep_with_next = True
                p.paragraph_format.space_before = Pt(8)
                run = p.add_run(f"Table {COUNTERS['table']}. ")
                run.bold = True
                add_runs(p, parse_inline(caption))
                for r_ in p.runs:
                    r_.font.size = Pt(9.5)
            tab_start = block.find("\\begin{tabular}{")
            if tab_start != -1:
                _, after_colspec = _extract_braced(block, tab_start + len("\\begin{tabular}") )
                tab_end = block.find("\\end{tabular}", after_colspec)
                if tab_end != -1:
                    add_table(doc, block[after_colspec:tab_end])
            pos = e
        elif text[m.start():m.start() + 14] == "\\begin{figure}":
            flush_paragraph()
            b, e = find_block(text, m.start(), "figure")
            block = text[b:e]
            add_figure(doc, block)
            pos = e
        elif m.group("itemopts") is not None or text[m.start():m.start() + 15] == "\\begin{itemize}":
            flush_paragraph()
            b, e = find_block(text, m.start(), "itemize")
            block = text[b:e]
            items = re.split(r"\\item\s*", block)[1:]
            for it in items:
                it = re.sub(r"\\end\{itemize\}.*", "", it, flags=re.S).strip()
                p = doc.add_paragraph(style="List Bullet")
                add_runs(p, parse_inline(it))
            pos = e
        elif m.group("enumopts") is not None or text[m.start():m.start() + 17] == "\\begin{enumerate}":
            flush_paragraph()
            b, e = find_block(text, m.start(), "enumerate")
            block = text[b:e]
            items = re.split(r"\\item\s*", block)[1:]
            for it in items:
                it = re.sub(r"\\end\{enumerate\}.*", "", it, flags=re.S).strip()
                p = doc.add_paragraph(style="List Number")
                add_runs(p, parse_inline(it))
            pos = e
        else:
            pos = m.end()

    flush_paragraph()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    global LABEL_INDEX, BIB_ENTRIES

    BIB_ENTRIES = parse_bib(BIB_PATH)

    raw_texts = {name: (SECTIONS_DIR / f"{name}.tex").read_text(encoding="utf-8") for name in SECTION_ORDER}
    LABEL_INDEX = build_label_index(raw_texts)

    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(11)

    title = doc.add_heading(level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run(
        "Towards an Explainable Financial Copilot: A Constraint-Aware Architecture, "
        "a Synthetic Household-Finance Benchmark and a Preliminary Baseline Evaluation"
    )
    for sec_ in doc.sections:
        sec_.left_margin = sec_.right_margin = Inches(1)
        sec_.top_margin = sec_.bottom_margin = Inches(1)
        fp = sec_.footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r_ = fp.add_run()
        for kind, txt in (("begin", None), (None, "PAGE"), ("end", None)):
            if kind:
                el = OxmlElement("w:fldChar"); el.set(qn("w:fldCharType"), kind)
            else:
                el = OxmlElement("w:instrText"); el.set(qn("xml:space"), "preserve"); el.text = txt
            r_._r.append(el)
    author_p = doc.add_paragraph()
    author_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    author_p.add_run(
        "Saalini T\nDepartment of Computing Technologies\n"
        "SRM Institute of Science and Technology\nKattankulathur, Tamil Nadu, India"
    )

    status_p = doc.add_paragraph()
    status_run = status_p.add_run(
        "Revised manuscript status: all five configurations are now implemented and "
        "software-tested, but only BASELINE has been run on benchmark scenarios (a "
        "35-scenario pilot). No comparative result exists, and nothing here is validated "
        "as financial advice. Every number in this paper comes from a saved artefact; "
        "analyses added in this revision are labelled post hoc or illustrative. "
        "Section 20 maps each reviewer comment to the change that addresses it, or states "
        "plainly that it remains open."
    )
    status_run.italic = True
    status_run.font.color.rgb = RGBColor(0x55, 0x00, 0x00)

    doc.add_page_break()

    for name in SECTION_ORDER:
        section_text = raw_texts[name]
        if name == "00_abstract":
            doc.add_heading("Abstract", level=1)
            section_text = section_text.replace("\\begin{abstract}", "").replace("\\end{abstract}", "")
        process_section(doc, name, section_text)

    # References
    doc.add_heading("References", level=1)
    for key in sorted(BIB_ENTRIES.keys()):
        p = doc.add_paragraph()
        marker = "" if key in CITED_KEYS else " [not cited in text]"
        p.add_run(f"{bib_display(BIB_ENTRIES[key])}{marker}")

    doc.save(OUT_PATH)
    print(f"wrote {OUT_PATH}")
    print(f"cited keys: {sorted(CITED_KEYS)}")


if __name__ == "__main__":
    main()
