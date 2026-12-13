"""Lab 9: run the golden set, check every answer, and exit 1 when the pass rate is too low.
Built from Lab-9/templates/run_golden_starter.py in the course repo; ask() and must_not_mention are ours.

    python -m evals.run_golden              live: Ask Across Interviews, then the judge
    python -m evals.run_golden --no-judge   code checks only (the judge is not paid)

A live run needs two keys in the environment: OPENROUTER_API_KEY (the chat chain and the judge) and
GEMINI_API_KEY (the embeddings, src/llm.py). With GROUNDWORK_OFFLINE=1 the product answers from
src/offline.py and no key is needed; that proves the wiring, not the answers.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import traceback
from datetime import datetime
from pathlib import Path

import yaml

from evals.judge import JUDGE_MODEL, THRESHOLD, judge
from src.ask import ModelUnavailable
from src.ask import ask as ask_interviews
from src.ask import min_score
from src.retrieval import load_chunks

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "evals" / "golden.yaml"
RESULTS = ROOT / "evals" / "results"
TRANSCRIPTS = ROOT / "data" / "transcripts"      # the planted corpus the golden set is written against


def tag(citation: dict) -> str:
    return f"{citation['interview_id']}:L{citation['line']}"


def ask(question: str) -> dict:
    """Send one question through the product (src/ask.py, the function behind ask_interviews).

    status    "answered", "refused" (the product said "no evidence found"), or "error" (every model was down)
    text      the answer the founder would read
    cited     the citations that survived verify_citations(), as "interview_01:L11"
    sources   the excerpts the chat model was given, one per line with its tag: this is what the judge reads
    note      the best retrieval score and what was retrieved, for the failure line
    """
    try:
        result = ask_interviews(question, TRANSCRIPTS)
    except ModelUnavailable as down:
        return {"status": "error", "text": str(down), "cited": [], "sources": ""}
    by_tag = {tag(c.citation): c.text for c in load_chunks(TRANSCRIPTS)}
    retrieved = [tag(r["citation"]) for r in result["retrieved"]]
    if result["best_score"] < min_score():
        note = f"best score {result['best_score']} is under min_score {min_score()}: the chat model was not asked"
    else:
        note = f"best score {result['best_score']}; retrieved {', '.join(retrieved)}"
    return {"status": "refused" if result["abstained"] else "answered",
            "text": result["answer"],
            "cited": [tag(c) for c in result["citations"]],
            "sources": "\n".join(f"[{t}] {by_tag[t]}" for t in retrieved),
            "note": note}                        # why retrieval did what it did: printed when the status is wrong


def score(item: dict, result: dict) -> tuple[bool, list[str]]:
    """The code checks: free, instant, the same every time. Every reason for a failure is kept."""
    why = []
    if result["status"] != item["expect"]:
        why.append(f"expected {item['expect']}, got {result['status']}"
                   + (f" ({result['note']})" if result.get("note") else ""))
    if item["expect"] == "answered":
        why += [f"did not cite {c}" for c in item.get("must_cite", []) if c not in result["cited"]]
        text = result["text"].lower()
        why += [f"did not mention '{m}'" for m in item.get("must_mention", []) if m.lower() not in text]
        why += [f"mentioned '{m}'" for m in item.get("must_not_mention", []) if m.lower() in text]
        pattern = item.get("must_match")                                    # NEW in Lab 9
        if pattern and not re.search(pattern, result["text"]):
            why.append(f"did not match the pattern {pattern}")
    return (not why), why


def passes(item: dict, result: dict, judge=judge) -> tuple[bool, list[str]]:    # NEW in Lab 9
    ok, why = score(item, result)                      # code first
    if ok and judge and item["expect"] == "answered":  # the judge only reads what code let through
        points, reason = judge(item["question"], result["sources"], result["text"])
        if points < THRESHOLD:
            ok, why = False, [f"judge {points:.2f}: {reason}"]
    return ok, why


def remembering(judge, graded: list):
    """The same judge, with its score and reason kept: the results file shows them for passes too (Audit, A2)."""
    def wrapped(question: str, sources: str, answer: str) -> tuple[float, str]:
        graded.append(judge(question, sources, answer))
        return graded[-1]
    return wrapped


def embed_questions_once(questions: list[str]) -> None:
    """Live only: embed every question in one request. src/llm.py caches embeddings on disk, so each ask()
    then finds its query vector there: 2 embedding requests per run (corpus, questions), not 11."""
    if os.environ.get("GROUNDWORK_OFFLINE") != "1":
        from src import llm
        llm.embed(questions, "RETRIEVAL_QUERY")


def run(ask=ask, judge=judge, golden: Path = GOLDEN, results: Path = RESULTS) -> dict:
    spec = yaml.safe_load(golden.read_text(encoding="utf-8"))
    if ask is globals()["ask"]:                  # the real product, not a test's fake
        embed_questions_once([item["question"] for item in spec["items"]])
    rows, lines = [], []

    def say(line: str) -> None:
        print(line, flush=True)                        # as it happens: a run that dies still shows how far it got
        lines.append(line)

    for item in spec["items"]:
        result, graded = ask(item["question"]), []
        ok, why = passes(item, result, judge=judge and remembering(judge, graded))
        rows.append({"id": item["id"], "type": item["type"], "pass": ok, "why": why, "question": item["question"],
                     "status": result["status"], "answer": result["text"], "cited": result["cited"],
                     "sources": result["sources"], "note": result.get("note"),
                     "judge": {"score": graded[0][0], "reason": graded[0][1]} if graded else None})
        say(f"{'PASS' if ok else 'FAIL'}  {item['id']:<4} {item['type']:<9}  {item['question']}")
        for w in why:
            say(f"        {w}")
    passed = sum(r["pass"] for r in rows)
    report = {"passed": passed, "total": len(rows), "pass_rate": round(passed / len(rows), 2),
              "threshold": spec["threshold"], "judge_model": JUDGE_MODEL if judge else None, "items": rows}
    results.mkdir(parents=True, exist_ok=True)
    (results / f"{datetime.now():%Y-%m-%d-%H%M}.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    say("")
    say(f"{passed}/{len(rows)} passed · pass rate {report['pass_rate']:.2f} · threshold {spec['threshold']}")
    tell_github(lines, report)
    return report


def tell_github(lines: list[str], report: dict) -> None:
    """In GitHub Actions only: put the same lines on the run's summary page, and one annotation per failed
    item. The log of a run needs a sign-in to read; the summary page and its annotations do not."""
    if not os.environ.get("GITHUB_STEP_SUMMARY"):
        return
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
        f.write("### Golden set gate\n\n```\n" + "\n".join(lines) + "\n```\n")
    for row in report["items"]:
        if not row["pass"]:
            answer = " ".join(row["answer"].split())[:600]
            print(f"::error title=golden {row['id']} ({row['type']})::{'; '.join(row['why'])} || answer: {answer}")
    level = "notice" if report["pass_rate"] >= report["threshold"] else "error"
    print(f"::{level} title=golden set gate::{lines[-1]}")


NEEDED = {"OPENROUTER_API_KEY": "the chat chain and the judge", "GEMINI_API_KEY": "the embeddings"}


def missing_keys() -> list[str]:
    """Names only, never values. Offline needs none. Live needs both, with or without the judge:
    the chat chain's model ids are OpenRouter ids (docs/fallback-plan.md, "What the chain needs")."""
    if os.environ.get("GROUNDWORK_OFFLINE") == "1":
        return []
    return [name for name in NEEDED if not os.environ.get(name)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-judge", action="store_true")
    args = ap.parse_args(argv)
    missing = missing_keys()
    if missing:                                  # not a golden-set failure: say so, and do not run half the set
        for name in missing:
            print(f"::error title=golden set gate::{name} is not set ({NEEDED[name]}). "
                  "Add it under Settings · Secrets and variables · Actions, never in a file.")
        return 2
    try:
        report = run(judge=None if args.no_judge else judge)
    except Exception as error:                   # a bad key, no credit, an unknown model: name it, it is not a golden failure
        traceback.print_exc()
        print(f"::error title=golden set gate::the run stopped: {type(error).__name__}: {str(error)[:400]}")
        return 2
    return 0 if report["pass_rate"] >= report["threshold"] else 1           # NEW in Lab 9: the gate


if __name__ == "__main__":
    sys.exit(main())
