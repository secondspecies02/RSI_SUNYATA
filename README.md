# RSI_SUNYATA · V0.1.0

**English** | [繁體中文](README.zh-TW.md)

**A fail-closed verification and bounded self-improvement harness for external LLMs.**

Python 3.11+ standard library only. No third-party packages. The repository contains no model weights and modifies none.

## Why RSI_SUNYATA Exists

Two failure modes appear when an LLM is placed inside a real workflow:

- **Silent hallucinations.** A wrong value arrives inside a fluent, well-formed answer, and nothing marks it as wrong.
- **Unbounded self-improvement drift.** A system that rewrites its own instructions from feedback can lose abilities it already had, and no record shows when or why.

RSI_SUNYATA places five deterministic controls around the model:

- **Independent Recomputation.** For supported question types, the required values are recomputed from the input data. A second calculation cross-checks the verifier, and the run stops if the two disagree.
- **Blind Revision.** A rejected draft gets one revision. The model is told which conditions failed, never the correct values.
- **Fail-Closed Output (`held`).** If the revision still violates a condition, the answer is withheld.
- **Closed-Vocabulary Learning (`experience.py`).** Lessons are stored only as codes: fixed check names, or combinations of 11 question types, 7 actions and 14 objects. Questions, answers and free text cannot enter a profile. New lessons can be withdrawn one question type at a time.
- **Gated Promotion & Rollback (`guard.py`).** A candidate profile must pass three rounds of paired evaluation with zero losses, retain the existing abilities, and then receive human approval. The previous profile is kept for rollback.

### Dogfooding the Gate

> The bundled `candidate.json` has not passed its own promotion review. Under the rules enforced by `guard.py`, a candidate that fails any round, loses an existing ability or has incomplete data cannot be approved. It therefore ships as an unpromoted experimental profile and is off by default: it applies only when passed explicitly with `--profile`. The project holds its own candidate to the same gate it provides to users.

## Architecture

![RSI_SUNYATA architecture](assets/architecture.en.png)

~~~text
User Query
    |
    v
External LLM  <--- active profile (closed-vocabulary codes)
    |
    v
Independent Check ---- pass ----------------------> [checked]
    |
    | violation
    v
Blind Revision (1 retry, failed fields only)
    |
    v
Independent Check ---- pass ----------------------> [checked]
    |
    | violation
    v
[held]  answer withheld

Open question, no verifier applies ---------------> [unchecked]
No valid model response --------------------------> [failed]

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

This example uses scripted replies so that it can be reproduced offline. It demonstrates the verification mechanism. It is not a measurement of model accuracy.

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

**1. Run the offline unit tests.** They require Python 3.11 or later and never call a model.

~~~sh
python -B -m unittest
~~~

**2. Prepare live queries.** Install the Codex CLI and sign in. The version must support the flags used in `live.py`. Each live query consumes model quota. Set `METANOIA_MODEL` to select a model; otherwise the CLI default is used.

**3. Run a query in baseline mode, with no stored methods.**

~~~sh
python metanoia.py ask "Plan a community reading group and list who does what."
~~~

**4. Run the same query with the experimental profile.**

~~~sh
python metanoia.py ask "Plan a community reading group and list who does what." --profile candidate.json
~~~

**5. Run a structured query that the verifier can recompute.** The line that starts with `資料列` ("data row") carries the input data. The syntax below is for a POSIX shell.

~~~sh
python metanoia.py ask 'A relief program covers 40 households. 11 are delivered, 8 are on the waiting list, 3 are counted in both, and 2 waiting households are confirmed failed. Each household gets 6 packs. Overlap counts as delivered.
First line: three integers separated by half-width commas, in this order: packs delivered, households with unknown status, packs that can still be sent. From the second line, explain in at most 450 characters.
資料列 {"op":"ledger","data":[40,11,8,3,2,6]}'
~~~

The open query in steps 3 and 4 returns `unchecked`. The structured query returns `checked` or `held`, depending on the model's answers. Any query without a valid model response returns `failed`. For `held` and `failed`, `ask` exits with code 2.

## Output Contract & Repository Map

| Status | Condition | Answer returned |
|---|---|---|
| `checked` | All supported fields passed. Text outside those fields is not verified. | Yes |
| `unchecked` | Open question with no applicable verifier. Human review is required. | Yes |
| `held` | A condition is still violated after one revision. | No |
| `failed` | No valid model response. Nothing is substituted. | No |

| Path | Responsibility |
|---|---|
| `metanoia.py` | Command-line entry point: `ask`, `check`, `tune`, `learn` |
| `live.py` | One isolated Codex session per call, with receipt validation |
| `constraints.py` | Question routing, recomputation, revision and withholding |
| `selftest.py` | Second calculation that cross-checks the verifier |
| `verify_claim.py` | Validation of explicit claims stated in an answer |
| `experience.py` | Closed-vocabulary lessons and withdrawal by question type |
| `guard.py` | Paired trial, approval, watch and rollback of the active profile |
| `candidate.json` | Unpromoted experimental profile |
| `specs/` | Full specification: [English](specs/SPEC.md), [繁體中文](specs/SPEC.zh-TW.md) |

## Current Scope & Operational Boundaries

- **Reference Verifier Coverage.** The built-in reference verifiers cover a defined set of Traditional Chinese sentence patterns and six structured data types. Questions outside this coverage are not verified and are returned as `unchecked`, or checked for format only where a format rule applies.
- **Finite evaluation.** Passing a finite test set does not prove that no ability was lost elsewhere.
- **Client-side receipts.** Session receipts are local evidence. They cannot confirm the internal state of the model provider.
- **Data sent to the external model.** Questions, drafts under revision and missed-check summaries are transmitted to the model provider. Remove sensitive data before use.

## License & Legal Notice

Copyright 2026 Second Species Authors (第二物種). Licensed under the [Apache License, Version 2.0](./LICENSE). The license text governs; the points below only summarize it.

1. **Attribution.** Under Section 4(d), redistributions and derivative works must retain the attribution notices in the accompanying [`NOTICE`](./NOTICE) file, which identifies the source as `Second Species Authors (第二物種)`.
2. **No warranty or liability.** Under Sections 7 and 8, the work is provided "AS IS", without warranties of any kind, express or implied, and without liability for damages, except where applicable law requires otherwise. Users are responsible for their choice of external model, data compliance and deployment.

## Contact

For technical collaboration, enterprise adoption or institutional inquiries, contact Second Species at https://x.com/SecondSpecies02.
