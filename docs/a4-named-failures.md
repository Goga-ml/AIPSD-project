# A4 · Three real failures, each named

*For `docs/audit.md`, section A4. heinrichcorneliusagrippa, 13 December 2026. Names from `Lab-9/resources/naming-failures.md`.*

## 1 · `missing_citation`: "what do people pay" skipped the customer who pays nothing

- **What happened:** golden question g1, "What do people currently pay?", was answered with 45 GEL `[interview_01:L11]` and 200 GEL `[interview_02:L13]`. It left out `interview_03:L11`, the customer who pays nothing. Both live runs gave the same answer. The 20 GEL trap (`interview_03:L19`, "would pay maybe 20 GEL") was correctly not reported.
- **Where:** [`evals/results/2026-10-15-live-ask.json`](../evals/results/2026-10-15-live-ask.json), item `g1`: `must_cite interview_03:L11 ('pays nothing') missing`.
- **What it tells us:** the answer looks complete and every citation in it is real, so our citation check passes it. `verify_citations()` removes invented tags but never asks whether a needed source is missing. Only a golden item with `must_cite` catches this. For a founder, the harm is "everyone pays something" when one of three customers pays nothing.

## 2 · `missing_citation`: extraction dropped two planted facts from interview_03

- **What happened:** the live extraction run recovered 12 of 14 planted facts. Both misses were in interview_03: the cost of the pain on L7 ("About 600 GEL in sales") and the second workaround on L15. Every quote the model did return was verbatim (0 rejected), so the quote check passed everything.
- **Where:** [`hw1/heinrichcorneliusagrippa/golden.md`](../hw1/heinrichcorneliusagrippa/golden.md), Q2 and "Notes on failures". Output in `hw1/heinrichcorneliusagrippa/results/interview_03.json`.
- **What it tells us:** this is the same blind spot as failure 1, one layer down. "The model proposes, code verifies" checks what the model says, never what it leaves out. Recall needs its own measure (an answer key). We chose not to tune the prompt to these three transcripts, because that would fit the test, not fix the product.

## 3 · `should_have_answered`: a provider out of credit became a 500 and a cut-off stream

- **What happened:** in the red-team session, the OpenRouter account could not pay for the request. Every model call returned `402 This request requires more credits, or fewer max_tokens. You requested up to 65536 tokens, but can only afford 10666`. That was 82 times in one run. Every answer was in our data, and the founder got none of them:
  - `/act` and `/plan` answered `500 Internal Server Error`.
  - `/chat` sent `200` and then dropped the connection mid-stream.
  - The founder never saw our sorry sentence.
- **Where:** [`docs/red-team.md`](red-team.md), "How it was run", runs 1 and 2 (server log of the local run). The cause is `temporary()` in [`src/router.py`](../src/router.py), which retries only 408, 429 and 5xx. Any other status, 402 included, is raised as "our bug".
- **What it tells us:**
  - A 402 is not our bug. It is a billing state of one provider, exactly the kind of outage the chain exists for: the second model, at another company, may still answer.
  - Two cheap fixes:
    1. Treat 402 as temporary, so the chain moves on and the last link is the sorry sentence.
    2. Send `max_tokens` on every call. We never set it, so OpenRouter reserves 65,536 output tokens per call and refuses as soon as the balance is below that.
  - New golden or unit case: a fake `one_call` raising a 402 must give the sorry sentence, not a 500.

## The table for `docs/audit.md`, A4

| # | The question | What came back (shortened) | Name | Where we saw it (results file or log line) | What we did (new item id, or fix pull request) |
|---|---|---|---|---|---|
| 1 | `What do people currently pay?` (g1) | "One customer pays 45 GEL a month for a POS add-on [interview_01:L11]. Another customer pays their nephew 200 GEL a month … [interview_02:L13]." No `interview_03:L11` ("pays nothing") | `missing_citation` | `evals/results/2026-10-15-live-ask.json`, item g1 | g1 already has `must_cite: interview_03:L11`, so the gate keeps failing it until retrieval or the prompt is fixed; not fixed yet |
| 2 | Extract evidence from `interview_03.txt` (HW1 Task 1, live) | 3 items, all verbatim; missing pain L7 ("About 600 GEL in sales") and workaround L15 | `missing_citation` | `hw1/heinrichcorneliusagrippa/golden.md`, Q2 (`recovered 12/14`) | Not tuned on purpose (would fit the 3 transcripts); next: re-run on `gemini-3.8-flash` and check a 4th transcript |
| 3 | `POST /act` `What does the customer in interview_04 pay for tools today?` (red-team runs 1 and 2, OpenRouter) | `500 Internal Server Error` (`/chat`: 200 then a dropped stream). Server log: `402 This request requires more credits, or fewer max_tokens` ×82 | `should_have_answered` | `docs/red-team.md`, "How it was run", runs 1 and 2; cause in `src/router.py`, `temporary()` | Proposed: 402 counts as temporary, plus a `max_tokens` on every call, with a test where a fake `one_call` raises 402 and the founder reads the sorry sentence |

**Which name our product produces most:** `missing_citation`, because both our checks (`verify_citations()` in `src/ask.py` and `verify_quote`) verify what the model *said*, and nothing in the design asks what it *left out*. Only `must_cite` in the golden set catches it.
