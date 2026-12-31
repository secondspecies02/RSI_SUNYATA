# RSI_SUNYATA · V0.1.0

<!-- DOI_BADGE -->

**English** | [繁體中文](README.zh-TW.md)

## This is RSI

Don't trust a model's output or a claimed improvement until it passes verification. The process of self-improvement can itself improve. So can the way we verify it.

Try it and you'll see.

Obviously!

You have to hook it up to an LLM, though some models will straight-up lie to you, so use your own judgment.

AI wrote the tests below. For real results, plug it into whatever you actually care about and run it there.

## What changes with experience in this version?

To see how this version approaches recursive self-improvement (RSI), trace a single error through two questions. How does the system catch it this time? What will it do differently on the next problem?

Take double-counting households. `constraints.py` flags the incorrect fields in this answer. To change the advice given on a future problem, feed independently scored misses to `learn`. Run this Python snippet from the repository root to see the prompt change.

~~~python
import metanoia as m

for misses in (1, 3):
    profile = m.learn({"ledger": [misses, 10]})
    print(misses, profile, m.routed(m.render(profile), "ledger"))
~~~

These counts are illustrative. One miss in ten produces `[]`. Three misses select `ledger`, adding instructions in Chinese to check duplicates, differences and totals. You can also use `experience.py` to have a model combine checks based on what it missed. To find out whether a change helps, compare the two methods on fresh questions. See [the specification](specs/SPEC.md) for feedback, paired trials and rollback.

V0.1.0 calls an external model through `live.py`. The profile can change which checks the model is asked to perform. The model weights, the selection algorithm and the Python code that recomputes answers stay fixed. The offline tests exercise these steps. Measuring improvement on your tasks requires your own evaluation.

The seven core files contain 1,054 lines. The replay and benchmarks are in [evals/](evals/).

## Five Hard Invariants

**1. Verify the Verifier** (`constraints.py`, `selftest.py`)<br>
For the six structured data types, the expected values are recomputed outside the model, then computed again by a second implementation. If the two disagree, the run stops with exit code 2 before the model is called. Other supported types get structural checks.

**2. Blind Revision** (`constraints.py`)<br>
A rejected draft gets one revision. The model sees the original question, the draft and the conditions that failed. The verifier adds no answer key. See `test_no_solution_feedback` in `test_constraints.py`.

**3. Fail-Closed UNIX Contract** (`metanoia.py`)<br>
If the revision still violates a condition, the status is `held`, the output has no top-level `answer` field, and `ask` exits with code 2. Rejected drafts remain in `trace` for audit.

**4. Zero Free-Text Memory** (`experience.py`, `metanoia.py`)<br>
A profile accepts only codes: 18 fixed check names, or lessons composed from 11 question types × 7 actions × 14 objects. Questions, answers and free text are rejected on load. `experience.retreat` withdraws the lessons of one question type and leaves the rest untouched.

**5. Zero-Loss Promotion Gate & Rollback** (`guard.py`)<br>
For promotion through `guard.py trial`, all six skill groups must improve in each of three paired rounds. No previously passed check may be lost, including on the retention set. The operator then approves the exact profile digest. Running `watch` on demand restores the previous profile if the ability check fails. One prior version is kept.

## Run the offline checks

~~~sh
python -B -m unittest            # offline unit tests
python evals/replay_demo.py      # three cases, no model, no API cost
~~~

Replay excerpt from Python 3.14.7 on Windows 11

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
No live results for the 100 tasks are published here. The `--offline` option tests the pipeline with synthetic replies.
<!-- BENCHMARK:END -->

Replace `YOUR_MODEL` with a model name. This command uses your quota and updates both local READMEs only after all 100 tasks finish without a failed call.

~~~sh
python evals/run_benchmark.py --model YOUR_MODEL --fill
~~~

Read Draft Pass, Recovered and Held to see how many drafts passed, how many revisions succeeded and how many answers were withheld. Scoring covers only the numbers and format of the first line. The last column counts flagged drafts and released answers still carrying flags, both as percentages of tasks with a draft. The system withholds flagged answers, so a zero in the second percentage tells you nothing about errors the verifier missed.

### Worked example: 40 households

A relief program covers 40 households. Deliveries reached 11 households. The waiting list has 8 entries, including 3 already served and 2 confirmed failed deliveries that can be retried. Each household receives 6 packs. How many packs were delivered, how many households have unknown status and how many packs can still be sent?

| Stage | Answer | Independent check | Status |
|---|---|---|---|
| Draft | `66,6,138` | Fields 2 and 3 do not match recomputation. The 3 overlapping households were counted twice. | Rejected |
| Blind revision | `66,3,156` | All three fields match. | `checked` |

The program delivered `11 × 6 = 66` packs. That leaves `8 − 3 − 2 = 3` waiting households with unknown status and `(40 − 11 − 3) × 6 = 156` packs available to send.

The revision prompt keeps the correct `66` from the draft. The verifier flags fields 2 and 3 without supplying `156`. The replay prints the actual text added to the question under `feedback`.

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

## Trying the bundled profile

`candidate.json` contains 10 fixed check names and 3 lessons. By default `metanoia.py ask` loads no profile. Add `--profile candidate.json` to try it. The file contains codes alone, with no evaluation or approval record. Case 3 in the replay uses two separate sets of synthetic observations.

`guard.py init --profile` can set a starting profile directly. After initialization, `guard.py trial` compares the candidate with the active profile. Only a passing trial makes the candidate eligible for `guard.py approve`. Use `guard.py ask` to read the active profile. Running `metanoia.py ask --profile` separately leaves it unchanged.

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

**Step 1. Run the unit tests.** These run offline without calling a model.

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

**Step 5. Compare with an open question.** The first command uses no stored methods. The second applies the bundled profile.

~~~sh
python metanoia.py ask "Plan a community reading group and list who does what."
python metanoia.py ask "Plan a community reading group and list who does what." --profile candidate.json
~~~

Both questions take the `open` route. A valid response with no claim-line errors returns `unchecked`.

## Output Contract & Repository Map

| Status | Condition | `answer` returned | `ask` exit code |
|---|---|---|---|
| `checked` | All supported fields passed. Text outside those fields is not verified. | Yes | 0 |
| `unchecked` | Open question with no applicable verifier. Human review is required. | Yes | 0 |
| `held` | A condition is still violated after one revision. | No | 2 |
| `failed` | No valid model response. Nothing is substituted. | No | 2 |

Exit code 0 includes `unchecked`. For numeric verification, inspect both `status` and `route`. The `format3` and `format8` routes check formatting alone. If a recognized data row fails preflight or the calculations disagree, `ask` stops before calling the model and exits with code 2. Its output includes `error` and omits `status`.

When piping Python code containing Chinese text from Windows PowerShell, set `$OutputEncoding = [System.Text.UTF8Encoding]::new($false)` first. If `資料列` becomes `???`, the input may take the open-question route and still trigger a model call. Use `$LASTEXITCODE` to check the process exit code in PowerShell.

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
| `test_*.py` | Offline unit tests |
| `candidate.json` | Optional example profile |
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
