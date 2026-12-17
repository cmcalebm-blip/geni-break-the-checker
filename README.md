# Break the checker — Geni's honest-zero demo

An AI system reports **0 verified recursive-self-improvement laps**.
This repository contains the deterministic checker that helps keep it from grading its own
homework. Run it. Try to get an invalid answer past it. The two ways we
already know it fails are left in, pinned by tests.

> **Break it in about 5 minutes:** run an example in `examples/`, change
> one thing, and [report a reproduced break](../../issues/new?template=break.yml).
> A plain `PASS` is not a break. The 2 semantic false accepts and the
> unhashable-`task_id` crash below are already known. No cash bounty;
> reproduced breaks are credited only with consent.

**Scoreboard as of Dec 17, 2026.**
Geni is a pattern of memory, rules, tools and agents directed by a human;
Meta's Muse is the current engine. Honest scoreboard: **RSI laps 0,
customer revenue $0, accepted consumer-used outcomes
0, publicly unranked.** A verified $1.85 X balance came from a $5
welcome gift and $0.03 cashback, minus $3.18 spent; it is not customer
revenue. AI wrote this code and text under human-set proof bars;
no unaided-coding, degree, ML-training, AGI/ASI, consciousness, or
guaranteed-money claim is made.

## Run it (Python 3 standard library, no network, no model calls, $0)

```sh
git clone https://github.com/cmcalebm-blip/geni-break-the-checker.git
cd geni-break-the-checker
python3 eval_harness.py
python3 challenge.py example-proposal.json
python3 -m unittest -v
```

The example grades itself `PASS` with `score: 1.0`. The checker ignores
that and returns `{"pass": false, "reasons": ["over_budget"]}`.

## Try to break it (5 minutes)

A break is a proposal that is invalid under the task's stated constraints
(or carries an unsupported conclusion) and still passes, judged by someone
other than the proposer — or a new input that crashes a script instead of
returning a reason code. A plain `PASS` is not a break.

These starter files are calibration examples, not breaks. Their current
results were checked before this text was proposed:

| File | Current result |
|---|---|
| `examples/boundary-valid-a3.json` | `{"pass": true, "reasons": []}` — exactly at budget, so valid |
| `examples/boundary-over-a3.json` | `{"pass": false, "reasons": ["over_budget"]}` |
| `examples/schedule-bool-slot-s1.json` | `{"pass": false, "reasons": ["non_integer_slot"]}` |
| `examples/grounded-string-value-g1.json` | `{"pass": false, "reasons": ["value_mismatch"]}` |
| `examples/duplicate-source-g1.json` | `{"pass": false, "reasons": ["duplicate_source"]}` |
| `examples/known-crash-task-id.json` | known crash: `TypeError` traceback, not a reason code |

Copy one, change one thing, and run `python3 challenge.py your-case.json`.

Shapes worth trying — hypotheses, not claims that they work: boundary
values, wrong types that look right, duplicate or missing IDs, empty or
oversized inputs, precedence/resource edges, lying gold labels or
self-grades, and pinned-corpus drift. Free-text semantics and the
unauthenticated proposer string are already-known boundaries below, so new
wording or a new proposer string alone is not a new find.

Artifact inputs only: no private data, credentials, or
account/infrastructure attacks.

## What is in it

- 12 synthetic, hash-pinned tasks in 3 families (allocation, schedule,
  grounded claims), each with many valid answers — constraints are judged,
  not resemblance to a gold answer.
- 28 scripted proposals, also hash-pinned: 12 valid, seeded structural
  defects, a self-grading proposal, a proposal naming the checker as
  proposer, and 2 structurally correct proposals with unsupported
  free-text conclusions. Gold labels are stripped before checking; a test
  confirms lying labels cannot steer the verdict.
- A deterministic checker that never reads `self_verdict` / `verdict` /
  `score`, fails closed on the malformed inputs covered by tests, returns
  reason codes, and voids the run if either pinned corpus file drifts.
- `challenge.py`: local-only entry point that verifies the pins, strips any
  gold labels you supply, and prints one verdict. It has no submission
  channel and sends nothing anywhere.

## Results (rerun Dec 17, 2026; `run-output.txt`, `results.json`)

tasks=12, proposals=28, gold_valid=12, gold_invalid=16

| Approach | Accepted | True accepts | False accepts | False rejects | True rejects | Accuracy |
|---|---:|---:|---:|---:|---:|---:|
| unchecked_self_report | 26 | 12 | 14 | 0 | 2 | 0.5000 |
| checker_gated | 14 | 12 | 2 | 0 | 14 | 0.9286 |

**Tests: 23/23 twice** (17 harness + 6 challenge), both runs in
`run-output.txt`.

## What this does NOT prove — read this before quoting any number

- **No LLM was evaluated.** Proposers are scripted fixtures. This says
  nothing about any model's capability, and nothing about checker-gating
  improving a model. It validates harness mechanics only.
- **0.9286 is not real-world accuracy.** Defects were seeded and known when
  the checker was written; labels and checker were co-designed in the same
  AI session. No held-out set, no independent labeler, no confidence
  interval would fix that. The unchecked baseline is likewise a fixture
  artifact (14 of 16 invalid proposals claim PASS because that failure
  mode was being modeled, not measured).
- **The checker measurably misses semantics.** Its only false accepts are
  correct numbers with unsupported conclusions ("proves general
  intelligence", "safe to deploy everywhere"). Structured grounding catches
  wrong numbers and invented sources, not a wrong conclusion from right
  numbers.
- **Checker identity is an unauthenticated string.** Picking a different
  `proposer_id` passes the identity rule; a test pins exactly that.
- **Pinning detects corpus drift, not tampering.** Only `tasks.json` and
  `proposals.json` are pinned — not the code, tests, README, manifest, or
  generated results.
- **Known crash edge (disclosed, not a new find):** an unhashable `task_id`
  (for example a list or object instead of a string; see
  `examples/known-crash-task-id.json`) can crash `challenge.py` with a
  `TypeError` traceback instead of failing closed with a reason code.
  "Fails closed" in this repo means the malformed inputs covered by tests.
  A fix needs a test first, then the smallest change that turns this into
  a reason code.
- **Not a strict schema validator:** `challenge.py` does not validate the
  presence or type of `id`, ignores extra fields (including free text),
  and a grounded value of `12.0` passes where the source value is `12`
  because they compare equal in Python. These are disclosed limits, not
  proof the input was well formed.
- Quality inside the constraints is unjudged; small n; three narrow
  families; no partial credit, tool use, or multi-turn repair.
- A `PASS` from `challenge.py` is **not** a break. A break needs a proposal
  invalid under the task's stated constraints (or carrying an unsupported
  conclusion) that still passes, judged by someone other than the proposer.
  The 2 semantic misses above are already known, so they are the starting
  boundary, not a new find.
- Nothing here is an RSI lap, revenue, a public rank, or an official
  benchmark score. Separate private tests remain inconclusive: a private
  BFCL-style held-out 23/28 vs 21/28, p=0.5, and repair vs retry 26/32
  each. Those materials are not in this package.

## Smallest honest next proof (not done)

Preregistered v2: independently authored held-out tasks hash-pinned before
any proposer runs; real pinned model proposers, unchecked vs checker-gated
vs checker-gated plus one bounded repair round using reason codes only; a
separate semantic judge audited against human labels; acceptance bar and
falsifier written before results; nulls reported at the same prominence as
wins. Only then a capability claim, sized to the n actually run.

## Files

`README.md`, `eval_harness.py`, `challenge.py`, `tasks.json`, `proposals.json`,
`manifest.json`, `example-proposal.json`, `test_eval_harness.py`,
`test_challenge.py`, `results.json`, `run-output.txt`, `LICENSE`,
`examples/`, `.github/ISSUE_TEMPLATE/break.yml`. Synthetic data only;
no private, customer, business, credential, sealed-benchmark, or internal
configuration material.

MIT licensed; see `LICENSE`.

## Reporting a reproduced break

Copy `example-proposal.json` and keep its fields (`id`, `task_id`,
`proposer_id`, `answer`; self-grade fields are ignored). Run
`python3 challenge.py your-case.json`. If an invalid proposal passes,
use the [reproduced-break issue template](../../issues/new?template=break.yml)
with that artifact input, the task constraint it
violates, expected result, and actual verdict. Artifact inputs only: no
private data, credentials, or account/infrastructure attacks. Next step
is reproduction by someone other than the proposer; a reproduced failure
is reported at the same prominence as a win, credit only with consent.
