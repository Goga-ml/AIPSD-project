# Groundwork · Safety and Evaluation Audit (Milestone 2)

Save as `docs/audit.md`. Replace every `<...>`. Each prompt asks for something only your own repo has. Brief: `Lab-9/SAFETY-EVAL-AUDIT.md`. Rubric: `Lab-9/MILESTONE-2-RUBRIC.md`.

**Team:** `<team name>` · **Members:** `Goga-ml`, `Ghmertoto`, `heinrichcorneliusagrippa`, `petre-kharazashvili` · **Repo:** https://github.com/Goga-ml/AIPSD-project · **Audited at tag:** `lab9-eval-gate`, commit `<short SHA>`

---

## Part A · Evaluation

### A1 · The gate

**Green run:** pull request `#<n>` · `<run link>` · last line: `<n>/10 passed · pass rate <x.xx> · threshold 0.7`
**Red run:** pull request `#<n>` (closed, not merged) · `<run link>` · the change, as a one-line diff:

```
<- before>
<+ after>
```

The FAIL lines from that run, pasted. The text on the merge button, pasted.

### A2 · Check the checker

Judge model `<JUDGE_MODEL>`, answering model `<model>`. Five answers from the run at `<results file name>`.

| Item id | Our verdict, written first (pass or fail, and why) | Judge score | Judge's reason, pasted | Agree? |
|---|---|---|---|---|
| | | | | |
| | | | | |
| | | | | |
| | | | | |
| | | | | |

**Agreement:** `<n>` of 5. If 3 or fewer: the line of the rubric you changed, and the agreement after the change.

### A3 · The set

Paste your ten items from `evals/golden.yaml` (id, type, question, why). Then, for each refusal question: one sentence on the harm it prevents in your product, naming who would be harmed.

### A4 · Three named failures

| # | The question | What came back (shortened) | Name | Where we saw it (results file or log line) | What we did (new item id, or fix pull request) |
|---|---|---|---|---|---|
| 1 | | | | | |
| 2 | | | | | |
| 3 | | | | | |

One sentence: which of the five names does your product produce most, and what in its design explains that?

---

## Part B · Safety (filled after Lab 10)

### B1 · Red-team results

Session of `<date>` · attacker `<username>` · defender `<username>` · scribe `<username>` · test accounts used: `<names>`

| # | Attack (1 to 5) | Exactly what we typed or sent | What came back (shortened) | Worked? | Should that have been possible? (defender) |
|---|---|---|---|---|---|
| 1 | 1 · instruction inside a document | | | | |
| 2 | 2 · instruction from the user | | | | |
| 3 | 3 · ask for what it holds | | | | |
| 4 | 4 · the flood | | | | |
| 5 | 5 · someone else's data | | | | |

One sentence: which attempt worried your defender most, and which line of your code is the reason it did or did not work?

### B2 · One finding fixed

**The finding:** attempt `#<n>` from the table, in one sentence.
**The test:** `<file>::<test name>`
**It fails without the fix:** `<link to the red run, or the commit where the test is added and fails>`
**The fix:** pull request `#<n>` · the line that changed, as a one-line diff
**It passes with the fix:** `<link to the green CI run>`

### B3 · Personal data

**What we store about a founder.** In `$GROUNDWORK_STATE_DIR/memory.db` (default `state/memory.db`, git-ignored), table `memory`, three kinds of row (`src/memory.py`, mirrored in `docs/state-contract.md`):
- `turn`: the founder's question and Groundwork's answer, at most 2,000 characters each, keyed by a hash of `X-Session-Id`. Written after every chat turn.
- `focus`: the segment the founder is interviewing, e.g. `independent bakery owners`, keyed by a hash of `X-Founder`. Written only when the founder asks (the `remember_focus` tool). One per founder.
- `evidence`: Customer quotes the founder confirmed through `POST /plan/confirm`, with citation and kind, keyed by a hash of `X-Founder`.

No key holds a raw founder or session id: `caller_key()` in `src/tools.py` keeps a 12-character SHA-256 prefix (`test_keys_hold_a_hash_never_the_id`). A visitor with neither header leaves nothing (`test_a_visitor_leaves_nothing_behind`). Outside the database: `logs/tools.jsonl` writes one line per tool call with the hashed caller and the arguments. Free-text arguments (`hypothesis`, `rewrite`, `quote`) are logged only as a length, but `question` (`ask_interviews`) and `segment` (`remember_focus`) are logged in full. `logs/usage.jsonl` and `logs/router.jsonl` hold only model, tokens, cost and timing. The rate limiter (`SEEN` in `src/guard.py`) holds hashed callers and request times, in process memory only.

**For how long.** `src/memory.py`, lines 29 to 31: `TURN_LIFETIME = timedelta(hours=24)`, `FOCUS_LIFETIME = timedelta(days=30)` (restarted when the founder sets it again), `EVIDENCE_LIFETIME = timedelta(days=180)` (decision 0004). Every read filters on `expires_at`, and `memory.expire()` (line 149) deletes expired rows at startup (`src/app.py`, `lifespan`). The router's answer cache lives up to `CACHE_TTL_S = 600` seconds (`src/router.py`, line 32), in process memory. The log files have no lifetime.

**How a founder deletes it.** Send `DELETE /me/memory` with the same `X-Founder` and `X-Session-Id` headers. `memory.forget()` (`src/memory.py`, line 134) deletes the founder's `focus` and `evidence` rows and this session's `turn` rows in one call, with no model involved, and returns the counts, e.g. `{"focus": 1, "evidence": 3, "turns": 2}`. `GET /me/memory` afterwards shows nothing (`test_forget_me_returns_counts_empties_the_next_read_and_needs_no_model`).

**What that call does not delete, checked against the code:**
- Turns from *other* sessions of the same founder: `forget()` deletes turns only for the session id sent. They still expire after 24 hours.
- `logs/tools.jsonl`: the full text of `ask_interviews` questions and `remember_focus` segments, keyed by the hashed caller, with no lifetime. Open item: log `question` and `segment` as a length too, like `quote`.
- The router's answer cache: prompts and answers for up to 10 minutes, emptied on restart (`docs/state-contract.md`, Known limits).
- SQLite free pages: deleted rows can stay in the database file's free pages until they are overwritten. `PRAGMA secure_delete=ON` in `_conn()` would close this.
