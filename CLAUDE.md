# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## COMS.md

@COMS.md

The rules above govern all prose you write in this repository: chat,
summaries, review comments, commit messages, code comments, docstrings,
and documentation. They do not apply to code identifiers, log strings,
or quoted text.

## What this repo is

A prose-aware HTML diff tool for reviewing markdown rewrites (Jira
ticket bodies rewritten under a style guide), plus the ticket content it
has been used to review.

## Commands

Dependencies are managed with `uv`.

```
uv sync                                    # install dependencies
uv add <package>                           # add a dependency, pinned to a min version
uv run tool/unwrap.py FILE [FILE ...]      # unwrap hard-wrapped markdown in place
uv run tool/prosediff.py OLD NEW OUT.html "Title"   # diff two unwrapped files
uv run tool/build_site.py [OUT_DIR]        # build the full Pages site from tickets/ (default: _site)
```

There is no test suite or linter configured.

## Architecture

### Pipeline: unwrap -> align -> inline diff

`prosediff.py` expects unwrapped input (one line per block; see
`unwrap.py`). It runs in three stages:

1. **`read_blocks`** tags each line as `heading`, `text`, or `code`
   (fenced blocks pass through as one block).
2. **`align`** pairs old and new blocks by similarity, not position,
   using `scipy.optimize.linear_sum_assignment` over a
   `rapidfuzz`-based score (`pair_score`). This is what keeps a
   reordered-and-reworded block as one diffed pair instead of a
   delete-plus-unrelated-insert. Headings pair in document order first
   when both sides have the same count, since a renamed section usually
   scores below the match floor. `find_splits` then handles the
   remaining case one-to-one assignment cannot express: one old
   paragraph becoming several new bullets.
3. **`inline`** runs `diff_match_patch` over word tokens (not
   characters), mapping each token to one character so a one-letter
   edit marks the whole word. `regroup` then merges short equalities
   (below `ANCHOR_DEFAULT` real words) into the surrounding change, so
   the diff does not fragment on every shared comma. Tuning this
   threshold is a real quality/granularity tradeoff, documented inline
   at each constant (`MATCH_FLOOR`, `SPLIT_FLOOR`, `MOVE_SLACK`,
   `ANCHOR_DEFAULT`, `ANCHOR_MAX`); read the docstrings there before
   changing them.

The rendered HTML embeds one copy of the diff per anchor-word setting
(0 to `ANCHOR_MAX`) as hidden spans, and a client-side slider toggles
between them. No diff computation happens in the browser.

`mkdiff.py` (in `tool/reference/`) is an earlier, superseded approach
(`difflib.HtmlDiff`, sentence-split, side-by-side, no word-level
alignment). Kept for comparison, not maintained.

### Site build and layout

`tool/build_site.py` scans `tickets/<name>/` for pairs of
`original.md` + `rewrite.md`, runs the same unwrap-then-diff pipeline
against scratch copies (the committed source files are never mutated),
and writes `<name>/diff.html` plus a top-level `index.html` into the
output directory. This is what the GitHub Pages workflow runs.

Only `original.md` and `rewrite.md` are committed per ticket;
`diff.html` is generated and gitignored (`tickets/*/diff.html`).