# Agents.md

**Before touching any chapter, read [`memory.html`](memory.html) in full.** It is the single source of truth for this project — containing all conventions, rules, theological positions, editorial decisions, chapter structure patterns, the author's voice and style, rejected approaches, and research citations.

## Quick Reference

- **Title:** *What Is Love? God's Perfect Love*
- **Status:** Final editing (Part 1 through Ch. 16 written). Surgical editing, not drafting.
- **Core Definition:** *"God's Perfect Love is the sacred gift of covenant which binds truth, justice, mercy and sacrifice into life-giving communion."* — word-for-word, no variation. `bin/check_definition.py` checks every chapter (variants, wrong lead, Oxford comma) and runs as the repo's pre-commit hook (`git config core.hooksPath .githooks` once per clone).
- **Scripture:** RSV Second Catholic Edition (RSV-2CE), always (Patrick, 2026-12-07).
- **Length:** No target and no ceiling. A chapter runs as long as its argument requires. Judge it by robustness, proportion to its purpose, and freedom from repetition that adds nothing — never by word count. (See `memory.html` §1, Writing Guidelines.)
- **Chapter files:** `chapters/chapter_##.md`

## Editing Workflow

**Always show proposed edits before applying them, as an inline word-level redline (track-changes style).** Show the affected sentence(s) once, in place, with the removed words struck through (red) and the inserted words shown inline (green) — so the author reads the text as it actually flows, not as separate before/after blocks. Then wait for the author's approval (a short "y" is his usual yes; "n" is no) before writing the change to disk.

- Diff at word/phrase granularity: leave unchanged text plain and mark only what truly changes.
- If your environment can render HTML, render the redline as styled inline HTML (book prose in a serif face so it reads like the page; removed = red strikethrough text, added = green text (colored text only — no background highlighting); a header with the file name and the section/intent of the edit). If it cannot, approximate the same inline redline in whatever markup is available — the rule is inline track-changes, never a horizontally-scrolling code diff and never a separate before/after pair.
- Group related edits together and let the author approve before any file is modified.

