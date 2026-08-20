#!/usr/bin/env python3
"""Self-contained side-by-side HTML diff for unwrapped markdown.

Usage: mkdiff.py OLD NEW OUT.html [TITLE]

Input is expected to be one line per block (see unwrap.py). Each block is
split on sentence boundaries before the diff, so the table aligns on
sentences instead of whole paragraphs. The output does not wrap. Long
lines scroll sideways.
"""
import difflib
import html
import re
import sys

SENTENCE_END = re.compile(r"(?<=[.:?!]) +(?=[A-Z`\"*(])")


def normalize(path):
    out, in_code = [], False
    for line in open(path, encoding="utf-8").read().splitlines():
        if line.lstrip().startswith("```"):
            in_code = not in_code
            out.append(line)
            continue
        if in_code or not line.strip() or line.startswith("#"):
            out.append(line)
            continue
        out.extend(p for p in SENTENCE_END.split(line) if p)
    return out


def main():
    old_path, new_path, out_path = sys.argv[1:4]
    title = sys.argv[4] if len(sys.argv) > 4 else "diff"
    table = difflib.HtmlDiff(wrapcolumn=None).make_table(
        normalize(old_path),
        normalize(new_path),
        fromdesc=html.escape(old_path.split("/")[-1]),
        todesc=html.escape(new_path.split("/")[-1]),
        context=False,
    )
    css = """
    body { font: 14px/1.5 system-ui, sans-serif; margin: 24px; color: #111; }
    h1 { font-size: 16px; font-weight: 600; }
    .scroll { overflow-x: auto; }
    table.diff { font-family: ui-monospace, Menlo, Consolas, monospace;
                 font-size: 12px; border-collapse: collapse; width: auto; }
    table.diff td { padding: 1px 4px; vertical-align: top;
                    white-space: pre; }
    table.diff td.diff_header { white-space: normal; }
    table.diff col.diff_next { width: 0; }
    .diff_header { background: #f0f0f0; color: #888; text-align: right; }
    td.diff_header { width: 32px; }
    .diff_next { display: none; }
    .diff_add { background: #d8f5d8; }
    .diff_chg { background: #fdf3c8; }
    .diff_sub { background: #f9d4d4; }
    """
    open(out_path, "w", encoding="utf-8").write(
        "<!doctype html><meta charset='utf-8'>"
        f"<title>{html.escape(title)}</title><style>{css}</style>"
        f"<h1>{html.escape(title)}</h1><div class='scroll'>{table}</div>"
    )


if __name__ == "__main__":
    main()
