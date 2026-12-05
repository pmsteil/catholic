#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Scripture audit for the book: verse count, adapted quotes, bad references.

Open items 26 and 28 (memory/open-items.md). Works with NO RSV text at all.
The RSV is copyrighted; never download one. The only Bible data this tool
uses is a versification index built from two public-domain texts:

  KJVA  King James Version with Apocrypha (1611/1769; English, Hebrew-order
        numbering, which the RSV follows), used first.
  DRC   Douay-Rheims Challoner (1752), used when a reference does not exist
        in KJVA numbering, ONLY for the deuterocanonical parts (Esther 11-16,
        Daniel 13-14, Tobit, Sirach...); a DRC-only Psalm or Malachi verse is
        a bad reference, since DRC numbering is not RSV numbering.

bin/data/versification.json keeps only numbers: the verse count of each
chapter, and for KJVA the word count of each verse. bin/data/pd-words.json.gz
keeps the public-domain KJVA and DRC verse texts, used only to judge whether
an unquoted key-verse line reproduces a verse and which verses of a range it
uses (RSV wording is a revision in the KJV line, so shared words are a fair
sign). Rebuild both with `index`.

Commands

  index            Fetch KJVA and DRC (scrollmapper/bible_databases, public
                   domain) and write bin/data/versification.json.
  scan [FILES]     Read the chapters in the build profile (or FILES) and print:
                     1. the de-duplicated count of QUOTED verses (the RSV
                        gratis limit is 500): a verse counts once, however
                        often it is quoted, and a partly quoted verse counts
                        as one; a cited range counts every verse in it, so the
                        count is an upper bound (a lower estimate counts only
                        the range verses that hold the quoted words); the
                        worst case adds key-verse lines and possible quotes
                        (a 'cf.' citation or words between quote and citation
                        when a nearby quote matches the cited verses);
                     2. adapted-quote flags (see below);
                     3. bad references (verse or chapter that does not exist,
                        reversed range, unknown book) in ANY citation.
                   --json PATH    write every finding as JSON
                   --md PATH      write a Markdown report (Patrick's check list)
                   --refs PATH    drift report against PATH (the old
                                  scripture-references.md), then regenerate
                                  PATH as script output (the audit trail)

What counts as a quotation: text in double quotes followed by its citation
("..." (John 3:16), "..." — John 3:16, a blockquote epigraph with a
"— Ref" line), or a citation followed by a quote (John 3:16: "..."). A
citation after "cf." or "see", or with no quote next to it, is a
cross-reference and is not counted. Unquoted key-verse list lines
("- **Luke 6:36:** Be merciful ...") are counted separately as "may
reproduce wording", so the worst case is visible.

Adapted-quote flags (strong ones go to Patrick's check list):

  ELLIPSIS   "..." or "…" inside the quote (something was left out).
  BRACKET    [ ] inside the quote (an editorial insertion).
  COMPOSITE  one quote with a cut, cited to more than one place (stitched).
  SHORT      a range of 2+ verses but far fewer words than those verses have
             in KJVA (the quote is likely shortened).
  LONG       more words than the cited verses have in KJVA (wrong reference
             or added words).
  weak, JSON only: FRAGMENT (starts lowercase or has no end punctuation; a
             partial verse, which is normal), COMPOSITE without a cut (the
             same words in two places, e.g. "God is love", 1 John 4:8, 16),
             LOWMATCH (few words shared with KJVA/DRC; RSV often differs).
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import sys
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHAPTERS = ROOT / "chapters"
INDEX = Path(__file__).resolve().parent / "data" / "versification.json"
WORDS = Path(__file__).resolve().parent / "data" / "pd-words.json.gz"
SOURCE_URL = "https://raw.githubusercontent.com/scrollmapper/bible_databases/master/formats/json/{}.json"

# canonical book name -> names used by the source files
BOOKS = [
    "Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy", "Joshua", "Judges", "Ruth",
    "1 Samuel", "2 Samuel", "1 Kings", "2 Kings", "1 Chronicles", "2 Chronicles", "Ezra",
    "Nehemiah", "Tobit", "Judith", "Esther", "1 Maccabees", "2 Maccabees", "Job", "Psalms",
    "Proverbs", "Ecclesiastes", "Song of Songs", "Wisdom", "Sirach", "Isaiah", "Jeremiah",
    "Lamentations", "Baruch", "Ezekiel", "Daniel", "Hosea", "Joel", "Amos", "Obadiah", "Jonah",
    "Micah", "Nahum", "Habakkuk", "Zephaniah", "Haggai", "Zechariah", "Malachi",
    "Matthew", "Mark", "Luke", "John", "Acts", "Romans", "1 Corinthians", "2 Corinthians",
    "Galatians", "Ephesians", "Philippians", "Colossians", "1 Thessalonians", "2 Thessalonians",
    "1 Timothy", "2 Timothy", "Titus", "Philemon", "Hebrews", "James", "1 Peter", "2 Peter",
    "1 John", "2 John", "3 John", "Jude", "Revelation",
]
SOURCE_NAMES = {"Song of Solomon": "Song of Songs", "Revelation of John": "Revelation"}

# names and abbreviations in the manuscript -> canonical (without the 1/2/3 prefix)
ALIASES = {
    "Gen": "Genesis", "Ex": "Exodus", "Exod": "Exodus", "Lev": "Leviticus", "Num": "Numbers",
    "Deut": "Deuteronomy", "Josh": "Joshua", "Judg": "Judges", "Sam": "Samuel", "Kgs": "Kings",
    "Chron": "Chronicles", "Neh": "Nehemiah", "Tob": "Tobit", "Jdt": "Judith", "Esth": "Esther",
    "Macc": "Maccabees", "Ps": "Psalms", "Psalm": "Psalms", "Prov": "Proverbs",
    "Eccl": "Ecclesiastes", "Qoheleth": "Ecclesiastes", "Song": "Song of Songs",
    "Song of Solomon": "Song of Songs", "Wis": "Wisdom", "Sir": "Sirach",
    "Ecclesiasticus": "Sirach", "Isa": "Isaiah", "Is": "Isaiah", "Jer": "Jeremiah",
    "Lam": "Lamentations", "Bar": "Baruch", "Ezek": "Ezekiel", "Dan": "Daniel", "Hos": "Hosea",
    "Obad": "Obadiah", "Jon": "Jonah", "Mic": "Micah", "Nah": "Nahum", "Hab": "Habakkuk",
    "Zeph": "Zephaniah", "Hag": "Haggai", "Zech": "Zechariah", "Mal": "Malachi",
    "Matt": "Matthew", "Mt": "Matthew", "Mk": "Mark", "Lk": "Luke", "Jn": "John",
    "Rom": "Romans", "Cor": "Corinthians", "Gal": "Galatians", "Eph": "Ephesians",
    "Phil": "Philippians", "Col": "Colossians", "Thess": "Thessalonians", "Tim": "Timothy",
    "Tit": "Titus", "Philem": "Philemon", "Heb": "Hebrews", "Jas": "James", "Pet": "Peter",
    "Rev": "Revelation", "Apoc": "Revelation",
}
NUMBERED = {"Samuel", "Kings", "Chronicles", "Maccabees", "Corinthians", "Thessalonians",
            "Timothy", "Peter", "John"}

_names = {b.split(" ", 1)[1] if b[0].isdigit() else b for b in BOOKS} | set(ALIASES)
_NAME_RE = "|".join(sorted((re.escape(n) for n in _names), key=len, reverse=True))
BOOK_RE = rf"(?:(?:[1-3]|I{{1,3}})\s?)?(?:{_NAME_RE})\.?"
VERSES = r"\d+:\d+[a-c]?(?:\s*[–—-]\s*\d+(?::\d+)?[a-c]?)?(?:\s*,\s*\d+(?:\s*[–-]\s*\d+)?(?!\d|:\d|\s+[A-Z]))*"
CITE_RE = re.compile(rf"\b({BOOK_RE})\s+({VERSES}(?:\s*;\s*(?:{BOOK_RE}\s+)?{VERSES})*)")
# DRC is used only where RSV-CE follows the Vulgate parts that KJVA lacks or numbers apart
DRC_FALLBACK = {"Tobit", "Judith", "Esther", "1 Maccabees", "2 Maccabees", "Wisdom", "Sirach",
                "Baruch", "Daniel"}
POSSIBLE_MATCH = 0.6  # an unpaired quote near a citation at or above this share: possible quote
LOW_MATCH = 0.5      # quote below this share of words found in the verses: flag
KEYVERSE_MATCH = 0.6  # key-verse line at or above this share: it reproduces wording
WORD_RE = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)?")


# ---------------------------------------------------------------- references

@dataclass
class Span:
    book: str           # canonical name, or the raw name if unknown
    ch: int
    v1: int
    ch2: int
    v2: int
    text: str           # how the manuscript wrote this piece

    def label(self) -> str:
        if (self.ch, self.v1) == (self.ch2, self.v2):
            return f"{self.book} {self.ch}:{self.v1}"
        if self.ch == self.ch2:
            return f"{self.book} {self.ch}:{self.v1}-{self.v2}"
        return f"{self.book} {self.ch}:{self.v1}-{self.ch2}:{self.v2}"


def canon_book(raw: str) -> str | None:
    """'1 Cor.' -> '1 Corinthians', 'Psalm' -> 'Psalms', 'II Tim' -> '2 Timothy'."""
    raw = raw.strip().rstrip(".")
    m = re.match(r"^((?:[1-3]|I{1,3}))\s?(.+)$", raw)
    num, name = (m.group(1), m.group(2)) if m else (None, raw)
    if num:
        num = {"I": "1", "II": "2", "III": "3"}.get(num, num)
    name = ALIASES.get(name, name)
    full = f"{num} {name}" if num else name
    if full in BOOKS:
        return full
    if not num and name in NUMBERED and name != "John":
        return None
    return None


def parse_citation(book_raw: str, rest: str) -> list[Span]:
    """Parse 'John' + '1:1, 14; 3:16-18; 1 John 4:8' into spans."""
    spans: list[Span] = []
    book = canon_book(book_raw) or book_raw.strip().rstrip(".")
    for piece in re.split(r"\s*;\s*", rest):
        m = re.match(rf"^({BOOK_RE})\s+(.*)$", piece)
        if m:
            book = canon_book(m.group(1)) or m.group(1).strip().rstrip(".")
            piece = m.group(2)
        ch = None
        for part in re.split(r"\s*,\s*", piece):
            part = re.sub(r"(\d)[a-c]\b", r"\1", part)
            m = re.match(r"^(\d+):(\d+)(?:\s*[–—-]\s*(?:(\d+):)?(\d+))?$", part)
            if m:
                ch = int(m.group(1))
                v1 = int(m.group(2))
                ch2 = int(m.group(3)) if m.group(3) else ch
                v2 = int(m.group(4)) if m.group(4) else v1
                spans.append(Span(book, ch, v1, ch2, v2, f"{book} {part}"))
                continue
            m = re.match(r"^(\d+)(?:\s*[–-]\s*(\d+))?$", part)
            if m and ch is not None:
                v1 = int(m.group(1))
                v2 = int(m.group(2)) if m.group(2) else v1
                spans.append(Span(book, ch, v1, ch, v2, f"{book} {ch}:{part}"))
    return spans


STOP = set("""a an and are as at be been but by for from had has have he her him his i if in
into is it its me my no not of on or our shall she so that the their them then there these they
this to unto us was we were what when which who whom will with ye you your yours thee thou thy
thine hath doth art o oh also all let do did""".split())


def content_words(text: str) -> set[str]:
    """Lowercase content words with a light stem, so 'merciful'/'mercies' and
    'loveth'/'loves' meet; archaic pronouns and small words are dropped."""
    out = set()
    for w in WORD_RE.findall(text.lower().replace("’", "'")):
        w = w.split("'")[0]
        if w in STOP or len(w) < 3:
            continue
        for suf in ("eth", "est", "ing", "ed", "es", "s"):
            if w.endswith(suf) and len(w) - len(suf) >= 3:
                w = w[: -len(suf)]
                break
        out.add(w)
    return out


class Index:
    def __init__(self, data: dict, words: dict | None = None):
        self.data = data
        self.words_data = words

    @classmethod
    def load(cls, path: Path = INDEX, words: Path = WORDS) -> "Index":
        if not path.exists():
            sys.exit(f"no index at {path}: run `scripture_audit.py index` first")
        w = json.loads(gzip.decompress(words.read_bytes())) if words.exists() else None
        return cls(json.loads(path.read_text()), w)

    def verse_words(self, verse: tuple[str, int, int]) -> set[str]:
        book, ch, v = verse
        out: set[str] = set()
        for src in ("KJVA", "DRC"):
            try:
                out |= content_words(self.words_data[src][book][ch - 1][v - 1])
            except (KeyError, IndexError, TypeError):
                pass
        return out

    def cover(self, quote: str, verses: list[tuple[str, int, int]]) -> list[tuple[str, int, int]]:
        """The few verses of a range whose public-domain wording covers the
        quote's words (greedy): a one-line summary of a 20-verse passage
        reproduces one or two verses, not twenty."""
        if not self.words_data:
            return list(verses)
        left = content_words(quote)
        pools = {v: self.verse_words(v) for v in verses}
        chosen: list[tuple[str, int, int]] = []
        while left:
            best = max(verses, key=lambda v: len(pools[v] & left), default=None)
            gain = len(pools[best] & left) if best else 0
            if gain < (1 if not chosen else 2):
                break
            chosen.append(best)
            left -= pools[best]
        return chosen

    def match(self, quote: str, verses: list[tuple[str, int, int]]) -> float | None:
        """Share of the quote's content words that occur in the public-domain
        KJVA or DRC text of the cited verses (RSV is a revision in the same
        line, so a true quotation scores high, a paraphrase or a wrong
        reference scores low). None when there is too little to judge."""
        if not self.words_data or not verses:
            return None
        q = content_words(quote)
        if len(q) < 3:
            return None
        pool: set[str] = set()
        for v in verses:
            pool |= self.verse_words(v)
        return round(len(q & pool) / len(q), 2)

    def counts(self, src: str, book: str) -> list[int] | None:
        return self.data["sources"][src]["verses"].get(book)

    def check(self, s: Span) -> tuple[str | None, str | None]:
        """Return (source that holds the span, problem). KJVA first, then DRC."""
        if s.book not in BOOKS:
            return None, f"unknown book '{s.book}'"
        if (s.ch2, s.v2) < (s.ch, s.v1):
            return None, "range runs backwards"
        problems = []
        for src in ("KJVA", "DRC"):
            if src == "DRC" and s.book not in DRC_FALLBACK:
                break                      # DRC numbering (Psalms, Malachi...) is not RSV numbering
            counts = self.counts(src, s.book)
            if not counts:
                problems.append(f"{src}: book not in index")
                continue
            bad = None
            for ch, v in ((s.ch, s.v1), (s.ch2, s.v2)):
                if ch < 1 or ch > len(counts):
                    bad = f"{src}: {s.book} has {len(counts)} chapters"
                    break
                if v < 1 or v > counts[ch - 1]:
                    bad = f"{src}: {s.book} {ch} has {counts[ch - 1]} verses"
                    break
            if not bad:
                return src, None
            problems.append(bad)
        return None, "; ".join(problems)

    def verses(self, s: Span, src: str) -> list[tuple[str, int, int]]:
        counts = self.counts(src, s.book) or []
        out = []
        for ch in range(s.ch, s.ch2 + 1):
            first = s.v1 if ch == s.ch else 1
            last = s.v2 if ch == s.ch2 else counts[ch - 1]
            out += [(s.book, ch, v) for v in range(first, last + 1)]
        return out

    def words(self, verses: list[tuple[str, int, int]]) -> int | None:
        wc = self.data["sources"]["KJVA"]["words"]
        total = 0
        for book, ch, v in verses:
            try:
                total += wc[book][ch - 1][v - 1]
            except (KeyError, IndexError):
                return None
        return total


# ---------------------------------------------------------------- manuscript

@dataclass
class Cite:
    file: str
    line: int
    spans: list[Span]
    raw: str
    kind: str = "cross"          # quoted | keyverse | cross
    quote: str = ""
    flags: list[str] = field(default_factory=list)
    weak: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    verses: list[tuple[str, int, int]] = field(default_factory=list)
    kjv_words: int | None = None
    match: float | None = None   # share of the quote's content words found in KJVA/DRC
    reproduced: list[tuple[str, int, int]] = field(default_factory=list)  # key-verse lines
    core: list[tuple[str, int, int]] = field(default_factory=list)  # verses that hold the quoted words
    possible: list[tuple[str, int, int]] = field(default_factory=list)  # cross-ref that may reproduce text
    possible_quote: str = ""


def normalize(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("\\hfill", " ").replace("\\small", " ")
    text = text.replace("**", "").replace("*", "")
    text = text.replace("“", '"').replace("”", '"').replace("&quot;", '"')
    return text


def paragraphs(raw: str) -> list[tuple[int, str]]:
    """(first line number, normalized text). A blockquote div is one paragraph."""
    lines = raw.splitlines()
    out: list[tuple[int, str]] = []
    buf: list[str] = []
    start = 1
    in_div = False
    for i, line in enumerate(lines, 1):
        if re.match(r'\s*<div class="blockquote"', line):
            if buf:
                out.append((start, " ".join(buf)))
            buf, start, in_div = [], i, True
            continue
        if in_div:
            if line.strip().startswith("</div>"):
                out.append((start, " ".join(buf)))
                buf, in_div = [], False
                start = i + 1
            elif line.strip():
                buf.append(line.strip())
            continue
        if not line.strip() or re.match(r"\s*([-*+]|\d+\.)\s", line) or line.startswith("#"):
            if buf:
                out.append((start, " ".join(buf)))
            buf, start = [], i
            if line.strip():
                out.append((i, line.strip()))
                start = i + 1
            continue
        if not buf:
            start = i
        buf.append(line.strip())
    if buf:
        out.append((start, " ".join(buf)))
    return [(n, normalize(t)) for n, t in out]


def quote_before(text: str, pos: int) -> str | None:
    """The quotation that ends right before a citation at pos, if any."""
    head = text[:pos]
    m = re.search(r'"[\s,.;:!?)\]]*(?:\(|[—–-]{1,2})?\s*$', head)
    if not m:
        return None
    close = m.start()
    if quote_role(text, close) != "close":
        return None
    depth = 0                      # walk back, so nested "..." inside the quote are skipped
    for i in range(close, -1, -1):
        if text[i] != '"':
            continue
        if quote_role(text, i) == "close":
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                return head[i + 1:close]
    return None


def quote_role(text: str, i: int) -> str:
    """A straight double quote opens when a word follows it and space or an
    opening mark comes before it; otherwise it closes."""
    nxt = text[i + 1:i + 2]
    prev = text[i - 1:i] if i else ""
    if not nxt or nxt.isspace() or nxt in ",.;:!?)]—–":
        return "close"
    if not prev or prev.isspace() or prev in "([{—–-'‘/":
        return "open"
    return "close"


def quote_after(text: str, end: int) -> str | None:
    """Key-verse style: 'John 3:16: "..."' or 'John 3:16 — "..."'."""
    tail = text[end:]
    m = re.match(r'\s*\)?\s*(?:[:—–-]{1,2}|\()\s*"([^"]{6,})"', tail)
    if m:
        return m.group(1)
    return None


def quote_after_leadin(text: str, end: int) -> str | None:
    """'Psalm 85:10-12 finds its fulfillment: "..."': a short clause between
    the citation and the quote. The caller keeps it only if its words match
    the cited verses, so a quote of something else is not taken."""
    m = re.match(r'[^".!?;()]{1,60}?[:,]\s*"([^"]{6,})"', text[end:])
    return m.group(1) if m else None


def quotes_in(text: str) -> list[str]:
    """Every double-quoted span in a paragraph (for possible-quote checks)."""
    return [m.group(1) for m in re.finditer(r'"([^"]{6,})"', text)]


def is_cross(text: str, pos: int) -> bool:
    """Citation introduced by cf./see/read/compare (inside its parenthesis or just before)."""
    before = text[max(0, pos - 40):pos]
    paren = before.rfind("(")
    if paren >= 0 and ")" not in before[paren:]:
        before = before[paren + 1:]
    return bool(re.search(r"(?i)\b(cf|see|compare|read|also|e\.g)\.?,?\s*(?:[^()\"]*;\s*)?$", before))


def scan_file(path: Path, index: Index) -> list[Cite]:
    raw = path.read_text(encoding="utf-8")
    cites: list[Cite] = []
    for line_no, text in paragraphs(raw):
        groups: list[tuple[int, int, list[Span], str]] = []
        for m in CITE_RE.finditer(text):
            spans = parse_citation(m.group(1), m.group(2))
            if spans:
                groups.append((m.start(), m.end(), spans, m.group(0)))
        # citations in one parenthesis belong together: "(Isaiah 53:4-5; 1 Peter 2:24)"
        merged: list[tuple[int, int, list[Span], str]] = []
        for g in groups:
            if merged:
                p = merged[-1]
                between = text[p[1]:g[0]]
                if re.fullmatch(r"\s*[;,]\s*(?:and\s+)?", between) and not is_cross(text, g[0]):
                    merged[-1] = (p[0], g[1], p[2] + g[2], text[p[0]:g[1]])
                    continue
            merged.append(g)
        for start, end, spans, raw_ref in merged:
            c = Cite(path.name, line_no, spans, raw_ref)
            for s in spans:
                src, problem = index.check(s)
                if problem:
                    c.problems.append(f"{s.label()}: {problem}")
                else:
                    c.verses += index.verses(s, src)
            cross = is_cross(text, start)
            q = None if cross else (quote_before(text, start) or quote_after(text, end))
            if q is None and not cross and c.verses:
                lead = quote_after_leadin(text, end)
                if lead and (index.match(lead, c.verses) or 0) >= LOW_MATCH:
                    q = lead
            if q is not None:
                c.kind, c.quote = "quoted", q.strip()
            elif re.match(r"\s*[-+]\s+$", text[:start]):
                c.kind = "keyverse"            # '- **Luke 6:36:** Be merciful ...'
                c.quote = text[end:].lstrip(":—–- ").strip()
                c.match = index.match(c.quote, c.verses)
                c.reproduced = keyverse_reproduced(c, index)
            if c.kind == "quoted":
                flag(c, index)
                core = index.cover(c.quote, c.verses) if len(c.verses) > 1 else []
                c.core = core or list(c.verses)
            elif c.kind == "cross" and c.verses and not c.problems:
                possible_quote(c, text, index)
            cites.append(c)
    return cites


def possible_quote(c: Cite, text: str, index: Index) -> None:
    """A cross-reference ('cf.', or words between quote and citation) whose
    paragraph holds a quote that matches the cited verses: it may reproduce
    text, so it goes into the worst case, never silently dropped."""
    for q in quotes_in(text):
        if len(content_words(q)) < 3:
            continue
        m = index.match(q, c.verses)
        if m is not None and m >= POSSIBLE_MATCH:
            c.possible = index.cover(q, c.verses) or list(c.verses)
            c.possible_quote = q.strip()
            return


def keyverse_reproduced(c: Cite, index: Index) -> list[tuple[str, int, int]]:
    """Verses an unquoted key-verse line may reproduce (worst case for the count).
    A short line of 1-2 content words on a 1-2 verse reference counts in full;
    a longer line counts when most of its words are in the verses, and then
    only the verses that hold those words."""
    if c.problems or not c.verses:
        return []
    if len(content_words(c.quote)) < 3:
        return list(c.verses) if len(c.verses) <= 2 else []
    m = c.match if c.match is not None else index.match(c.quote, c.verses)
    if m is None or m < KEYVERSE_MATCH:
        return []
    return index.cover(c.quote, c.verses)


def flag(c: Cite, index: Index) -> None:
    q = c.quote
    if "..." in q or "…" in q or ". . ." in q:
        c.flags.append("ELLIPSIS")
    if "[" in q:
        c.flags.append("BRACKET")
    places = {(s.book, s.ch, s.v1, s.ch2, s.v2) for s in c.spans}
    if len(places) > 1:
        # two places and a cut = stitched; two places alone (same words in both) = weak
        (c.flags if "ELLIPSIS" in c.flags else c.weak).append("COMPOSITE")
    words = len(WORD_RE.findall(q))
    c.kjv_words = index.words(c.verses) if c.verses and not c.problems else None
    c.match = None if c.problems else index.match(q, c.verses)
    if c.match is not None and c.match < LOW_MATCH:
        c.weak.append(f"LOWMATCH ({round(c.match * 100)}%)")   # RSV wording often differs from KJV/DRC
    if c.kjv_words:
        n_verses = len(c.verses)
        ratio = words / c.kjv_words
        if n_verses >= 2 and len(places) == 1 and ratio < 0.6:
            c.flags.append(f"SHORT ({words} words; the {n_verses} cited verses have about {c.kjv_words})")
        elif ratio > 1.5 and words >= 12:
            c.flags.append(f"LONG ({words} words; the cited verses have about {c.kjv_words})")
    first = re.sub(r"^[\s'\"(]+", "", q)[:1]
    if first.islower() or not re.search(r"[.!?'\"]\s*$", q):
        c.weak.append("FRAGMENT")


# ---------------------------------------------------------------- reporting

def profile_files() -> list[Path]:
    names, inside = [], False
    for raw in (ROOT / "build" / "book-profile-default.yaml").read_text().splitlines():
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


def summarize(cites: list[Cite]) -> dict:
    quoted = sorted({v for c in cites if c.kind == "quoted" for v in c.verses},
                    key=lambda v: (BOOKS.index(v[0]), v[1], v[2]))
    # unquoted key-verse lines count only when they reproduce the verse's wording
    # (or when the public-domain word check cannot judge them: worst case)
    keyv = {v for c in cites if c.kind == "keyverse" for v in c.reproduced} - set(quoted)
    poss = {v for c in cites if c.kind == "cross" for v in c.possible} - set(quoted) - keyv
    core = {v for c in cites if c.kind == "quoted" for v in c.core}
    by_book: dict[str, int] = {}
    for b, _, _ in quoted:
        by_book[b] = by_book.get(b, 0) + 1
    return {
        "quoted_verses": len(quoted),
        "keyverse_extra_verses": len(keyv),
        "possible_extra_verses": len(poss),
        "worst_case": len(quoted) + len(keyv) + len(poss),
        "quoted_verses_core": len(core),
        "limit": 500,
        "quotations": sum(c.kind == "quoted" for c in cites),
        "citations": len(cites),
        "by_book": dict(sorted(by_book.items(), key=lambda kv: -kv[1])),
        "verse_list": [f"{b} {c}:{v}" for b, c, v in quoted],
    }


def strong(cites: list[Cite]) -> list[Cite]:
    return [c for c in cites if c.kind == "quoted" and c.flags]


def write_md(path: Path, cites: list[Cite], summary: dict, drift: list[str] | None = None) -> None:
    out = ["# Scripture audit (open items 26 and 28)", "",
           "Made by `bin/scripture_audit.py scan`. Public-domain versification only (KJVA, DRC); no RSV text.", "",
           f"- Quoted verses, de-duplicated: **{summary['quoted_verses']}** (limit {summary['limit']})",
           f"- Lower estimate (only the verses of a cited range that hold the quoted words): {summary['quoted_verses_core']}",
           f"- Extra verses in unquoted key-verse lists: {summary['keyverse_extra_verses']}",
           f"- Extra verses from possible quotes (a 'cf.' citation, or words between quote and citation): {summary['possible_extra_verses']}",
           f"- **Worst case: {summary['worst_case']}** (limit {summary['limit']})",
           f"- Quotations found: {summary['quotations']}; citations of any kind: {summary['citations']}", ""]
    bad = [c for c in cites if c.problems]
    out += ["## Bad references", ""]
    out += [f"- {c.file}:{c.line} `{c.raw}`: {'; '.join(c.problems)}" for c in bad] or ["None."]
    out += ["", "## Quotes to check in your RSV", "",
            "Each quote below may be cut short or changed. Open your own RSV at the reference.",
            "Read the cited verses, then mark one answer:",
            "",
            "- **same**: the words in quotes appear in the RSV exactly, in this order.",
            "- **differs**: write the RSV words after `RSV:`.",
            "- For a quote with `...` (words left out): write the missing RSV words after `RSV:`,",
            "  because the book quotes Scripture in full.", ""]
    for n, (key, group) in enumerate(check_list(cites), 1):
        c = group[0]
        where = ", ".join(f"{g.file} line {g.line}" for g in group)
        out += [f"{n}. **{key[0]}**  ({where})",
                f"   - Why: {plain_reasons(c)}",
                f"   - Book text: \"{c.quote}\"",
                "   - Answer: [ ] same  [ ] differs   RSV: ", ""]
    poss = [c for c in cites if c.kind == "cross" and c.possible]
    out += ["## Possible quotes counted only in the worst case", "",
            "A quote stands near these citations, but the citation is a 'cf.' or has words between it",
            "and the quote. Their verses are in the worst case, not in the main count.", ""]
    out += [f"- {c.file}:{c.line} {', '.join(f'{b} {ch}:{v}' for b, ch, v in c.possible)}: \"{c.possible_quote[:90]}\""
            for c in poss] or ["None."]
    weak = [c for c in cites if c.kind == "quoted" and c.weak and not c.flags]
    comp = [c for c in weak if "COMPOSITE" in c.weak]
    frag = [c for c in weak if "FRAGMENT" in c.weak]
    low = [c for c in weak if any(w.startswith("LOWMATCH") for w in c.weak)]
    out += ["", "## Weak signals (not on the check list)", "",
            f"{len(weak)} quotes have only weak signals. They are set aside, not checked by Patrick, for these reasons:", "",
            f"- FRAGMENT ({len(frag)}): the quote starts lowercase or has no end mark. A partial verse woven into a",
            "  sentence is normal and allowed; only a cut inside the quote (ELLIPSIS) shows adaptation.",
            f"- LOWMATCH ({len(low)}): few words are shared with KJVA/DRC. RSV wording often differs from both,",
            "  so this alone does not show a change.",
            f"- COMPOSITE without a cut ({len(comp)}): one quote cited to two places with the same words",
            "  (for example \"God is love\", 1 John 4:8, 16). Listed here so each can be seen:", ""]
    out += [f"  - {c.file}:{c.line} {'; '.join(sp.label() for sp in c.spans)}: \"{c.quote[:80]}\"" for c in comp]
    if drift is not None:
        out += ["", "## Drift against the previous scripture-references.md", ""] + drift
    out += ["", "## Verses quoted by book", ""]
    out += [f"- {b}: {n}" for b, n in summary["by_book"].items()]
    out += ["", "## All quoted verses (audit trail)", "", ", ".join(summary["verse_list"])]
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def verse_key(v: tuple[str, int, int]) -> tuple[int, int, int]:
    return (BOOKS.index(v[0]), v[1], v[2])


def old_refs(path: Path) -> tuple[set, set]:
    """(quoted verses, all cited verses) listed in an existing references file."""
    quoted, cited, in_quoted = set(), set(), False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            in_quoted = "Direct Quotation" in line
            continue
        for m in CITE_RE.finditer(normalize(line)):
            for sp in parse_citation(m.group(1), m.group(2)):
                vs = {(sp.book, sp.ch, v) for v in range(sp.v1, sp.v2 + 1)} if sp.ch == sp.ch2 \
                    and sp.book in BOOKS else set()
                cited |= vs
                if in_quoted:
                    quoted |= vs
    return quoted, cited


def drift_report(path: Path, cites: list[Cite]) -> list[str]:
    """What changed between an existing references file and the manuscript now."""
    if not path.exists():
        return [f"No file at {path.name}; nothing to compare."]
    oq, oc = old_refs(path)
    nq = {v for c in cites if c.kind == "quoted" for v in c.verses}
    nc = {v for c in cites for v in c.verses}
    fmt = lambda vs: ", ".join(f"{b} {ch}:{v}" for b, ch, v in sorted(vs, key=verse_key)) or "none"
    return [f"- Quoted verses: {len(oq)} in the old file, {len(nq)} now.",
            f"- Cited verses of any kind: {len(oc)} in the old file, {len(nc)} now.",
            f"- Quoted now, not listed as quoted before ({len(nq - oq)}): {fmt(nq - oq)}", "",
            f"- Listed as quoted before, not quoted now ({len(oq - nq)}): {fmt(oq - nq)}", "",
            f"- Cited before, cited nowhere now ({len(oc - nc)}): {fmt(oc - nc)}"]


def chapter_title(path: Path) -> str:
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            return normalize(line[2:]).strip()
    return path.stem


def write_refs(path: Path, files: list[Path], cites: list[Cite], summary: dict) -> None:
    """scripture-references.md as script output: the fair-use audit trail."""
    out = ["# Scripture References - What Is Love? God's Perfect Love", "",
           "Generated by `bin/scripture_audit.py scan --refs scripture-references.md`. Do not edit by hand;",
           "run the scan again after chapter edits. Translation: RSV (see the notice in `1_frontmatter.md`).", "",
           f"- Quoted verses, de-duplicated: {summary['quoted_verses']} (worst case {summary['worst_case']}; RSV gratis limit 500)",
           f"- Quotations: {summary['quotations']}; citations of any kind: {summary['citations']}", "", "---", ""]
    for f in files:
        mine = [c for c in cites if c.file == f.name]
        if not mine:
            continue
        out += [f"## {chapter_title(f)} (`{f.name}`)", "", "### Direct Quotations", ""]
        q = [c for c in mine if c.kind == "quoted"]
        out += [f"- **{'; '.join(sp.label() for sp in c.spans)}** (line {c.line}): \"{c.quote}\"" for c in q] or ["- None"]
        out += ["", "### Mentioned References", ""]
        m = [c for c in mine if c.kind != "quoted"]
        out += [f"- {'; '.join(sp.label() for sp in c.spans)} (line {c.line}{', key-verse line' if c.kind == 'keyverse' else ''})"
                for c in m] or ["- None"]
        out += ["", "---", ""]
    out += ["## Complete list of unique quoted verses (numbered for fair-use tracking)", ""]
    out += [f"{n}. {v}" for n, v in enumerate(summary["verse_list"], 1)]
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def plain_reasons(c: Cite) -> str:
    out = []
    for f in c.flags:
        tag = f.split(" ")[0]
        out.append({
            "ELLIPSIS": "words are left out (...)",
            "BRACKET": "words in [brackets] were added",
            "COMPOSITE": "it joins two places into one quote",
            "SHORT": f"it cites {len(c.verses)} verses but quotes far fewer words",
            "LONG": "it has more words than the cited verses",
        }.get(tag, f))
    return "; ".join(out)


def check_list(cites: list[Cite]) -> list[tuple[tuple[str, str], list[Cite]]]:
    """Flagged quotes, one entry per (reference, quote) however often it recurs."""
    groups: dict[tuple[str, str], list[Cite]] = {}
    for c in strong(cites):
        key = ("; ".join(s.label() for s in c.spans), c.quote)
        groups.setdefault(key, []).append(c)
    return list(groups.items())


def cmd_scan(args: argparse.Namespace) -> int:
    index = Index.load()
    files = [Path(f) for f in args.files] if args.files else profile_files()
    cites = [c for f in files for c in scan_file(f, index)]
    summary = summarize(cites)
    print(f"Quoted verses (de-duplicated): {summary['quoted_verses']}  (limit 500)")
    print(f"Lower estimate (range verses that hold the quoted words): {summary['quoted_verses_core']}")
    print(f"Extra verses in unquoted key-verse lists: {summary['keyverse_extra_verses']}")
    print(f"Extra verses from possible quotes (cf. or words between): {summary['possible_extra_verses']}")
    print(f"Worst case: {summary['worst_case']}  (limit 500)")
    print(f"Quotations: {summary['quotations']}   citations of any kind: {summary['citations']}")
    print("\nBAD REFERENCES")
    for c in cites:
        for p in c.problems:
            print(f"  {c.file}:{c.line}  {p}")
    print("\nADAPTED-QUOTE FLAGS")
    for c in strong(cites):
        refs = "; ".join(s.label() for s in c.spans)
        print(f"  {c.file}:{c.line}  {refs}  {', '.join(c.flags)}\n      \"{c.quote[:110]}\"")
    weak = sum(1 for c in cites if c.kind == "quoted" and c.weak and not c.flags)
    print(f"\n{len(strong(cites))} flagged quotes ({len(check_list(cites))} distinct); {weak} more are partial-verse fragments (not flagged)")
    if args.json:
        Path(args.json).write_text(json.dumps({
            "summary": summary,
            "citations": [{"file": c.file, "line": c.line, "ref": c.raw, "kind": c.kind,
                           "spans": [s.label() for s in c.spans], "quote": c.quote,
                           "flags": c.flags, "weak": c.weak, "problems": c.problems,
                           "verses": len(c.verses), "kjv_words": c.kjv_words,
                           "match": c.match,
                           "reproduced": [f"{b} {ch}:{v}" for b, ch, v in c.reproduced],
                           "core": [f"{b} {ch}:{v}" for b, ch, v in c.core],
                           "possible": [f"{b} {ch}:{v}" for b, ch, v in c.possible],
                           "possible_quote": c.possible_quote} for c in cites],
        }, indent=1, ensure_ascii=False), encoding="utf-8")
    drift = drift_report(Path(args.refs), cites) if args.refs else None
    if drift:
        print("\nDRIFT AGAINST " + args.refs + "\n  " + "\n  ".join(d for d in drift if d))
    if args.md:
        write_md(Path(args.md), cites, summary, drift)
    if args.refs:
        write_refs(Path(args.refs), files, cites, summary)
    return 0


# ---------------------------------------------------------------- index

def _by_verse(chapter: dict) -> list[str]:
    """Verse texts in verse order, '' for a verse number the source skips."""
    texts = {v["verse"]: v["text"] for v in chapter["verses"]}
    return [texts.get(n, "") for n in range(1, max(texts) + 1)]


def build_index(sources: dict[str, tuple]) -> tuple[dict, dict]:
    """(numbers-only index, public-domain verse texts for the word check)."""
    out: dict = {"note": "Versification only: verse counts, and KJVA word counts per verse. No verse text.",
                 "sources": {}}
    texts: dict = {"note": "Public-domain KJVA and DRC verse texts, for the word-overlap check only."}
    for src, (j, url, sha) in sources.items():
        verses: dict[str, list[int]] = {}
        words: dict[str, list[list[int]]] = {}
        texts[src] = {}
        for b in j["books"]:
            name = re.sub(r"^(I{1,3}) ", lambda m: f"{len(m.group(1))} ", b["name"])
            name = SOURCE_NAMES.get(name, name)
            if name not in BOOKS:
                continue
            chapters = [_by_verse(c) for c in sorted(b["chapters"], key=lambda c: c["chapter"])]
            verses[name] = [len(c) for c in chapters]
            texts[src][name] = chapters
            if src == "KJVA":
                words[name] = [[len(WORD_RE.findall(t)) for t in c] for c in chapters]
        entry = {"url": url, "sha256": sha, "verses": verses}
        if words:
            entry["words"] = words
        out["sources"][src] = entry
    return out, texts


def cmd_index(args: argparse.Namespace) -> int:
    sources = {}
    for src in ("KJVA", "DRC"):
        url = SOURCE_URL.format(src)
        data = urllib.request.urlopen(url, timeout=120).read()
        sources[src] = (json.loads(data), url, hashlib.sha256(data).hexdigest())
    idx, texts = build_index(sources)
    INDEX.parent.mkdir(parents=True, exist_ok=True)
    INDEX.write_text(json.dumps(idx, separators=(",", ":")), encoding="utf-8")
    WORDS.write_bytes(gzip.compress(json.dumps(texts, separators=(",", ":")).encode(), mtime=0))
    for src, e in idx["sources"].items():
        print(f"{src}: {len(e['verses'])} books, {sum(sum(v) for v in e['verses'].values())} verses")
    print(f"wrote {INDEX}\nwrote {WORDS}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("index", help="build bin/data/versification.json from public-domain KJVA and DRC")
    sp = sub.add_parser("scan", help="count quoted verses, flag adapted quotes and bad references")
    sp.add_argument("files", nargs="*", help="chapter files (default: the build profile)")
    sp.add_argument("--json", help="write all findings as JSON")
    sp.add_argument("--md", help="write a Markdown check list")
    sp.add_argument("--refs", help="compare with this references file (drift report), then regenerate it")
    args = ap.parse_args(argv)
    return {"index": cmd_index, "scan": cmd_scan}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
