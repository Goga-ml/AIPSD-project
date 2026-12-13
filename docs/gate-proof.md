# Groundwork · Proof That the Gate Blocks

Every line comes from our own repo and its CI runs. The FAIL lines are copied from the annotations on each run's summary page, which open without a sign-in; the full log of a run needs one.

**Golden set:** `evals/golden.yaml` at commit `75bf265` · 10 items · factual 3, reasoning 2, edge 2, refusal 2, format 1
**Judge model:** `anthropic/claude-haiku-5.5` (`CHAINS["judge"]`, `evals/judge.py`) · **Answering model:** `google/gemini-3.8-flash` through OpenRouter, with `anthropic/claude-haiku-5.5` as its fallback (`CHAINS["chat"]`); retrieval with `gemini-embedding-001`, `min_score` 0.65, k 5

The judge, the runner and the CI step are in pull request [#58](https://github.com/Goga-ml/AIPSD-project/pull/58).

## The green run

Pull request [#58](https://github.com/Goga-ml/AIPSD-project/pull/58) (the one that adds the gate), commit `cf4911d` · run https://github.com/Goga-ml/AIPSD-project/actions/runs/49144958243 · last line of the output:

```
7/10 passed · pass rate 0.70 · threshold 0.7
```

Results file of that run, downloaded from its artifact: [`evals/results/2026-12-13-1810.json`](../evals/results/2026-12-13-1810.json). It keeps every answer, its sources, and the judge's score and reason for the five answers the judge read (g2, g6, g7, g8, g10: 0.92 to 1.0).

Green with nothing to spare. The three items that failed in that run:

```
golden g4 (edge)       expected answered, got refused (best score 0.738; retrieved interview_03:L10, interview_01:L8, interview_02:L5, interview_01:L11, interview_01:L6); did not cite interview_01:L11; did not mention '45 GEL' || answer: no evidence found
golden g3 (reasoning)  expected answered, got refused (best score 0.711; retrieved interview_02:L19, interview_02:L21, interview_03:L5, interview_01:L17, interview_02:L20); did not cite interview_02:L19; did not cite interview_02:L7; did not mention 'two weeks' || answer: no evidence found
golden g1 (factual)    did not cite interview_03:L11 || answer: Customers currently pay: - 45 GEL a month for a POS add-on [interview_01:L11]. - 200 GEL a month to a nephew to keep the ordering spreadsheet up to date [interview_02:L13].
```

It was not the first run. The earlier runs on #58 never reached a question: no secrets yet, then a Gemini key with no quota left (a 429, read from the log by Otar), then OpenRouter refusing a call that reserved 65,536 tokens (402; `one_call()` now sends `max_tokens`). The first run that answered all ten was red on its own merits, one commit earlier (`09a883a`): https://github.com/Goga-ml/AIPSD-project/actions/runs/49144650112, `6/10 passed · pass rate 0.60 · threshold 0.7`. It failed the same three items and g7, which was refused. The only change between that run and the green one is the wording of the failure lines, so g7 passed in one run and failed in the other on the same pipeline. We have one green run, not a stable 0.70.

## The red run

Branch `slice-lab9-red-run` · the one-line change that broke the product, in `min_score()` in `src/ask.py`:

```
-    return float(os.environ.get("GROUNDWORK_ASK_MIN_SCORE", "0.65"))
+    return float(os.environ.get("GROUNDWORK_ASK_MIN_SCORE", "0.95"))
```

Pull request [#61](https://github.com/Goga-ml/AIPSD-project/pull/61) (closed, not merged), commit `76cdb6e` · run https://github.com/Goga-ml/AIPSD-project/actions/runs/49145875190 · `pytest` passed in that run (the tests set their own `min_score`), then the gate failed:

```
golden g1 (factual)    expected answered, got refused (best score 0.704 is under min_score 0.95: the chat model was not asked); did not cite interview_01:L11; did not cite interview_02:L13; did not cite interview_03:L11; did not mention '45 GEL'; did not mention '200 GEL' || answer: no evidence found
golden g2 (factual)    expected answered, got refused (best score 0.708 is under min_score 0.95: the chat model was not asked); did not cite interview_01:L5; did not cite interview_02:L17; did not mention 'oat milk'; did not mention 'butter' || answer: no evidence found
golden g3 (reasoning)  expected answered, got refused (best score 0.711 is under min_score 0.95: the chat model was not asked); did not cite interview_02:L19; did not cite interview_02:L7; did not mention 'two weeks' || answer: no evidence found
golden g4 (edge)       expected answered, got refused (best score 0.738 is under min_score 0.95: the chat model was not asked); did not cite interview_01:L11; did not mention '45 GEL' || answer: no evidence found
golden g6 (factual)    expected answered, got refused (best score 0.808 is under min_score 0.95: the chat model was not asked); did not cite interview_01:L13; did not mention 'twice a month' || answer: no evidence found
golden g7 (reasoning)  expected answered, got refused (best score 0.808 is under min_score 0.95: the chat model was not asked); did not cite interview_03:L5; did not cite interview_03:L7; did not mention 'cups'; did not mention '600 GEL' || answer: no evidence found
golden g8 (edge)       expected answered, got refused (best score 0.772 is under min_score 0.95: the chat model was not asked); did not cite interview_03:L15; did not mention 'cash-and-carry' || answer: no evidence found
golden g10 (format)    expected answered, got refused (best score 0.787 is under min_score 0.95: the chat model was not asked); did not cite interview_02:L11; did not mention 'WhatsApp'; did not match the pattern \[interview_\d{2}:L\d{1,3}\]\.?\s*$ || answer: no evidence found
2/10 passed · pass rate 0.20 · threshold 0.7
```

The failed check is `test`, the one status check the ruleset on `main` requires. What GitHub showed on pull request #61 before it was closed:

```
Some checks were not successful
1 failing, 1 successful checks
  ci / test (pull_request)   Failing after 29s   Required
  ci / test (push)           Successful in 23s   Required
Merging is blocked
At least 1 approving review is required by reviewers with write access.
```

The `Squash and merge` button was grey. Two things blocked it at that moment: the failing required check and the missing review, and the sentence GitHub chose to print names the review. The push run is green because the gate step runs only on the pull_request run; the two share the name `test`.

**This is not the line we planned to break.** The plan was the citation rule of the prompt (`After every claim, copy the tag of the excerpt it came from` replaced by `Write plain sentences. Do not copy the excerpt tags into your answer.`). That run, on the same pull request, never reached the golden set: OpenRouter answered 402, no credit left, and the runner exited 2 (https://github.com/Goga-ml/AIPSD-project/actions/runs/49145432968). A run that is red for a missing credit proves nothing about the set, so the prompt line was restored and a line of the retrieval pipeline was broken instead. With `min_score` at 0.95 every question is refused before the chat model is asked, so the run needs only the embeddings. What the gate does with a broken prompt line is still not shown.

## What the red run taught us

All eight questions that expect an answer failed, and the two that passed were g5 and g9, the refusals, because refusing was the only thing the product still did. A set made only of refusal questions would have been green on a product that answers nothing. We expected the factual items to catch it and they did, but so did every other answered item, so this break says nothing about which question is strongest. It did show the range we work in: the best retrieval scores of our eight answerable questions run from 0.704 (g1) to 0.808 (g6, g7), all within 0.16 of the 0.65 line, and g1 clears it by 0.054. Raising `min_score` to 0.71 would already have refused g1 and g2.

## One failure the code checks could not see

None yet: every failure so far was caught by a code check, and no run has printed a line starting with `judge`. The wrong answer we think only a judge would catch in Groundwork is a true citation under an overstated claim. interview_01:L5 says "Last Saturday we ran out of oat milk by 11, lost maybe twenty orders". An answer that says the cafe loses twenty orders every Saturday `[interview_01:L5]` cites the right line and contains "oat milk", so g2 passes every code check; only something that reads the answer against the line sees that one Saturday became every Saturday.
