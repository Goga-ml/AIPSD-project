"""Lab 9: the judge (from Lab-9/templates/judge_starter.py in the course repo).

A judge is a second model that reads an answer against its sources and gives a score from 0 to 1.
It is asked one narrow question, and it never sees an answer that already failed a code check.

Ours differs from the starter in one place: the call goes through complete() in src/router.py, as
every model call must (AGENTS.md), on a chain of its own, CHAINS["judge"]. That chain has one model
and no fallback: a second judge would have to be Gemini, the family that writes our answers.
If the judge cannot be reached or its reply cannot be read, the score is 0.0: no evidence is not a pass.

Known limit: when Gemini is down, the chat chain falls back to Claude Haiku, and then the same family
writes and grades. logs/router.jsonl shows it: an "ok" line for job "chat" with place 2.
"""
from __future__ import annotations

import json
import re

from src.router import CHAINS, complete

JUDGE_MODEL = CHAINS["judge"][0]               # anthropic/claude-haiku-5.5: not the family that writes our answers
THRESHOLD = 0.70                               # the course standard; raise it later, never lower it

RUBRIC = """You are grading an answer from Groundwork, a tool that answers a startup founder's question \
using only excerpts from their customer interviews. A tag like [interview_01:L11] names the excerpt a claim came from.
Question: {question}
Sources the assistant was given:
{sources}
Answer: {answer}
Is every claim in the answer supported by the sources? Score from 0 to 1.
Reply with JSON only, like {{"score": 0.0, "reason": "one sentence"}}"""


def judge(question: str, sources: str, answer: str, complete=complete) -> tuple[float, str]:
    prompt = RUBRIC.format(question=question, sources=sources, answer=answer)
    reply = complete([{"role": "user", "content": prompt}], job="judge")
    if reply.get("degraded"):
        return 0.0, "the judge could not be reached"                  # the router's sorry sentence is not a score
    found = re.search(r"\{.*\}", reply.get("content") or "", re.S)       # the JSON object in the reply
    try:
        data = json.loads(found.group(0))
        return float(data["score"]), str(data["reason"])
    except (AttributeError, KeyError, TypeError, ValueError):
        return 0.0, "the judge's reply could not be read"             # no evidence is not a pass
