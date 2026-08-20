#!/usr/bin/env python3
"""Build the GitHub Pages site from tickets/.

For every tickets/<name>/ containing original.md and rewrite.md, unwrap
both into a scratch copy, run prosediff, and write <name>/diff.html into
the output directory. Also writes an index.html linking every ticket.

Usage: build_site.py [OUT_DIR]   (default: _site)
"""
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import unwrap  # noqa: E402
import prosediff  # noqa: E402


def build_ticket(ticket_dir: Path, out_dir: Path):
    original = ticket_dir / "original.md"
    rewrite = ticket_dir / "rewrite.md"
    if not (original.exists() and rewrite.exists()):
        return None

    with tempfile.TemporaryDirectory() as tmp:
        tmp_old = Path(tmp) / "original.md"
        tmp_new = Path(tmp) / "rewrite.md"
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
            "original.md", "rewrite.md", ticket_dir.name,
        )

    ticket_out = out_dir / ticket_dir.name
    ticket_out.mkdir(parents=True, exist_ok=True)
    (ticket_out / "diff.html").write_text(html, encoding="utf-8")
    return ticket_dir.name


def build_index(names, out_dir: Path):
    items = "\n".join(
        f"<li><a href='{n}/diff.html'>{n}</a></li>" for n in sorted(names)
    )
    (out_dir / "index.html").write_text(
        "<!doctype html><meta charset='utf-8'>"
        "<title>md-differ</title>"
        "<body style='font:15px system-ui,sans-serif;margin:40px;'>"
        "<h1>md-differ</h1>"
        f"<ul>{items}</ul></body>",
        encoding="utf-8",
    )


def main():
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "_site"
    out_dir.mkdir(parents=True, exist_ok=True)

    tickets_dir = ROOT / "tickets"
    names = []
    if tickets_dir.exists():
        for ticket_dir in sorted(tickets_dir.iterdir()):
            if not ticket_dir.is_dir():
                continue
            name = build_ticket(ticket_dir, out_dir)
            if name:
                names.append(name)

    build_index(names, out_dir)
    print(f"built {len(names)} ticket diff(s) into {out_dir}")


if __name__ == "__main__":
    main()
