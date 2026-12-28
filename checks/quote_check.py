#!/usr/bin/env python3
"""Quote check: every UI text an AI edit introduces must exist verbatim in the product source.

An agent that proposes "change the step to click \"Download report\"" is claiming that the product shows that
text. This check looks each new quoted text up in the source tree. A text that is not there is reported with the
closest real text, and the edit loses its one-click Apply.
"""
from __future__ import annotations

import difflib
import re
import sys
from pathlib import Path

QUOTE_RE = re.compile(r'"([^"\n]*)"')
STRING_RE = re.compile(r"""(['"`])((?:(?!\1).)*)\1""")
TAG_TEXT_RE = re.compile(r">([^<>{}\n]+)<")
YAML_VALUE_RE = re.compile(r"^\s*[\w.-]+:\s+(.+)$", re.M)
TEXT_SUFFIXES = {".rb", ".py", ".js", ".jsx", ".ts", ".tsx", ".yml", ".yaml", ".json", ".html", ".erb", ".vue"}


def new_quotes(before: str, after: str) -> list[str]:
    """Quoted texts in `after` that `before` does not have. Short labels and placeholders are skipped."""
    old = set(QUOTE_RE.findall(before or ""))
    out = []
    for q in dict.fromkeys(QUOTE_RE.findall(after or "")):
        if q in old or len(q) < 8 or len(q.split()) < 2 or re.search(r"[{\[<]", q):
            continue
        out.append(q)
    return out


def variants(text: str) -> list[str]:
    """The same text with plain and typographic quotes: a test case and the code often differ only there."""
    plain = re.sub("[\u2018\u2019\u02bc]", "'", text).replace("\u00a0", " ")
    return list(dict.fromkeys([text, plain, plain.replace("'", "\u2019"), plain.replace("'", "\\'")]))


def source_strings(roots: list[Path]) -> list[str]:
    out = []
    for root in roots:
        for path in root.rglob("*"):
            if path.is_file() and path.suffix in TEXT_SUFFIXES:
                try:
                    body = path.read_text(errors="ignore")
                except OSError:
                    continue
                out.append(body)
    return out


def ui_texts(bodies: list[str]) -> set[str]:
    """Whole UI texts the source holds: string literals, text between tags, values in locale files.

    The match is on the whole text, not a substring: "Move this meeting to your calendar" is not proven by a
    source that says "Move this meeting to your calendar app".
    """
    out = set()
    for body in bodies:
        out.update(m[1].strip() for m in STRING_RE.findall(body))
        out.update(t.strip() for t in TAG_TEXT_RE.findall(body))
        out.update(t.strip().strip("'\"") for t in YAML_VALUE_RE.findall(body))
    return {t for t in out if len(t) >= 8}


def check(before: str, after: str, roots: list[Path]) -> list[dict]:
    """One record per new quoted text: {'quote', 'found', 'closest'}."""
    units = sorted(ui_texts(source_strings(roots)))
    known = set(units)
    report = []
    for quote in new_quotes(before, after):
        found = any(v.strip() in known for v in variants(quote))
        closest = None if found else next(iter(difflib.get_close_matches(quote, units, n=1, cutoff=0.6)), None)
        report.append({"quote": quote, "found": found, "closest": closest})
    return report


def main(argv=None) -> int:
    argv = argv or sys.argv[1:]
    if len(argv) < 3:
        print("usage: quote_check.py BEFORE_FILE AFTER_FILE SOURCE_DIR [SOURCE_DIR ...]", file=sys.stderr)
        return 2
    report = check(Path(argv[0]).read_text(), Path(argv[1]).read_text(), [Path(p) for p in argv[2:]])
    for r in report:
        mark = "ok " if r["found"] else "NOT FOUND"
        print(f"{mark}  \"{r['quote']}\"" + (f"   closest: \"{r['closest']}\"" if r["closest"] else ""))
    return 0 if all(r["found"] for r in report) else 1


if __name__ == "__main__":
    sys.exit(main())
