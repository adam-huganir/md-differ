#!/usr/bin/env python3
"""Unwrap hard-wrapped markdown. One line per block, blocks split by blank lines.

Usage: unwrap.py FILE [FILE ...]   (rewrites in place)

A heading, a paragraph and a list item each become one line. Continuation
lines join the item they belong to. Fenced code blocks pass through as is.
"""
import re
import sys

MARKER = re.compile(r"^\s*([*+-]|\d+[.)])\s")


def unwrap(text):
    out, buf, in_code = [], [], False

    def flush():
        if buf:
            out.append(" ".join(buf))
            buf.clear()

    for raw in text.splitlines():
        if raw.lstrip().startswith("```"):
            flush()
            in_code = not in_code
            out.append(raw)
            continue
        if in_code:
            out.append(raw)
            continue
        if not raw.strip():
            flush()
            if out and out[-1] != "":
                out.append("")
            continue
        if raw.startswith("#"):
            flush()
            out.append(raw.strip())
            continue
        if MARKER.match(raw):
            flush()
            buf.append(raw.strip())
            continue
        buf.append(raw.strip())
    flush()
    while out and out[-1] == "":
        out.pop()
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    for path in sys.argv[1:]:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(unwrap(text))
        print(f"unwrapped {path}")
