---
name: coms-diff
description: Rewrite a markdown or text file under COMS.md and generate an HTML diff of the rewrite, written next to the input file. Use when the user asks to apply COMS to a file, clean up a document's prose per the style guide, or generate a prose diff for a file they name.
---

# coms-diff

Apply the COMS.md style guide to a file and produce an HTML diff of the
change, in the same directory as the input file.

## Steps

1. Resolve the target file from the argument the user gave. If none was
   given, ask which file to rewrite.
2. Read `COMS.md` at the repo root and read the target file.
3. Rewrite the file's prose to follow every applicable COMS.md rule.
   Keep meaning, structure, headings, code blocks, and any non-prose
   content unchanged. Do not add or remove content beyond what COMS.md
   requires.
4. Write the rewritten text to a new file next to the original, named
   `<stem>.coms<suffix>` (for example `ticket.md` becomes
   `ticket.coms.md`). Do not overwrite the original.
5. Generate the diff:

   ```
   uv run tool/coms_diff.py <original> <rewritten> <stem>.diff.html "<title>"
   ```

   Run this from the repo root, with `<stem>.diff.html` written next to
   the original file. Use the file's base name (no extension) as the
   title unless the user gave one.
6. Report the paths of the rewritten file and the diff file. Do not
   describe the individual edits made; the diff shows them.
