# md-differ

Prose-aware HTML diff for markdown ticket rewrites.

## Layout

- `tool/prosediff.py` — the diff tool. Aligns blocks by similarity
  (not position), diffs each pair at the word level, and renders a
  single self-contained HTML file with an adjustable fragmentation
  slider.
- `tool/unwrap.py` — preprocessing step. Converts hard-wrapped markdown
  to one line per block. Run this on both the original and rewritten
  file before diffing.
- `tool/reference/mkdiff.py` — earlier attempt (difflib.HtmlDiff,
  side-by-side, no wrapping). Superseded by `prosediff.py`, kept for
  reference only.
- `tickets/<name>/` — one directory per ticket being reviewed:
  `original.md`, `rewrite.md`, and the generated `diff.html`.

## Usage

```
python3 tool/unwrap.py tickets/<name>/original.md tickets/<name>/rewrite.md
python3 tool/prosediff.py tickets/<name>/original.md tickets/<name>/rewrite.md tickets/<name>/diff.html "Title"
```

Requires `diff-match-patch`, `rapidfuzz`, `scipy`. Output has no
network calls.