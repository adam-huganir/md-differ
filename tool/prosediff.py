#!/usr/bin/env python3
"""Prose-aware diff for unwrapped markdown.

Usage: prosediff.py OLD NEW OUT.html [TITLE]

Stage 1 aligns blocks by similarity instead of by position, so a block
that moved and was reworded stays one change rather than a delete plus an
unrelated insert. Stage 2 diffs each aligned pair with diff-match-patch
over word tokens, so a one-letter edit marks the whole word. A grey bar
separates a removal from the insertion that replaces it.

Input is one line per block. Run unwrap.py first.

Requires: diff-match-patch, rapidfuzz, scipy.
"""
import html
import re
import sys

from diff_match_patch import diff_match_patch
from rapidfuzz import fuzz
from scipy.optimize import linear_sum_assignment

MATCH_FLOOR = 45.0     # below this score, treat the pair as unrelated
SPLIT_FLOOR = 70.0     # partial-match score that counts as split-out text
MOVE_SLACK = 2         # rank shift allowed before a pair counts as moved
SEMANTIC_CLEANUP = False  # True gives one large chunk per rewritten sentence
ANCHOR_MAX = 6            # highest setting offered by the slider
ANCHOR_DEFAULT = 3        # slider position on load


def read_blocks(path):
    """Return [(index, kind, text)] for each non-empty block."""
    blocks, in_code, code = [], False, []
    for line in open(path, encoding="utf-8").read().splitlines():
        if line.lstrip().startswith("```"):
            code.append(line)
            if in_code:
                blocks.append(("code", "\n".join(code)))
                code = []
            in_code = not in_code
            continue
        if in_code:
            code.append(line)
            continue
        if not line.strip():
            continue
        kind = "heading" if line.startswith("#") else "text"
        blocks.append((kind, line.rstrip()))
    if code:
        blocks.append(("code", "\n".join(code)))
    return [(i, k, t) for i, (k, t) in enumerate(blocks)]


def pair_score(o, n):
    """Similarity of two blocks. 0 when the block kinds differ.

    token_sort_ratio normalizes word order but stays sensitive to length,
    so a short bullet does not score 100 against the long paragraph that
    contains it. token_set_ratio does score that pair 100, which produced
    false pairings.
    """
    if o[1] != n[1]:
        return 0.0
    return max(fuzz.ratio(o[2], n[2]), fuzz.token_sort_ratio(o[2], n[2]))


def align(old, new):
    """Pair blocks by similarity. Returns (pairs, dropped, added).

    Headings are handled first. When both documents hold the same number
    of headings, they pair in order, because a renamed section is still
    the same section and rarely scores above the floor.
    """
    pairs = []
    old_h = [b for b in old if b[1] == "heading"]
    new_h = [b for b in new if b[1] == "heading"]
    if old_h and len(old_h) == len(new_h):
        pairs += [(o, n, pair_score(o, n)) for o, n in zip(old_h, new_h)]
        old = [b for b in old if b[1] != "heading"]
        new = [b for b in new if b[1] != "heading"]

    if not old or not new:
        return pairs, list(old), list(new)

    scores = [
        [pair_score(o, n) for n in new]
        for o in old
    ]
    cost = [[100.0 - s for s in row] for row in scores]
    rows, cols = linear_sum_assignment(cost)

    used_old, used_new = set(), set()
    for r, c in zip(rows, cols):
        if scores[r][c] < MATCH_FLOOR:
            continue
        pairs.append((old[r], new[c], scores[r][c]))
        used_old.add(r)
        used_new.add(c)

    dropped = [o for i, o in enumerate(old) if i not in used_old]
    added = [n for j, n in enumerate(new) if j not in used_new]
    return pairs, dropped, added


def find_splits(added, old):
    """Match each new block against the best window of any old block.

    One old paragraph often becomes several new list items. A one-to-one
    assignment cannot express that, so the leftovers are checked again
    against a substring of every old block.
    """
    splits, leftover = [], []
    for n in added:
        best = None
        for o in old:
            if o[1] != n[1]:
                continue
            al = fuzz.partial_ratio_alignment(n[2], o[2])
            if al is None or al.score < SPLIT_FLOOR:
                continue
            if best is None or al.score > best[1].score:
                best = (o, al)
        if best is None:
            leftover.append(n)
        else:
            o, al = best
            splits.append((o, n, al.score, o[2][al.dest_start:al.dest_end]))
    return splits, leftover


def moved(pairs):
    """Mark pairs whose rank changed between the two documents."""
    by_old = sorted(range(len(pairs)), key=lambda k: pairs[k][0][0])
    by_new = sorted(range(len(pairs)), key=lambda k: pairs[k][1][0])
    rank_old = {k: r for r, k in enumerate(by_old)}
    rank_new = {k: r for r, k in enumerate(by_new)}
    return {k for k in range(len(pairs))
            if abs(rank_old[k] - rank_new[k]) > MOVE_SLACK}


TOKEN = re.compile(r"\w+|[^\w\s]|\s+")
WORD = re.compile(r"\w")


def tokenize(text):
    """Split into words, single punctuation marks and whitespace runs.

    Whitespace is kept as its own token, so joining the tokens rebuilds
    the input exactly.
    """
    return TOKEN.findall(text)


def key(tok):
    """Matching key for a token.

    Case is ignored, so "no" matches "No". Any whitespace run matches any
    other, so a rewrap or a double space is not a change.
    """
    if not tok.strip():
        return " "
    return tok.casefold()


def to_chars(tokens, table, index):
    """Map each token key to one character so diff_main runs on tokens."""
    out = []
    for tok in tokens:
        k = key(tok)
        if k not in table:
            code = index[0]
            index[0] += 1
            if 0xD800 <= index[0] <= 0xDFFF:      # skip the surrogate range
                index[0] = 0xE000
            table[k] = chr(code)
        out.append(table[k])
    return "".join(out)


def regroup(diffs, back, anchor_words):
    """Group each change into one removal plus one insertion.

    Without this pass the diff anchors on every shared comma and space,
    which splits one rewritten sentence into a dozen fragments. An
    equality that holds at least anchor_words real words survives, so a
    shared term such as OpenTelemetry still reads as unchanged.

    Returns [(op, a_count, b_count)] in token counts. op is 0 for an
    equality and None for a replacement region.
    """
    def thin(i):
        op, chunk = diffs[i]
        if op != 0 or i == 0 or i == len(diffs) - 1:
            return False
        if not (diffs[i - 1][0] and diffs[i + 1][0]):
            return False
        return sum(1 for ch in chunk if WORD.search(back[ch])) < anchor_words

    out, i = [], 0
    while i < len(diffs):
        if diffs[i][0] == 0 and not thin(i):
            size = len(diffs[i][1])
            out.append((0, size, size))
            i += 1
            continue
        a_n = b_n = 0
        while i < len(diffs) and (diffs[i][0] != 0 or thin(i)):
            op, chunk = diffs[i]
            if op <= 0:
                a_n += len(chunk)
            if op >= 0:
                b_n += len(chunk)
            i += 1
        out.append((None, a_n, b_n))
    return out


def inline(old_text, new_text, anchor_words=ANCHOR_DEFAULT):
    """Word-level inline diff. A one-letter edit marks the whole word."""
    table, index = {}, [1]
    a_toks, b_toks = tokenize(old_text), tokenize(new_text)
    a = to_chars(a_toks, table, index)
    b = to_chars(b_toks, table, index)
    back = {ch: k for k, ch in table.items()}

    dmp = diff_match_patch()
    diffs = dmp.diff_main(a, b, False)
    if SEMANTIC_CLEANUP:
        dmp.diff_cleanupSemantic(diffs)

    out, i, j = [], 0, 0
    for op, a_n, b_n in regroup(diffs, back, anchor_words):
        if op == 0:
            out.append(html.escape("".join(b_toks[j:j + b_n])))  # right casing
            i += a_n
            j += b_n
            continue
        gone = "".join(a_toks[i:i + a_n])
        came = "".join(b_toks[j:j + b_n])
        i += a_n
        j += b_n

        lead = tail = ""
        if gone[:1].isspace() and came[:1].isspace():
            lead, gone, came = " ", gone.lstrip(), came.lstrip()
        if gone[-1:].isspace() and came[-1:].isspace():
            tail, gone, came = " ", gone.rstrip(), came.rstrip()
        out.append(lead)

        if gone.strip():
            out.append(f"<del>{html.escape(gone)}</del>")
        if gone.strip() and came.strip():
            out.append("<span class='sep'>|</span>")
        if came.strip():
            out.append(f"<ins>{html.escape(came)}</ins>")
        out.append(tail)
    return "".join(out)


def variants(old_text, new_text):
    """One rendering per slider position, so the page can switch live."""
    return "".join(
        f"<span class='var' data-anchor='{n}'>{inline(old_text, new_text, n)}</span>"
        for n in range(ANCHOR_MAX + 1)
    )


CSS = """
body { font: 15px/1.6 system-ui, -apple-system, sans-serif; margin: 24px;
       max-width: 60rem; color: #111; }
h1 { font-size: 17px; font-weight: 600; margin-bottom: 4px; }
.meta { color: #666; font-size: 13px; margin-bottom: 20px; }
.row { border-left: 3px solid #e5e5e5; padding: 6px 0 6px 12px;
       margin: 10px 0; }
.row.changed { border-left-color: #d9a441; }
.row.dropped { border-left-color: #c0392b; }
.row.added { border-left-color: #2e8b57; }
.row.split { border-left-color: #3b7dd8; }
.row.same { border-left-color: #e5e5e5; color: #777; }
.tag { font: 600 11px/1 ui-monospace, Menlo, monospace; color: #666;
       text-transform: uppercase; letter-spacing: .06em;
       display: inline-block; margin-bottom: 4px; }
.body { white-space: pre-wrap; }
.body.code { font: 12px/1.5 ui-monospace, Menlo, Consolas, monospace;
             white-space: pre; overflow-x: auto; }
.heading .body { font-weight: 600; }
del { background: #fbdcdc; text-decoration: line-through;
      text-decoration-color: #b03030; }
ins { background: #d6f2d6; text-decoration: none; }
.sep { display: inline-block; width: 1ch; text-align: center;
       color: #b0b0b0; font-weight: 600; background: #f2f2f2; }
.var { display: none; }
.var.on { display: inline; }
.controls { display: flex; align-items: center; gap: 10px; margin: 0 0 20px;
            padding: 10px 12px; background: #f7f7f7; border-radius: 6px;
            font-size: 13px; color: #333; position: sticky; top: 0;
            z-index: 2; }
.controls input[type=range] { width: 220px; }
.controls .val { font: 600 13px ui-monospace, Menlo, monospace;
                 min-width: 12ch; }
"""


CONTROLS = f"""
<div class='controls'>
  <label for='anchor'>Merge across equalities shorter than</label>
  <input type='range' id='anchor' min='0' max='{ANCHOR_MAX}'
         value='{ANCHOR_DEFAULT}' step='1'>
  <span class='val' id='anchorval'></span>
</div>
"""

SCRIPT = """
<script>
(function () {
  var slider = document.getElementById('anchor');
  var out = document.getElementById('anchorval');
  function apply() {
    var n = slider.value;
    document.querySelectorAll('.var').forEach(function (el) {
      el.classList.toggle('on', el.dataset.anchor === n);
    });
    out.textContent = n === '0' ? '0 words (finest)'
                                : n + (n === '1' ? ' word' : ' words');
  }
  slider.addEventListener('input', apply);
  apply();
})();
</script>
"""


def render(pairs, dropped, added, splits, old_path, new_path, title):
    move_set = moved(pairs)
    rows = []
    for k, (o, n, score) in enumerate(pairs):
        tag = "same" if o[2] == n[2] else "changed"
        shown = fuzz.ratio(o[2], n[2])
        verb = "renamed" if n[1] == "heading" else "changed"
        label = ("unchanged" if tag == "same"
                 else f"{verb}, {shown:.0f}% similar")
        if k in move_set:
            label += f", moved {o[0]} to {n[0]}"
            tag = "changed"
        body = html.escape(n[2]) if tag == "same" else variants(o[2], n[2])
        rows.append((n[0], n[1], tag, label, body))
    for o, n, score, window in splits:
        rows.append((n[0], n[1], "split",
                     f"split out of block {o[0]}, {score:.0f}% of its wording",
                     variants(window, n[2])))
    for o in dropped:
        rows.append((o[0] - 0.5, o[1], "dropped", "removed",
                     f"<del>{html.escape(o[2])}</del>"))
    for n in added:
        rows.append((n[0], n[1], "added", "added",
                     f"<ins>{html.escape(n[2])}</ins>"))
    rows.sort(key=lambda r: r[0])

    counts = {
        "blocks": len(rows),
        "changed": sum(1 for r in rows if r[2] == "changed"),
        "split": len(splits),
        "removed": len(dropped),
        "added": len(added),
        "moved": len(move_set),
    }
    meta = (f"{html.escape(old_path)} to {html.escape(new_path)}. "
            f"{counts['blocks']} blocks, {counts['changed']} changed, "
            f"{counts['split']} split out, {counts['added']} added, "
            f"{counts['removed']} removed, {counts['moved']} moved.")

    parts = [
        "<!doctype html><meta charset='utf-8'>",
        f"<title>{html.escape(title)}</title><style>{CSS}</style>",
        f"<h1>{html.escape(title)}</h1><div class='meta'>{meta}</div>",
        CONTROLS,
    ]
    for _, kind, tag, label, body in rows:
        cls = f"row {tag} {kind}"
        body_cls = "body code" if kind == "code" else "body"
        parts.append(
            f"<div class='{cls}'><div class='tag'>{label}</div>"
            f"<div class='{body_cls}'>{body}</div></div>"
        )
    parts.append(SCRIPT)
    return "".join(parts)


def main():
    old_path, new_path, out_path = sys.argv[1:4]
    title = sys.argv[4] if len(sys.argv) > 4 else "prose diff"
    old, new = read_blocks(old_path), read_blocks(new_path)
    pairs, dropped, added = align(old, new)
    splits, added = find_splits(added, old)
    open(out_path, "w", encoding="utf-8").write(
        render(pairs, dropped, added, splits,
               old_path.split("/")[-1], new_path.split("/")[-1], title)
    )


if __name__ == "__main__":
    main()
