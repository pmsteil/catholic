#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pytest"]
# ///
"""Tests for scripture_audit.py: reference parsing, quote pairing, the
de-duplicated verse count, and the adapted-quote flags. A tiny fake index is
used, so no network and no Bible data are needed.

Run: uv run --script bin/test_scripture_audit.py
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scripture_audit as sa  # noqa: E402


def fake_index() -> sa.Index:
    verses = {"John": [51, 25, 36], "1 John": [10, 29, 24, 21], "Luke": [80] * 10,
              "Esther": [22] * 10, "Romans": [32] * 13, "Psalms": [6] * 20}
    drc = dict(verses, Esther=[22] * 16, Psalms=[9] * 20)
    words = {b: [[20] * n for n in counts] for b, counts in verses.items()}
    data = {"sources": {"KJVA": {"verses": verses, "words": words}, "DRC": {"verses": drc}}}
    texts = {"KJVA": {"Luke": [[""] * 80 for _ in range(10)]}, "DRC": {}}
    texts["KJVA"]["Luke"][5][35] = "Be ye therefore merciful, as your Father also is merciful."
    return sa.Index(data, texts)


def labels(spans):
    return [s.label() for s in spans]


@pytest.mark.parametrize("book,rest,want", [
    ("John", "3:16", ["John 3:16"]),
    ("John", "1:1, 14", ["John 1:1", "John 1:14"]),
    ("1 Jn", "4:7-8; 16", ["1 John 4:7-8"]),            # '16' after ';' has no chapter: skipped
    ("Rom", "13:1, 7", ["Romans 13:1", "Romans 13:7"]),
    ("John", "3:16–18; 1 John 4:8", ["John 3:16-18", "1 John 4:8"]),
    ("Luke", "1:80–2:2", ["Luke 1:80-2:2"]),
    ("Psalm", "31:5", ["Psalms 31:5"]),
])
def test_parse_citation(book, rest, want):
    assert labels(sa.parse_citation(book, rest)) == want


def test_comma_does_not_eat_next_numbered_book():
    m = sa.CITE_RE.search("cf. Luke 22:19, Acts 2:42, 1 Cor 11:23–26), and")
    found = [labels(sa.parse_citation(m.group(1), m.group(2)))
             for m in sa.CITE_RE.finditer("Luke 22:19, Acts 2:42, 1 Cor 11:23–26")]
    assert m and found == [["Luke 22:19"], ["Acts 2:42"], ["1 Corinthians 11:23-26"]]


def test_index_checks_and_drc_fallback():
    idx = fake_index()
    assert idx.check(sa.Span("John", 3, 16, 3, 16, ""))[1] is None
    assert "has 36 verses" in idx.check(sa.Span("John", 3, 40, 3, 40, ""))[1]
    assert "backwards" in idx.check(sa.Span("John", 3, 18, 3, 16, ""))[1]
    assert "unknown book" in idx.check(sa.Span("Cor", 1, 1, 1, 1, ""))[1]
    assert idx.check(sa.Span("Esther", 14, 3, 14, 3, "")) == ("DRC", None)


def scan_text(tmp_path, text):
    f = tmp_path / "chapter_99.md"
    f.write_text(text, encoding="utf-8")
    return sa.scan_file(f, fake_index())


def test_count_dedups_and_skips_cross_references(tmp_path):
    cites = scan_text(tmp_path, "\n\n".join([
        'Jesus said, "For God so loved the world" (John 3:16).',
        'Again: "For God so loved the world that he gave" (John 3:16-17).',
        'This is the whole story (cf. John 3:16-18; see Luke 6:36).',
        'Read John 2:1-11 in your Bible.',
    ]))
    s = sa.summarize(cites)
    assert s["quoted_verses"] == 2                 # 3:16 counted once, plus 3:17
    assert s["quotations"] == 2
    assert [c.kind for c in cites] == ["quoted", "quoted", "cross", "cross", "cross"]


def test_partial_verse_counts_as_one(tmp_path):
    cites = scan_text(tmp_path, 'He wrote that "God is love" (1 John 4:8).')
    assert sa.summarize(cites)["quoted_verses"] == 1


def test_epigraph_block_and_key_verse_quote(tmp_path):
    cites = scan_text(tmp_path, "\n".join([
        '<div class="blockquote">',
        '"Beloved, let us love one another; for love is of God."',
        "",
        "\\hfill\\small — 1 John 4:7",
        "</div>",
        "",
        '- **John 15:12** - "This is my commandment, that you love one another"',
    ]))
    assert [(c.kind, labels(c.spans)) for c in cites] == [
        ("quoted", ["1 John 4:7"]), ("quoted", ["John 15:12"])]


def test_nested_quotes_pair_with_the_outer_quote(tmp_path):
    cites = scan_text(tmp_path, '*"And he said, \'Moses said, "Honor your father"; but you say, "Corban" '
                                '(that is, given to God) — then you no longer permit him.\'"* (Mark 7:9–13).'
                                .replace("Mark", "Luke"))
    assert cites[0].kind == "quoted" and cites[0].quote.startswith("And he said")


def test_flags(tmp_path):
    cites = scan_text(tmp_path, "\n\n".join([
        '"No one has ever seen God... God is love" (1 John 4:12, 16).',
        '"Lord, to whom" (John 1:1-5).',
        '"God is love" (1 John 4:8, 16).',
        '"The [Father] loves" (John 3:35).',
    ]))
    assert "ELLIPSIS" in cites[0].flags and "COMPOSITE" in cites[0].flags
    assert any(f.startswith("SHORT") for f in cites[1].flags)
    assert cites[2].flags == [] and "COMPOSITE" in cites[2].weak     # same words in two places
    assert cites[3].flags == ["BRACKET"]


def test_key_verse_line_counts_only_when_it_reproduces(tmp_path):
    cites = scan_text(tmp_path, "\n".join([
        "- **Luke 6:36:** Be merciful, even as your Father is merciful",
        "- **Luke 15:11-32:** The Prodigal Son, perfect picture of mercy",
    ]))
    assert [c.kind for c in cites] == ["keyverse", "keyverse"]
    assert cites[0].reproduced == [("Luke", 6, 36)]
    assert cites[1].reproduced == []
    s = sa.summarize(cites)
    assert s["quoted_verses"] == 0 and s["keyverse_extra_verses"] == 1


def test_drc_fallback_only_for_deuterocanon():
    idx = fake_index()
    src, problem = idx.check(sa.Span("Psalms", 13, 7, 13, 7, ""))    # DRC-only verse number
    assert src is None and "has 6 verses" in problem


def test_quote_in_parenthesis_after_citation(tmp_path):
    cites = scan_text(tmp_path, 'All fall short, says Paul (Romans 3:23 ("all have sinned and fall short")).')
    assert cites[0].kind == "quoted" and cites[0].quote == "all have sinned and fall short"


def test_lead_in_quote_needs_matching_words(tmp_path):
    cites = scan_text(tmp_path, "\n\n".join([
        'Luke 6:36 says it plainly: "Be merciful, even as your Father is merciful."',
        'Luke 6:36 is about something else: "The weather in Denton was cold that night."',
    ]))
    assert cites[0].kind == "quoted"
    assert cites[1].kind == "cross"


def test_possible_quote_with_cf_goes_to_worst_case(tmp_path):
    cites = scan_text(tmp_path, '"Be merciful, even as your Father is merciful," he said (cf. Luke 6:36).')
    assert cites[0].kind == "cross" and cites[0].possible == [("Luke", 6, 36)]
    s = sa.summarize(cites)
    assert s["quoted_verses"] == 0 and s["possible_extra_verses"] == 1 and s["worst_case"] == 1


def test_cross_chapter_range_counts_every_verse(tmp_path):
    cites = scan_text(tmp_path, '"The child grew and became strong in spirit, and in those days a decree '
                                'went out from Caesar Augustus that all the world should be enrolled" (Luke 1:80-2:2).')
    assert sa.summarize(cites)["quoted_verses"] == 3      # 1:80, 2:1, 2:2


def test_long_flag(tmp_path):
    long_quote = " ".join(["word"] * 40)
    cites = scan_text(tmp_path, f'"{long_quote}." (John 3:16).')
    assert any(f.startswith("LONG") for f in cites[0].flags)


def test_core_counts_only_range_verses_with_the_words(tmp_path):
    cites = scan_text(tmp_path, '"Be merciful, even as your Father is merciful." (Luke 6:35-37).')
    assert len(cites[0].verses) == 3 and cites[0].core == [("Luke", 6, 36)]
    assert sa.summarize(cites)["quoted_verses_core"] == 1


def test_drift_and_refs_output(tmp_path):
    old = tmp_path / "refs.md"
    old.write_text("## Ch\n\n### Direct Quotations\n- **John 3:16** - \"x\"\n\n### Mentioned References\n- Luke 6:36\n")
    f = tmp_path / "chapter_99.md"
    f.write_text('# Title\n\n"God is love" (1 John 4:8).\n', encoding="utf-8")
    cites = sa.scan_file(f, fake_index())
    drift = "\n".join(sa.drift_report(old, cites))
    assert "1 John 4:8" in drift and "John 3:16" in drift and "Luke 6:36" in drift
    sa.write_refs(old, [f], cites, sa.summarize(cites))
    out = old.read_text()
    assert "Generated by" in out and "1. 1 John 4:8" in out and "## Title" in out


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
