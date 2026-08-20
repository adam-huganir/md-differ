#!/usr/bin/env python3
"""Diff an arbitrary original/rewrite pair, unwrapping scratch copies.

Unlike build_site.py (which scans tickets/<name>/original.md +
rewrite.md), this takes explicit paths, so it works for any file pair,
anywhere in the tree. Used by the coms-diff skill.

Usage: coms_diff.py ORIGINAL REWRITE OUT.html [TITLE]
"""
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import unwrap  # noqa: E402
import prosediff  # noqa: E402


def main():
    original, rewrite, out_path = (Path(p) for p in sys.argv[1:4])
    title = sys.argv[4] if len(sys.argv) > 4 else original.stem

    with tempfile.TemporaryDirectory() as tmp:
        tmp_old = Path(tmp) / original.name
        tmp_new = Path(tmp) / rewrite.name
        shutil.copyfile(original, tmp_old)
        shutil.copyfile(rewrite, tmp_new)
        for path in (tmp_old, tmp_new):
            text = path.read_text(encoding="utf-8")
            path.write_text(unwrap.unwrap(text), encoding="utf-8")

        old = prosediff.read_blocks(str(tmp_old))
        new = prosediff.read_blocks(str(tmp_new))
        pairs, dropped, added = prosediff.align(old, new)
        splits, added = prosediff.find_splits(added, old)
        html = prosediff.render(
            pairs, dropped, added, splits,
            original.name, rewrite.name, title,
        )

    out_path.write_text(html, encoding="utf-8")
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()
