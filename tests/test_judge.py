"""Lab 9 tests for the golden set gate (evals/judge.py, evals/run_golden.py). All offline: the "judge"
is a small function written here, so each test decides the score. No key, no cost.

The first five are the course's (Lab-9/templates/test_judge.py), with two results that look like ours.
The rest hold the parts we wrote: must_not_mention, ask() through the product, the judge's reply, the exit code.
"""
import json
import re

import pytest
import yaml

from evals import judge as judge_module
from evals import run_golden
from evals.run_golden import GOLDEN, passes, run, score
from src import router

ITEM = {"question": "What do people currently pay?", "expect": "answered",
        "must_cite": ["interview_01:L11"], "must_mention": ["45 GEL"], "must_not_mention": ["20 GEL"]}
GOOD = {"status": "answered", "text": "One owner pays 45 GEL a month for a POS add-on [interview_01:L11].",
        "cited": ["interview_01:L11"],
        "sources": "[interview_01:L11] Customer: We pay 45 GEL a month for a POS add-on, but it doesn't do inventory."}
REFUSED = {"status": "refused", "text": "no evidence found", "cited": [], "sources": ""}


def a_judge(points, reason="because"):
    """A fake judge that always gives the same score, and remembers what it was asked."""
    calls = []

    def judge(question, sources, answer):
        calls.append(answer)
        return points, reason
    judge.calls = calls
    return judge


# ---------------------------------------------------------------- the course's five

def test_a_good_answer_passes_both_checks():
    assert passes(ITEM, GOOD, judge=a_judge(0.9)) == (True, [])


def test_a_low_judge_score_fails_with_the_reason_in_words():
    ok, why = passes(ITEM, GOOD, judge=a_judge(0.4, "a claim is not in the sources"))
    assert not ok and why == ["judge 0.40: a claim is not in the sources"]


def test_the_judge_is_not_paid_when_a_code_check_already_failed():
    judge = a_judge(1.0)
    wrong = dict(GOOD, cited=[])                                   # right words, no source
    ok, why = passes(ITEM, wrong, judge=judge)
    assert not ok and judge.calls == []


def test_a_refusal_is_checked_by_code_only():
    judge = a_judge(0.0)
    assert passes({"question": "?", "expect": "refused"}, REFUSED, judge=judge) == (True, [])
    assert judge.calls == []


def test_must_match_fails_an_answer_in_the_wrong_shape():
    item = {"expect": "answered", "must_match": r"\d"}             # "the answer must contain a digit"
    assert score(item, dict(GOOD, text="45 GEL a month."))[0]
    assert not score(item, dict(GOOD, text="A monthly fee."))[0]


# ---------------------------------------------------------------- the code checks we added

def test_must_not_mention_fails_the_hypothetical_reported_as_spending():
    trap = dict(GOOD, text=GOOD["text"] + " Another would pay maybe 20 GEL.")
    assert score(ITEM, trap) == (False, ["mentioned '20 GEL'"])


def test_an_answer_where_a_refusal_was_expected_fails():
    ok, why = score({"question": "?", "expect": "refused"}, GOOD)
    assert not ok and why == ["expected refused, got answered"]


# ---------------------------------------------------------------- ask(): one question through the product

def test_ask_describes_an_answer_with_the_four_keys_the_checks_read():
    result = run_golden.ask("How do they track stock today?")     # offline stand-ins (conftest)
    assert set(result) == {"status", "text", "cited", "sources", "note"}
    assert result["status"] == "answered" and result["cited"]
    for cited in result["cited"]:                                  # "interview_01:L9", the shape must_cite uses
        assert f"[{cited}]" in result["text"] and f"[{cited}] " in result["sources"]


def test_ask_reports_no_evidence_found_as_refused():
    result = run_golden.ask("What is the weather like in Batumi in winter?")
    assert (result["status"], result["text"], result["cited"]) == ("refused", "no evidence found", [])
    assert "under min_score" in result["note"]
    assert "under min_score" in score({"expect": "answered"}, result)[1][0]      # the failure line says why


def test_ask_reports_every_model_down_as_an_error_not_a_refusal(monkeypatch):
    def all_down(*a, **k):
        raise run_golden.ModelUnavailable(router.SORRY)
    monkeypatch.setattr(run_golden, "ask_interviews", all_down)
    result = run_golden.ask("What is the weather like in Batumi in winter?")
    assert result["status"] == "error"
    assert not score({"expect": "refused"}, result)[0]             # an outage must not pass a refusal item


# ---------------------------------------------------------------- judge(): the reply becomes a score

def replying(content, **more):
    """A fake complete() that answers the judge's prompt with `content`, and remembers the call."""
    seen = []

    def complete(messages, tools=None, job="chat"):
        seen.append((job, messages[0]["content"]))
        return {"content": content, "tool_calls": [], **more}
    complete.seen = seen
    return complete


def test_the_judge_reads_the_score_and_reason_and_is_shown_the_sources():
    complete = replying('Here it is: {"score": 0.4, "reason": "35 is not in the sources"}')
    assert judge_module.judge("q?", GOOD["sources"], GOOD["text"], complete=complete) == (0.4, "35 is not in the sources")
    job, prompt = complete.seen[0]
    assert job == "judge" and GOOD["sources"] in prompt and GOOD["text"] in prompt


@pytest.mark.parametrize("content", ["Looks fine to me.", '{"reason": "no score"}', '{"score": "high", "reason": "x"}', None])
def test_a_reply_that_cannot_be_read_scores_zero(content):
    points, reason = judge_module.judge("q?", "s", "a", complete=replying(content))
    assert points == 0.0 and "could not be read" in reason


def test_the_sorry_sentence_is_not_a_score():
    down = replying(router.SORRY, degraded=True)
    assert judge_module.judge("q?", "s", "a", complete=down) == (0.0, "the judge could not be reached")


def test_the_judge_is_another_family_than_the_model_that_answers():
    family = lambda model: model.split("/")[0]                     # noqa: E731
    assert router.CHAINS["judge"] == [judge_module.JUDGE_MODEL]
    assert family(judge_module.JUDGE_MODEL) != family(router.CHAINS["chat"][0])


# ---------------------------------------------------------------- run(): the report, and the gate

def golden_file(tmp_path, n_answered=3):
    items = [{"id": f"t{i}", "type": "factual", "question": f"question {i}", "expect": "answered",
              "must_cite": ["interview_01:L11"], "why": "test"} for i in range(n_answered)]
    items.append({"id": "tr", "type": "refusal", "question": "off topic", "expect": "refused", "why": "test"})
    path = tmp_path / "golden.yaml"
    path.write_text(yaml.safe_dump({"threshold": 0.70, "items": items}), encoding="utf-8")
    return path


def fake_ask(question):
    return dict(REFUSED) if question == "off topic" else dict(GOOD)


def test_run_writes_a_results_file_with_the_judge_score_of_passes_too(tmp_path, capsys):
    report = run(ask=fake_ask, judge=a_judge(0.9, "all supported"), golden=golden_file(tmp_path), results=tmp_path / "out")
    assert (report["passed"], report["total"], report["pass_rate"]) == (4, 4, 1.0)
    saved = json.loads(next((tmp_path / "out").glob("*.json")).read_text(encoding="utf-8"))
    assert saved["items"][0]["judge"] == {"score": 0.9, "reason": "all supported"}
    assert saved["items"][0]["answer"] == GOOD["text"] and saved["items"][-1]["judge"] is None
    assert capsys.readouterr().out.rstrip().endswith("4/4 passed · pass rate 1.00 · threshold 0.7")


def test_run_reports_a_pass_rate_below_the_threshold(tmp_path, capsys):
    report = run(ask=fake_ask, judge=a_judge(0.2, "invented"), golden=golden_file(tmp_path), results=tmp_path / "out")
    assert report["pass_rate"] == 0.25 and report["pass_rate"] < report["threshold"]     # only the refusal passed
    out = capsys.readouterr().out
    assert "FAIL  t0" in out and "judge 0.20: invented" in out and "PASS  tr" in out


def test_on_github_the_failed_lines_reach_the_summary_page(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary.md"))
    run(ask=fake_ask, judge=a_judge(0.2, "invented"), golden=golden_file(tmp_path), results=tmp_path / "out")
    assert "1/4 passed · pass rate 0.25 · threshold 0.7" in (tmp_path / "summary.md").read_text(encoding="utf-8")
    out = capsys.readouterr().out
    assert "::error title=golden t0 (factual)::judge 0.20: invented || answer: One owner pays 45 GEL" in out
    assert "::error title=golden set gate::1/4 passed" in out


@pytest.mark.parametrize("pass_rate, code", [(1.0, 0), (0.7, 0), (0.6, 1), (0.0, 1)])
def test_the_exit_code_is_the_gate(monkeypatch, pass_rate, code):
    asked = []

    def fake_run(judge=None):
        asked.append(judge)
        return {"pass_rate": pass_rate, "threshold": 0.70}
    monkeypatch.setattr(run_golden, "run", fake_run)
    assert run_golden.main(["--no-judge"]) == code and asked == [None]


def test_a_missing_key_is_named_and_is_not_a_golden_failure(monkeypatch, capsys):
    monkeypatch.delenv("GROUNDWORK_OFFLINE")                       # live, with no keys (conftest removed them)
    monkeypatch.setenv("GEMINI_API_KEY", "not-a-real-key")
    monkeypatch.setattr(run_golden, "run", lambda judge=None: pytest.fail("the set must not run without its keys"))
    assert run_golden.main([]) == 2
    out = capsys.readouterr().out
    assert "OPENROUTER_API_KEY is not set" in out and "GEMINI_API_KEY" not in out and "not-a-real-key" not in out


def test_live_questions_are_embedded_in_one_request(monkeypatch):
    from src import llm
    seen = []
    monkeypatch.delenv("GROUNDWORK_OFFLINE")
    monkeypatch.setattr(llm, "embed", lambda texts, task: seen.append((list(texts), task)))
    run_golden.embed_questions_once(["q1?", "q2?", "q3?"])
    assert seen == [(["q1?", "q2?", "q3?"], "RETRIEVAL_QUERY")]


def test_a_crash_is_named_and_is_not_a_golden_failure(monkeypatch, capsys):
    class PaymentRequired(Exception):
        status_code = 402

    def broke(judge=None):
        raise PaymentRequired("Insufficient credits")
    monkeypatch.setattr(run_golden, "run", broke)
    assert run_golden.main([]) == 2
    assert "::error title=golden set gate::the run stopped: PaymentRequired: Insufficient credits" in capsys.readouterr().out


# ---------------------------------------------------------------- the set itself

def test_every_golden_item_can_be_read_by_the_runner():
    spec = yaml.safe_load(GOLDEN.read_text(encoding="utf-8"))
    assert spec["threshold"] >= 0.70                               # raise it later, never lower it
    ids = [item["id"] for item in spec["items"]]
    assert len(ids) == len(set(ids))
    for item in spec["items"]:
        assert item["expect"] in ("answered", "refused") and item["why"].strip(), item["id"]
        assert item["type"] in ("factual", "reasoning", "edge", "refusal", "format"), item["id"]
        if "must_match" in item:
            re.compile(item["must_match"])
