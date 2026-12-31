# RSI_SUNYATA · V0.1.0

**English** | [繁體中文](README.zh-TW.md)

> **Status: experimental candidate.** This version has not passed its own promotion review. The bundled `candidate.json` is for experiments only and is not an approved profile.

RSI_SUNYATA is a small layer of reasoning and verification code around an external language model. It asks the model a question, recomputes the parts of the answer that can be checked, allows one revision, and withholds the answer if it still breaks the constraints. Lessons from past mistakes are stored only as codes from a closed vocabulary, and a new set of codes replaces the current one only after a paired comparison and a human approval.

It contains no model weights and does not change any.

![RSI_SUNYATA architecture](assets/architecture.en.png)

## Before and after: one checked answer

The question: 40 households, 11 delivered, 8 on the waiting list, 3 counted in both, 2 waiting households confirmed failed, 6 packs each. Give the packs delivered, the households with unknown status, and the packs that can still be sent.

| | First line of the answer | Result |
|---|---|---|
| Draft | `66,6,138` | Rejected. Fields 2 and 3 do not match a recomputation from the input: the 3 overlapping households were missed. |
| Revision | `66,3,156` | `checked` |

The revision prompt names the fields that failed. It never contains the correct values.

This example uses scripted replies so that anyone can reproduce it offline. It shows what the checker does. It is not a measurement of model accuracy.

<details>
<summary>Run it yourself (no model call)</summary>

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

## Quick start

Python 3.11 or later, standard library only. Live answers also need the Codex CLI, installed and signed in, in a version that supports the flags used in `live.py`. Each live answer uses your model quota.

~~~sh
python -B -m unittest
python metanoia.py ask "Plan a community reading group and list who does what."
python metanoia.py ask "Plan a community reading group and list who does what." --profile candidate.json
~~~

The unit tests run offline and never call a model. Set `METANOIA_MODEL` to choose a model. Leaving out `--profile` runs with no stored methods.

## How to read a result

| Status | Meaning |
|---|---|
| `checked` | The supported fields passed. The rest of the text was not verified. |
| `unchecked` | An open question. Review it yourself. |
| `held` | Still breaks a constraint after one revision. No answer is returned. |
| `failed` | No valid response from the model. Nothing is filled in. |

## What is in the repository

| File | Role |
|---|---|
| `metanoia.py` | Main command: `ask`, `check`, `tune`, `learn` |
| `live.py` | One fresh Codex session per call, with receipt checks |
| `constraints.py`, `selftest.py`, `verify_claim.py` | Answer constraints, a second independent calculation, and explicit claim checks |
| `experience.py` | Turns missed checks into closed-vocabulary methods, and withdraws them one category at a time |
| `guard.py` | Trial, approval, watch and rollback of the active profile |
| `candidate.json` | The experimental profile |
| `specs/` | Full specification: [English](specs/SPEC.md), [繁體中文](specs/SPEC.zh-TW.md) |

## Limits

- Automatic checking covers a limited set of Traditional Chinese sentence patterns and six structured data types. Everything else is returned as `unchecked`.
- Passing a finite test set does not prove that nothing was lost elsewhere.
- Session receipts are local evidence. They cannot confirm what happened inside the model provider.
- Questions, drafts under revision and missed-check summaries are sent to the model. Remove sensitive data first.

## License

[Apache License 2.0](LICENSE). Copyright 2026 Second Species Authors (第二物種). Keep the [NOTICE](NOTICE) file when you redistribute.

## Contact

For research collaboration, enterprise inquiries, or institutional discussions, contact us at https://x.com/SecondSpecies02.
