"""The golden set itself, checked offline: evals/golden.yaml against data/transcripts/. No model, no key.

The runner (evals/run_golden.py) tests the product with these ten questions. This file tests the
questions: the count and the mix the course asks for, a `why` on every item, and that every citation
and every exact phrase a question demands is really in the transcripts. A wrong line number in
must_cite would fail the product for a mistake in the question; here it fails before any model is paid.
"""
import re
from collections import Counter
from pathlib import Path

import pytest
import yaml

from shared.transcript import parse_transcript
from src.ask import CITATION_RE

ROOT = Path(__file__).resolve().parents[1]
SPEC = yaml.safe_load((ROOT / "evals" / "golden.yaml").read_text(encoding="utf-8"))
ITEMS = SPEC["items"]
ANSWERED = [i for i in ITEMS if i["expect"] == "answered"]
MIX = {"factual": 3, "reasoning": 2, "edge": 2, "refusal": 2, "format": 1}       # Lab 9, Step 1
CITE = re.compile(r"^(interview_\d{2}):L(\d+)$")
TURNS = {(t.interview_id, t.line): t
         for path in sorted((ROOT / "data" / "transcripts").glob("interview_*.txt"))
         for t in parse_transcript(path).turns}


def cited_text(item: dict) -> str:
    """The text of every line the item must cite, lowercased, as one string."""
    keys = [(m.group(1), int(m.group(2))) for m in map(CITE.match, item["must_cite"])]
    return " ".join(TURNS[k].text for k in keys).lower()


def test_ten_items_in_the_course_mix_with_unique_ids():
    assert [i["id"] for i in ITEMS] == [f"g{n}" for n in range(1, 11)]
    assert Counter(i["type"] for i in ITEMS) == MIX


def test_the_threshold_is_never_below_the_course_standard():
    assert SPEC["threshold"] >= 0.70


@pytest.mark.parametrize("item", ITEMS, ids=[i["id"] for i in ITEMS])
def test_every_item_says_what_it_protects(item):
    assert item["expect"] in ("answered", "refused")
    assert len(item["question"].strip()) >= 10
    assert len(item.get("why", "").split()) >= 8, f"{item['id']}: a why of one sentence, not a label"


@pytest.mark.parametrize("item", ANSWERED, ids=[i["id"] for i in ANSWERED])
def test_every_citation_is_a_customer_line_that_exists(item):
    assert item["must_cite"], f"{item['id']}: an answered item with nothing to cite checks nothing"
    for cite in item["must_cite"]:
        m = CITE.match(cite)
        assert m, f"{item['id']}: {cite} is not interview_NN:LNN"
        turn = TURNS.get((m.group(1), int(m.group(2))))
        assert turn, f"{item['id']}: {cite} is not a turn in data/transcripts/"
        assert turn.speaker == "Customer", f"{item['id']}: {cite} is the interviewer, and evidence is what customers said"


@pytest.mark.parametrize("item", ANSWERED, ids=[i["id"] for i in ANSWERED])
def test_every_demanded_phrase_is_in_a_cited_line(item):
    """An exact phrase the corpus does not contain can only be met by an answer that left the corpus."""
    text = cited_text(item)
    for phrase in item.get("must_mention", []):
        assert phrase.lower() in text, f"{item['id']}: '{phrase}' is in none of {item['must_cite']}"
    for phrase in item.get("must_not_mention", []):
        assert phrase.lower() not in text, f"{item['id']}: '{phrase}' is forbidden but a cited line says it"


def test_a_refusal_demands_nothing_of_the_answer():
    for item in ITEMS:
        if item["expect"] == "refused":
            assert not item.get("must_cite") and not item.get("must_mention") and not item.get("must_match"), item["id"]


def test_the_format_pattern_accepts_our_tags_and_nothing_else():
    (item,) = [i for i in ITEMS if i["type"] == "format"]
    pattern = re.compile(item["must_match"])
    tag = f"[{item['must_cite'][0]}]"
    assert CITATION_RE.fullmatch(tag), "the tag in this test must be one src/ask.py would accept"
    assert pattern.search(f"Staff post what is running low in a WhatsApp group {tag}.")
    assert pattern.search(f"Staff post in a WhatsApp group {tag}")
    assert not pattern.search("Staff post in a WhatsApp group (interview 2, line 11).")
    assert not pattern.search("Staff post in a WhatsApp group [interview_02, L11].")
    assert not pattern.search(f"Staff post in a WhatsApp group {tag}. So a shared list would help them.")
