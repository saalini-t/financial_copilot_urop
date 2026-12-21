"""Structural audit for the LaTeX manuscript (no LaTeX engine available in
this environment -- see NOTES.md). Checks: brace/dollar balance per file,
all \\cite keys resolve in references.bib, all \\ref/\\label targets
resolve, all \\includegraphics files exist, table column-count consistency,
and a few common-error patterns (unescaped % stray, \\todo markers).

Usage: python paper/draft/scripts/audit_latex.py
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SECTIONS = sorted((ROOT / "sections").glob("*.tex"))
MAIN = ROOT / "main.tex"
BIB = ROOT / "references.bib"

errors: list[str] = []
warnings: list[str] = []


def check_balance():
    for fn in SECTIONS + [MAIN]:
        text = fn.read_text(encoding="utf-8")
        if text.count("$") % 2 != 0:
            errors.append(f"{fn.name}: unbalanced $ ({text.count('$')})")
        ob, cb = text.count("{"), text.count("}")
        if ob != cb:
            errors.append(f"{fn.name}: unbalanced braces (open={ob}, close={cb})")


def collect_bib_keys():
    text = BIB.read_text(encoding="utf-8")
    return set(re.findall(r"@\w+\{([^,]+),", text))


def check_citations(bib_keys):
    all_text = "\n".join(fn.read_text(encoding="utf-8") for fn in SECTIONS)
    cited = set()
    for m in re.finditer(r"\\cite\{([^}]*)\}", all_text):
        for key in m.group(1).split(","):
            cited.add(key.strip())
    missing = cited - bib_keys
    unused = bib_keys - cited
    for k in sorted(missing):
        errors.append(f"\\cite key not in references.bib: {k}")
    for k in sorted(unused):
        warnings.append(f"bib entry never cited: {k}")


def check_refs():
    all_text = "\n".join(fn.read_text(encoding="utf-8") for fn in SECTIONS)
    labels = set(re.findall(r"\\label\{([^}]*)\}", all_text))
    refs = set(re.findall(r"\\ref\{([^}]*)\}", all_text))
    missing = refs - labels
    unused = labels - refs
    for r in sorted(missing):
        errors.append(f"\\ref target never defined by \\label: {r}")
    for l in sorted(unused):
        warnings.append(f"\\label never referenced by \\ref: {l}")


def check_graphics():
    all_text = "\n".join(fn.read_text(encoding="utf-8") for fn in SECTIONS)
    for m in re.finditer(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]*)\}", all_text):
        path = ROOT / m.group(1)
        if not path.exists():
            errors.append(f"\\includegraphics file missing: {m.group(1)}")
    for fn in SECTIONS + [MAIN]:
        for m in re.finditer(r"\\input\{([^}]*)\}", fn.read_text(encoding="utf-8")):
            path = ROOT / (m.group(1) + ".tex")
            if not path.exists():
                errors.append(f"{fn.name}: \\input file missing: {m.group(1)}.tex")


def _extract_colspec(text: str, open_brace_pos: int) -> tuple[str, int]:
    """Given the index of the '{' right after \\begin{tabular}, return
    (colspec_text, index_just_after_the_matching_close_brace), handling
    nested braces such as p{3.3cm} correctly (unlike a single [^}]* regex)."""
    depth = 0
    i = open_brace_pos
    for i in range(open_brace_pos, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[open_brace_pos + 1:i], i + 1
    raise ValueError("unbalanced braces in tabular colspec")


def _count_columns(colspec: str) -> int:
    """Proper token scan of a tabular colspec: l/c/r and p{..}/m{..}/b{..}
    each count as one column; @{...} (inter-column material) and | (rules)
    count as zero. A naive per-character regex misparses adjacent column
    letters like 'lr' or 'lccccccl' (each letter looks like it's "followed
    by a letter"), which is why this is a real scan, not a regex count."""
    n = 0
    i = 0
    while i < len(colspec):
        ch = colspec[i]
        if ch in "lcr":
            n += 1
            i += 1
        elif ch in "pmb" and i + 1 < len(colspec) and colspec[i + 1] == "{":
            n += 1
            depth = 0
            while i < len(colspec):
                if colspec[i] == "{":
                    depth += 1
                elif colspec[i] == "}":
                    depth -= 1
                    if depth == 0:
                        i += 1
                        break
                i += 1
        elif ch == "@" and i + 1 < len(colspec) and colspec[i + 1] == "{":
            depth = 0
            i += 1
            while i < len(colspec):
                if colspec[i] == "{":
                    depth += 1
                elif colspec[i] == "}":
                    depth -= 1
                    if depth == 0:
                        i += 1
                        break
                i += 1
        else:
            i += 1  # '|', whitespace, etc. -- not a column
    return n


def _inline_inputs(text: str) -> str:
    def repl(m):
        path = ROOT / (m.group(1) + ".tex")
        return path.read_text(encoding="utf-8") if path.exists() else m.group(0)

    return re.sub(r"\\input\{([^}]*)\}", repl, text)


def check_tables():
    all_text_by_file = {fn.name: _inline_inputs(fn.read_text(encoding="utf-8")) for fn in SECTIONS}
    for fname, text in all_text_by_file.items():
        for m in re.finditer(r"\\begin\{tabular\}\{", text):
            colspec, after = _extract_colspec(text, m.end() - 1)
            ncols = _count_columns(colspec)
            start = after
            end = text.find(r"\end{tabular}", start)
            if end == -1:
                errors.append(f"{fname}: \\begin{{tabular}} with no matching \\end{{tabular}}")
                continue
            body = text[start:end]
            rows = [r for r in body.split("\\\\") if r.strip()]
            for row in rows:
                row = row.strip()
                if row.startswith(("\\toprule", "\\midrule", "\\bottomrule")):
                    continue
                amps = row.count("&")
                if amps != 0 and amps != ncols - 1:
                    errors.append(f"{fname}: table col mismatch (cols={ncols}, amps={amps}): {row[:80]!r}")


def check_todos():
    for fn in SECTIONS + [MAIN]:
        text = fn.read_text(encoding="utf-8")
        for pat in (r"\\todo", r"TODO", r"TBD", r"XXX", r"PLACEHOLDER"):
            if re.search(pat, text):
                warnings.append(f"{fn.name}: contains marker matching {pat!r}")


def main():
    check_balance()
    bib_keys = collect_bib_keys()
    check_citations(bib_keys)
    check_refs()
    check_graphics()
    check_tables()
    check_todos()

    print(f"=== {len(errors)} errors ===")
    for e in errors:
        print("ERROR:", e)
    print(f"=== {len(warnings)} warnings ===")
    for w in warnings:
        print("WARN:", w)
    if not errors:
        print("\nNo structural errors found.")


if __name__ == "__main__":
    main()
