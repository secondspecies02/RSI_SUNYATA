# RSI_SUNYATA · V0.1.0

**English** | [繁體中文](README.zh-TW.md)

Without verification, a "self-improving" LLM agent only wraps silent errors and prompt drift in more fluent text. `RSI_SUNYATA` treats model output, and self-improvement itself, as untrusted until verified.

**Pure Python 3.11+ standard library. Zero third-party dependencies. No model weights. Auditable in one sitting:** seven source files, 1,054 lines, tests excluded.

## Five Hard Invariants

**1. Verify the Verifier** (`constraints.py`, `selftest.py`)<br>
For the six structured data types, the expected values are recomputed outside the model, then computed again by a second implementation. If the two disagree, the run stops with exit code 2 before the model is called. Other supported types get structural checks.

**2. Zero-Leakage Blind Revision** (`constraints.py`)<br>
A rejected draft gets one revision. The prompt carries the draft and the conditions that failed. It never carries the correct values. `test_no_solution_feedback` in `test_constraints.py` asserts this.

**3. Fail-Closed UNIX Contract** (`metanoia.py`)<br>
If the revision still violates a condition, the status is `held`, the output has no `answer` field, and `ask` exits with code 2. A pipeline stops instead of passing a wrong value downstream. Rejected drafts remain in `trace` for audit.

**4. Zero Free-Text Learning** (`experience.py`, `metanoia.py`)<br>
A profile accepts only codes: 18 fixed check names, or lessons composed from 11 question types × 7 actions × 14 objects. Questions, answers and free text are rejected on load. `experience.retreat` withdraws the lessons of one question type and leaves the rest untouched.

**5. Zero-Loss Gated Promotion & Rollback** (`guard.py`)<br>
A candidate becomes the active profile only after three rounds of paired evaluation with zero losses, no loss on existing abilities, and explicit human approval of its exact digest. One previous profile is kept. If a later `watch` check fails, `guard.py` restores it.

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

## Verification in Action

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

## Quick Start

**Step 1. Run the unit tests.** Offline, no model call. Measured on Python 3.14.7, Windows 11: `Ran 40 tests in 0.13s`.

~~~sh
python -B -m unittest
~~~

**Step 2. Verify the closed loop without a model.** No Codex CLI is needed. Run the script under [Verification in Action](#verification-in-action), or the test that covers reject, blind revision, `checked` and `held`:

~~~sh
python -B -m unittest -v test_constraints.ContractTests.test_no_solution_feedback
~~~

**Step 3. Prepare live calls.** Install the Codex CLI, sign in, and use a version that supports the flags in `live.py`. Set `METANOIA_MODEL` to select a model; otherwise the CLI default is used. Every live call consumes your own model quota.

**Step 4. Run a structured query.** The line that starts with `資料列` ("data row") carries the input data. The syntax is for a POSIX shell.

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
| `candidate.json` | Unapproved experimental profile |
| `specs/` | Full specification: [English](specs/SPEC.md), [繁體中文](specs/SPEC.zh-TW.md) |

## Current Scope & Operational Boundaries

- **Minimal auditable reference verifier suite.** The built-in verifiers cover a defined set of Traditional Chinese sentence patterns and six structured data types. The suite is kept small so that it can be read in full and extended: a new structured type needs one branch in `fields()` (`constraints.py`) and one in `secondary()` (`selftest.py`). Questions outside this coverage are returned as `unchecked`, or checked for format only where a format rule applies.
- **Finite evaluation.** Passing a finite test set does not prove that no ability was lost elsewhere.
- **Client-side receipts.** Session receipts are local evidence. They cannot confirm the internal state of the model provider.
- **Data sent to the external model.** Questions, drafts under revision and missed-check summaries are transmitted to the model provider. Remove sensitive data before use.

## License & Legal Notice

Copyright 2026 Second Species Authors (第二物種). Licensed under the [Apache License, Version 2.0](./LICENSE). The license text governs; the points below only summarize it.

1. **Attribution.** Under Section 4(d), redistributions and derivative works must retain the attribution notices in the accompanying [`NOTICE`](./NOTICE) file, which identifies the source as `Second Species Authors (第二物種)`.
2. **No warranty or liability.** Under Sections 7 and 8, the work is provided "AS IS", without warranties of any kind, express or implied, and without liability for damages, except where applicable law requires otherwise. Users are responsible for their choice of external model, data compliance and deployment.

## Contact

Technical exchange, research collaboration, institutional inquiries: https://x.com/SecondSpecies02
