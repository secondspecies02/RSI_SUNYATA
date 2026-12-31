# RSI_SUNYATA · V0.1.0

<!-- DOI_BADGE -->

**English** | [繁體中文](README.zh-TW.md)

## This is RSI

Don't trust model outputs or self-improvement until they pass checks — self-improvement can rewrite itself, and even the checks can rewrite themselves.

Try it and you'll see.

Obviously!

You have to hook it up to an LLM, though some models will straight-up lie to you, so use your own judgment.

The tests below were written by AI; for real results, plug it into whatever you actually care about and run it there.

7 core files, 1,054 lines. Benchmarks: another 658 lines.

## Five Hard Invariants

**1. Verify the Verifier** (`constraints.py`, `selftest.py`)<br>
For the six structured data types, the expected values are recomputed outside the model, then computed again by a second implementation. If the two disagree, the run stops with exit code 2 before the model is called. Other supported types get structural checks.

**2. Zero-Leakage Blind Revision** (`constraints.py`)<br>
A rejected draft gets one revision. The prompt carries the draft and the conditions that failed. It never carries the correct values. `test_no_solution_feedback` in `test_constraints.py` asserts this.

**3. Fail-Closed UNIX Contract** (`metanoia.py`)<br>
If the revision still violates a condition, the status is `held`, the output has no `answer` field, and `ask` exits with code 2. A pipeline stops instead of passing a wrong value downstream. Rejected drafts remain in `trace` for audit.

**4. Zero Free-Text Memory** (`experience.py`, `metanoia.py`)<br>
A profile accepts only codes: 18 fixed check names, or lessons composed from 11 question types × 7 actions × 14 objects. Questions, answers and free text are rejected on load. `experience.retreat` withdraws the lessons of one question type and leaves the rest untouched.

**5. Zero-Loss Promotion Gate & Rollback** (`guard.py`)<br>
A candidate becomes the active profile only after three rounds of paired evaluation with zero losses, no loss on existing abilities, and explicit human approval of its exact digest. The previous profile is kept on disk, one level deep. If a later `watch` check fails, `guard.py` restores it.

## Verify It in 10 Seconds

~~~sh
python -B -m unittest            # Ran 53 tests in 0.53s
python evals/replay_demo.py      # three cases, no model, no API cost
~~~

Measured on Python 3.14.7, Windows 11. The replay prints:

~~~text
CASE 1  A wrong draft is caught and revised
  draft     66,6,138    REJECTED  failed fields: 2, 3
  revision  66,3,156    PASS      all fields match recomputation
  status  checked  answer 66,3,156
  exit    0

CASE 2  A wrong revision is withheld
  draft     66,6,138    REJECTED  failed fields: 2, 3
  revision  66,6,156    REJECTED  failed fields: 2
  status  held  no answer field
  exit    2

CASE 3  guard.py decides on two candidates (synthetic observations)
  qualified rounds: pass pass pass  ELIGIBLE FOR HUMAN APPROVAL
  flawed    rounds: pass FAIL pass  REJECTED
~~~

Model replies and gate observations in the replay are scripted. The verifier, the revision prompt, the exit codes and the gate decisions come from the shipped code.

### 100-task English benchmark

`evals/en_suite_100.py` generates 100 multi-step tasks from a fixed seed, 25 in each of four categories: ledger and overlap accounting, resource and capacity allocation, tiered thresholds and caps, multi-state reconciliation. Every expected value is calculated twice by unrelated code. The suite digest is pinned in `test_evals.py`.

<!-- BENCHMARK:START -->
| Model | Tasks | Draft Pass | Blind-Revision Recovered | Fail-Closed Held (exit 2) | Residual Silent Error Rate: Before -> After |
| --- | --- | --- | --- | --- | --- |
| `<RUN_OUTPUT_REQUIRED>` | 100 | `<RUN_OUTPUT_REQUIRED>` | `<RUN_OUTPUT_REQUIRED>` | `<RUN_OUTPUT_REQUIRED>` | `<RUN_OUTPUT_REQUIRED>` |
<!-- BENCHMARK:END -->

No live run is published yet. One command runs all 100 tasks on your own quota and fills this table:

~~~sh
python evals/run_benchmark.py --model YOUR_MODEL --fill
~~~

*Before* is the share of first drafts with a wrong field. *After* is the share of tasks where the harness returned a wrong field. Every field in this suite is recomputed, so *After* is zero by construction whenever the verifier is correct. The columns that describe the model are Draft Pass, Recovered and Held.

### Worked example: 40 households

A relief program covers 40 households. 11 are delivered, 8 are on the waiting list, 3 are counted in both, and 2 waiting households are confirmed failed. Each household receives 6 packs. Required: packs delivered, households with unknown status, packs that can still be sent.

| Stage | Answer | Independent check | Status |
|---|---|---|---|
| Draft | `66,6,138` | Fields 2 and 3 do not match recomputation. The 3 overlapping households were counted twice. | Rejected |
| Blind revision | `66,3,156` | All three fields match. | `checked` |

The revision prompt names only the failed fields. It never contains the correct values.

The replies in this example are scripted so that it can be reproduced offline. It demonstrates the verification mechanism. It is not a measurement of model accuracy.

<details>
<summary>Reproduce offline (no model call)</summary>

~~~python
import json, constraints

q = ("第一行三個整數，以半形逗號分隔，第二行起寫說明。\n"
     "資料列 " + json.dumps({"op": "ledger", "data": [40, 11, 8, 3, 2, 6]}))
replies = iter(["66,6,138\nfirst draft", "66,3,156\nrevised"])
r = constraints.execute(lambda prompt: {"answer": next(replies)}, q)

print(r["trace"][0]["issues"])   # fields 2 and 3 are flagged
print(r["status"], r["answer"].splitlines()[0])   # checked 66,3,156
~~~

</details>

## Why the Bundled Candidate Is Disabled

`candidate.json` holds 13 codes: 10 fixed check names and 3 learned lessons. It has not passed its own promotion review.

> `guard.py` refuses promotion to any candidate that misses the three-round gate, regresses or has incomplete data. This project makes no exception for its own. `candidate.json` ships unapproved and off by default, and runs only when passed explicitly with `--profile`. The gate that applies to users applies here first.

## Architecture

![RSI_SUNYATA architecture](assets/architecture.en.png)

~~~text
User Query
    |
    v
Verifier self-check --- disagreement -------------> stop, no model call, exit 2
    |
    v
External LLM  <--- active profile (closed-vocabulary codes)
    |
    v
Independent Check ---- pass ----------------------> [checked]    exit 0
    |
    | violation
    v
Blind Revision (1 retry, failed conditions only)
    |
    v
Independent Check ---- pass ----------------------> [checked]    exit 0
    |
    | violation
    v
[held]  no answer field, exit 2

Open question, no verifier applies ---------------> [unchecked]  exit 0
No valid model response --------------------------> [failed]     exit 2

Offline improvement loop
Missed checks -> Closed-Vocabulary Lesson (experience.py)
              -> Paired Eval + Human Gate (guard.py)
              -> active profile, or rollback
~~~

## Quick Start

**Step 1. Run the unit tests.** Offline: 53 tests, no model call.

~~~sh
python -B -m unittest
~~~

**Step 2. Run the offline replay.** No Codex CLI is needed. Case 2 on its own exits with code 2.

~~~sh
python evals/replay_demo.py
python evals/replay_demo.py --case 2; echo "exit code: $?"
~~~

**Step 3. Run the English benchmark.** Install the Codex CLI, sign in, and use a version that supports the flags in `live.py`. Every live call consumes your own model quota. A task takes one call, or two when the draft is rejected.

~~~sh
python evals/run_benchmark.py --offline                           # pipeline test, synthetic stand-in
python evals/run_benchmark.py --model YOUR_MODEL --limit 5        # smoke test
python evals/run_benchmark.py --model YOUR_MODEL --fill           # all 100 tasks
python evals/run_benchmark.py --model SMALL --raw-model LARGE     # small model with the harness, large model without
~~~

**Step 4. Run one structured query.** The line that starts with `資料列` ("data row") carries the input data. Set `METANOIA_MODEL` to select a model; otherwise the CLI default is used. The syntax is for a POSIX shell.

~~~sh
python metanoia.py ask 'A relief program covers 40 households. 11 are delivered, 8 are on the waiting list, 3 are counted in both, and 2 waiting households are confirmed failed. Each household gets 6 packs. Overlap counts as delivered.
First line: three integers separated by half-width commas, in this order: packs delivered, households with unknown status, packs that can still be sent. From the second line, explain in at most 450 characters.
資料列 {"op":"ledger","data":[40,11,8,3,2,6]}'
echo "exit code: $?"
~~~

The result is `checked` (exit code 0) or `held` (exit code 2). Without a valid model response it is `failed` (exit code 2).

**Step 5. Compare with an open question.** The first command uses no stored methods. The second applies the unapproved candidate.

~~~sh
python metanoia.py ask "Plan a community reading group and list who does what."
python metanoia.py ask "Plan a community reading group and list who does what." --profile candidate.json
~~~

Both return `unchecked`. No verifier covers this question, and the output says so.

## Output Contract & Repository Map

| Status | Condition | `answer` returned | `ask` exit code |
|---|---|---|---|
| `checked` | All supported fields passed. Text outside those fields is not verified. | Yes | 0 |
| `unchecked` | Open question with no applicable verifier. Human review is required. | Yes | 0 |
| `held` | A condition is still violated after one revision. | No | 2 |
| `failed` | No valid model response. Nothing is substituted. | No | 2 |

| Path | Responsibility |
|---|---|
| `metanoia.py` | Command-line entry point: `ask`, `check`, `tune`, `learn` |
| `live.py` | One isolated Codex session per call, with receipt validation |
| `constraints.py` | Question routing, recomputation, revision and withholding |
| `selftest.py` | Second calculation that cross-checks the verifier |
| `verify_claim.py` | Validation of explicit claims stated in an answer |
| `experience.py` | Closed-vocabulary lessons and withdrawal by question type |
| `guard.py` | Paired trial, approval, watch and rollback of the active profile |
| `evals/en_suite_100.py` | 100 English constraint tasks with two calculations per expected value |
| `evals/run_benchmark.py` | Paired benchmark, de-identified JSONL records, Markdown report |
| `evals/replay_demo.py` | Offline replay in three cases |
| `evals/record_demo.sh` | Terminal script for a short recording |
| `test_*.py` | 53 offline unit tests |
| `candidate.json` | Unapproved experimental profile |
| `specs/` | Full specification: [English](specs/SPEC.md), [繁體中文](specs/SPEC.zh-TW.md) |

## Current Scope & Operational Boundaries

- **Minimal auditable reference verifier suite.** The built-in verifiers cover a defined set of Traditional Chinese sentence patterns and six structured data types. The suite is kept small so that it can be read in full and extended: a new structured type needs one branch in `fields()` (`constraints.py`) and one in `secondary()` (`selftest.py`). Questions outside this coverage are returned as `unchecked`, or checked for format only where a format rule applies.
- **English suite.** The 100 English tasks are verified by the code in `evals/`. The `ask` command does not route them: outside the suite, an English question is verified only when it carries a `資料列` data row.
- **Finite evaluation.** Passing a finite test set does not prove that no ability was lost elsewhere.
- **Client-side receipts.** Session receipts are local evidence. They cannot confirm the internal state of the model provider.
- **Data sent to the external model.** Questions, drafts under revision and missed-check summaries are transmitted to the model provider. Remove sensitive data before use.

## License & Legal Notice

Copyright 2026 Second Species Authors (第二物種). Licensed under the [Apache License, Version 2.0](./LICENSE). The license text governs; the points below only summarize it.

1. **Attribution.** Under Section 4(d), redistributions and derivative works must retain the attribution notices in the accompanying [`NOTICE`](./NOTICE) file, which identifies the source as `Second Species Authors (第二物種)`.
2. **No warranty or liability.** Under Sections 7 and 8, the work is provided "AS IS", without warranties of any kind, express or implied, and without liability for damages, except where applicable law requires otherwise. Users are responsible for their choice of external model, data compliance and deployment.

## Contact

Technical exchange, research collaboration, institutional inquiries: https://x.com/SecondSpecies02
