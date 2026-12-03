#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Check that the book's canonical definition is word for word everywhere.

The canonical definition (Patrick, approved; see AGENTS.md and memory.html):

    God's Perfect Love is the sacred gift of covenant which binds truth,
    justice, mercy and sacrifice into life-giving communion.

The check reads every chapter file in the build profile (or the files you
name) and fails (exit 1) on:

  1. VARIANT   - a sentence that is close to the definition but not word for
                 word (for example "that binds", "sacrificial", "life giving",
                 "mercy, and sacrifice", a missing or extra word).
  2. HEAD      - the full statement with a wrong lead, for example
                 "God's perfect love is the sacred gift ..." (the lead must
                 be "God's Perfect Love is", capitals as shown; a colon after
                 "is" is allowed when the sentence leads into the definition).
  3. OXFORD    - the four-pillar list with an Oxford comma anywhere:
                 "truth, justice, mercy, and sacrifice".

Markdown emphasis (* and **), HTML tags, line breaks inside a paragraph and
curly apostrophes are ignored, so a bold or split-line definition still
counts as exact. An "applied" use keeps the exact clause after another
subject ("Marriage is the sacred gift of covenant which binds ...") and is
reported as OK.

Usage:
    bin/check_definition.py              check all chapters, print problems
    bin/check_definition.py -v           also list every exact use
    bin/check_definition.py FILE ...     check only these files
    bin/check_definition.py --staged     check chapter files staged in git
                                         (the pre-commit hook uses this)
    bin/check_definition.py --selftest   run the built-in tests
"""
from __future__ import annotations

import argparse
import difflib
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHAPTERS = ROOT / "chapters"

HEAD = "God's Perfect Love is"
CLAUSE = ("the sacred gift of covenant which binds truth, justice, mercy and "
          "sacrifice into life-giving communion")
DEFINITION = f"{HEAD} {CLAUSE}."

# Ratio of word-level similarity at or above which a passage counts as an
# attempt at the definition. Calibrated on chapters 1-17 (2026-12-03): the
# Ch. 14 "covenant bond that binds ..." restatement scores 0.77; Ch. 17's
# separate Gospel definition ("the sacred gift of the New Covenant in which
# Christ ...") scores 0.72 and is deliberate, so it must stay below the line.
VARIANT_RATIO = 0.75

OXFORD_RE = re.compile(r"\btruth,\s+justice,\s+mercy,\s+and\s+sacrifice\b", re.I)
HEAD_LEAD_RE = re.compile(r"perfect\s+love\s+is\W*$", re.I)
TOKEN_RE = re.compile(r"[\w'’-]+|[,.:;]")


@dataclass
class Finding:
    kind: str      # VARIANT, HEAD, OXFORD, OK, APPLIED
    path: Path
    line: int
    text: str

    def show(self) -> str:
        try:
            rel = self.path.relative_to(ROOT)
        except ValueError:
            rel = self.path
        return f"{self.kind:8} {rel}:{self.line}  {self.text}"


def normalize(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text)
    text = text.replace("’", "'").replace("‘", "'")
    text = text.replace("**", "").replace("*", "")
    text = re.sub(r"(?<!\w)_|_(?!\w)", "", text)
    return re.sub(r"\s+", " ", text).strip()


def paragraphs(source: str):
    """Yield (first_line_number, raw_text) for each blank-line block."""
    block: list[str] = []
    start = 1
    for no, line in enumerate(source.splitlines(), 1):
        if line.strip():
            if not block:
                start = no
            block.append(line)
        elif block:
            yield start, "\n".join(block)
            block = []
    if block:
        yield start, "\n".join(block)


def tokens(text: str) -> list[str]:
    return [t.lower().replace("’", "'") for t in TOKEN_RE.findall(text)]


CLAUSE_TOKENS = tokens(CLAUSE)


def best_window(words: list[str]) -> tuple[float, int, int]:
    """Best similarity of any window of `words` to the clause."""
    n = len(CLAUSE_TOKENS)
    best = (0.0, 0, 0)
    for size in (n - 3, n - 2, n - 1, n, n + 1, n + 2, n + 3):
        if size <= 0:
            continue
        for i in range(0, max(1, len(words) - size + 1)):
            window = words[i:i + size]
            ratio = difflib.SequenceMatcher(None, CLAUSE_TOKENS, window,
                                            autojunk=False).ratio()
            if ratio > best[0]:
                best = (ratio, i, i + size)
    return best


def snippet(text: str, at: int, width: int = 110) -> str:
    lo = max(0, at - 20)
    out = text[lo:lo + width]
    return ("..." if lo else "") + out + ("..." if lo + width < len(text) else "")


def check_text(path: Path, source: str) -> list[Finding]:
    found: list[Finding] = []
    for line, raw in paragraphs(source):
        text = normalize(raw)
        low = text.lower()
        # 3. Oxford comma in the pillar list.
        for m in OXFORD_RE.finditer(text):
            found.append(Finding("OXFORD", path, line, snippet(text, m.start())))
        # Exact clause uses; check the lead of each.
        rest = text
        for m in re.finditer(re.escape(CLAUSE), text, re.I):
            exact_case = text[m.start():m.end()] == CLAUSE or \
                text[m.start():m.end()] == "T" + CLAUSE[1:]
            before = text[:m.start()]
            if not exact_case:
                found.append(Finding("VARIANT", path, line,
                                     "capital letters differ: " + snippet(text, m.start())))
            elif HEAD_LEAD_RE.search(before):
                if before.endswith(HEAD + " ") or before.endswith(HEAD + ": "):
                    found.append(Finding("OK", path, line, snippet(text, m.start() - len(HEAD) - 1)))
                else:
                    lead = before[-40:].strip()
                    found.append(Finding("HEAD", path, line,
                                         f"lead must be \"{HEAD}\": ...{lead} {CLAUSE[:30]}..."))
            else:
                found.append(Finding("APPLIED", path, line, snippet(text, m.start())))
            rest = rest[:m.start()] + " " * (m.end() - m.start()) + rest[m.end():]
        # 1. Near variants in what is left once exact uses are masked.
        if "gift of covenant" not in rest.lower() and "binds" not in rest.lower() \
                and "life-giving communion" not in rest.lower():
            continue
        words = tokens(rest)
        ratio, i, j = best_window(words)
        if ratio >= VARIANT_RATIO:
            phrase = " ".join(words[i:j])
            found.append(Finding("VARIANT", path, line,
                                 f"({ratio:.2f}) {phrase}"))
    return found


def chapter_files() -> list[Path]:
    profile = ROOT / "build" / "book-profile-default.yaml"
    names: list[str] = []
    inside = False
    for raw in profile.read_text().splitlines():
        if raw.startswith("chapters:"):
            inside = True
            continue
        if inside:
            m = re.match(r"\s+-\s+(\S+\.md)", raw)
            if m:
                names.append(m.group(1))
            elif raw.strip() and not raw.startswith(" "):
                break
    return [CHAPTERS / n for n in names]


def staged_files() -> list[tuple[Path, str]]:
    """Staged chapter files with their staged (index) text, not the work tree."""
    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                              text=True, check=True).stdout
    top = Path(git("rev-parse", "--show-toplevel").strip())
    out = []
    for name in git("diff", "--cached", "--name-only", "--diff-filter=ACM").splitlines():
        f = top / name
        if f.parent == CHAPTERS and f.suffix == ".md":
            out.append((f, git("show", f":{name}")))
    return out


def selftest() -> int:
    cases = [
        (DEFINITION, ["OK"]),
        ("**God's Perfect Love is the sacred gift of covenant**\n*which binds truth, "
         "justice, mercy and sacrifice*\n*into life-giving communion*", ["OK"]),
        ("<strong>God’s Perfect Love is the sacred gift of covenant which binds truth, "
         "justice, mercy and sacrifice into life-giving communion.</strong>", ["OK"]),
        ("Marriage is the sacred gift of covenant which binds truth, justice, mercy and "
         "sacrifice into life-giving communion.", ["APPLIED"]),
        ("God's Perfect Love is the sacred gift of covenant which binds truth, justice, "
         "mercy, and sacrifice into life-giving communion.", ["OXFORD", "VARIANT"]),
        ("God's Perfect Love is the sacred gift of covenant that binds truth, justice, "
         "mercy and sacrifice into life-giving communion.", ["VARIANT"]),
        ("God's Perfect Love is the sacred gift of covenant which binds truth, justice, "
         "mercy and sacrificial love into life giving communion.", ["VARIANT"]),
        ("what God's perfect love is: the sacred gift of covenant which binds truth, "
         "justice, mercy and sacrifice into life-giving communion.", ["HEAD"]),
        ("what God's Perfect Love is: the sacred gift of covenant which binds truth, "
         "justice, mercy and sacrifice into life-giving communion.", ["OK"]),
        ("God's perfect love is the sacred gift of covenant which binds truth, "
         "justice, mercy and sacrifice into life-giving communion.", ["HEAD"]),
        ("every sin refuses truth, justice, mercy, *and* sacrifice all at once", ["OXFORD"]),
        ("Love binds together all the elements of authentic relationship.", []),
        ("Both deny truth, violate justice, pervert mercy, and sacrifice children.", []),
        ("# Gift of Covenant: Love's Willing Submission", []),
    ]
    bad = 0
    for text, want in cases:
        got = sorted(f.kind for f in check_text(Path("test.md"), text))
        if got != sorted(want):
            bad += 1
            print(f"FAIL want {sorted(want)} got {got}: {text[:70]}")
    print(f"selftest: {len(cases) - bad}/{len(cases)} passed")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split("\n\n", 1)[1])
    ap.add_argument("files", nargs="*", type=Path, help="Markdown files (default: all chapters)")
    ap.add_argument("-v", "--verbose", action="store_true", help="also list exact uses")
    ap.add_argument("--staged", action="store_true", help="check staged chapter files only")
    ap.add_argument("--selftest", action="store_true", help="run the built-in tests")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if args.staged:
        files = staged_files()
    else:
        files = [(f, f.read_text(encoding="utf-8"))
                 for f in ([f.resolve() for f in args.files] or chapter_files())]
    findings: list[Finding] = []
    for f, text in files:
        findings += check_text(f, text)
    problems = [f for f in findings if f.kind in ("VARIANT", "HEAD", "OXFORD")]
    for f in findings:
        if args.verbose or f in problems:
            print(f.show())
    ok = len(findings) - len(problems)
    print(f"definition check: {len(files)} files, {ok} exact uses, {len(problems)} problems")
    if problems:
        print(f"The definition must read, word for word:\n  {DEFINITION}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
