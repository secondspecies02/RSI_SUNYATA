"""Paired benchmark: the first draft alone, against the same draft behind the harness.

    python evals/run_benchmark.py --model MODEL --fill             all 100 tasks, then fill the README tables
    python evals/run_benchmark.py --model MODEL --limit 5          smoke test
    python evals/run_benchmark.py --model SMALL --raw-model LARGE  small model behind the harness, large model alone
    python evals/run_benchmark.py --offline                        pipeline test with a synthetic stand-in, no model
    python evals/run_benchmark.py --gate-check                     guard.py on two synthetic candidates, no model

Live runs go through live.py and use your own model quota.
"""
import argparse
import getpass
import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent)]
import en_suite_100 as suite
import guard
from live import CallError, Live, digest

COLUMNS = ("Model", "Tasks", "Draft Pass", "Blind-Revision Recovered", "Fail-Closed Held (exit 2)",
           "Residual Silent Error Rate: Before -> After")
START, END = "<!-- BENCHMARK:START -->", "<!-- BENCHMARK:END -->"
TARGETS = ("README.md", "README.zh-TW.md", "launch_kit/01_website/index.html")


def scrub(text):
    """Remove local paths, the user name and environment values from anything written to disk."""
    text = str(text)
    private = {str(ROOT), str(Path.home()), tempfile.gettempdir()}
    private |= {v for k, v in os.environ.items() if len(v) >= 8 and k != "METANOIA_MODEL"}
    for value in sorted(private, key=len, reverse=True):
        text = text.replace(value, "[redacted]")
    text = re.sub(r"[A-Za-z]:[\\/][^\s\"']+|/(?:home|Users)/[^\s\"']+", "[redacted]", text)
    return re.sub(r"\b%s\b" % re.escape(getpass.getuser()), "[redacted]", text)


def first_line(text):
    line = text.strip().partition("\n")[0].strip()
    return line if re.fullmatch(r"[-\d,]{1,80}", line) else "[not in the required format]"


class Synthetic:
    """Deterministic stand-in with injected faults. It is not a model and measures nothing about one."""

    def __init__(self, tasks):
        self.plan = {t["question"]: (n, suite.expected(t)) for n, t in enumerate(tasks)}

    def ask(self, prompt, method=""):
        question, revised, _ = prompt.partition("\n\nThe JSON below is a draft")
        n, values = self.plan[question]
        wrong = n % 10 == 9 or (n % 4 == 1 and not revised)
        return dict(answer=",".join(map(str, [values[0] + wrong] + values[1:])) + "\nsynthetic", output_tokens=0)


def measure(ai, tasks, label, raw_only=False):
    rows = []
    for n, task in enumerate(tasks, 1):
        if raw_only:
            try:
                record = ai.ask(task["question"])
                trace = [dict(record, issues=suite.check(task, record["answer"]))]
                result = dict(status="raw", trace=trace)
            except CallError as exc:
                result = dict(status="failed", trace=[], error=str(exc))
        else:
            result = suite.execute(ai.ask, task)
        trace = result["trace"]
        rows.append(dict(task=task["id"], category=task["category"], model=label, status=result["status"],
                         draft_correct=bool(trace) and not trace[0]["issues"],
                         answers=[first_line(t["answer"]) for t in trace], issues=[t["issues"] for t in trace],
                         output_tokens=sum(t.get("output_tokens", 0) for t in trace),
                         **({"error": scrub(result["error"])} if "error" in result else {})))
        print(f"[{n}/{len(tasks)}] {task['id']}: {result['status']}", file=sys.stderr)
    return rows


def percent(part, whole):
    return f"{100 * part / whole:.1f}%" if whole else "n/a"


def summarize(rows, label, raw_only=False):
    """Before: wrong drafts that a bare pipeline would pass on. After: wrong answers the harness returned."""
    answered = [r for r in rows if r["answers"]]
    draft = sum(r["draft_correct"] for r in answered)
    before = len(answered) - draft
    if raw_only:
        return [label + " (raw)", str(len(rows)), f"{draft} ({percent(draft, len(answered))})", "not applied", "not applied",
                f"{percent(before, len(answered))} -> not applied"]
    recovered = sum(r["status"] == "checked" and not r["draft_correct"] for r in rows)
    after = sum(r["status"] == "checked" and bool(r["issues"][-1]) for r in rows)
    return [label, str(len(rows)), f"{draft} ({percent(draft, len(answered))})", str(recovered),
            str(sum(r["status"] == "held" for r in rows)),
            f"{percent(before, len(answered))} -> {percent(after, len(answered))}"]


def markdown(table):
    return "\n".join("| " + " | ".join(row) + " |" for row in [COLUMNS, ("---",) * len(COLUMNS), *table])


NOTES = """\
How to read this table

- Before: share of first drafts with a wrong field. A pipeline without checks would pass these on.
- After: share of tasks where the harness returned a wrong field. Every field in this suite is recomputed, so this is
  zero by construction whenever the verifier is correct. It describes the contract, not the model.
- The figures that describe the model are Draft Pass, Blind-Revision Recovered and Held.
- Tasks without a valid model response are counted as failed and excluded from the percentages."""


def report(table, rows, digest_value, synthetic):
    failed = sum(r["status"] == "failed" for r in rows)
    title = "SYNTHETIC PIPELINE TEST. NOT A MODEL RESULT." if synthetic else "English constraint suite: measured run"
    return f"# {title}\n\n{markdown(table)}\n\nSuite digest: `{digest_value}`\n\nFailed calls: {failed}\n\n{NOTES}\n"


def fill(table):
    """Replace the block between the markers in both READMEs and the website, if present."""
    html = "\n".join("<tr>" + "".join(f"<td>{c.replace('->', '&rarr;')}</td>" for c in row) + "</tr>" for row in table)
    done = []
    for name in TARGETS:
        path = ROOT / name
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        if text.count(START) == text.count(END) == 1:
            head, rest = text.split(START)
            body = html if name.endswith(".html") else markdown(table)
            path.write_text(f"{head}{START}\n{body}\n{END}{rest.split(END)[1]}", encoding="utf-8", newline="\n")
            done.append(name)
    return done


def gate_check():
    """Run guard.transaction on synthetic observations: one clean candidate, one with a single lost check."""
    groups = [f"skill-{n}" for n in range(1, 7)]
    results = []
    for label, flaw in (("qualified", False), ("flawed", True)):
        rounds = [{g: ([1, 0], [1, 1]) for g in groups} for _ in range(3)]
        if flaw:
            rounds[1]["skill-4"] = ([1, 0], [0, 1])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            guard.save(path, guard.initial([]))
            out = guard.transaction(path, ["notice", "recovery"],
                                    lambda old, new: guard.decide(rounds, {"anchor": ([1], [1])}, ["anchor"], True))
            state = guard.state(path)
        verdict = "ELIGIBLE FOR HUMAN APPROVAL" if out["decision"] == "review" else "REJECTED"
        results.append(dict(candidate=label, verdict=verdict, state=state["status"], active=state["active"],
                            rounds_passed=[r["passed"] for r in out["evidence"]["rounds"]],
                            lost=[r["lost"] for r in out["evidence"]["rounds"]], observations="synthetic"))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", help="model behind the harness; default: METANOIA_MODEL, then the CLI default")
    parser.add_argument("--raw-model", help="second model, first draft only, without the harness")
    parser.add_argument("--limit", type=int, default=100, help="number of tasks, from 1 to 100")
    parser.add_argument("--out", type=Path, default=ROOT / "evals" / "results")
    parser.add_argument("--fill", action="store_true", help="write a complete 100-task result into the README tables")
    parser.add_argument("--offline", action="store_true", help="synthetic stand-in, no model call")
    parser.add_argument("--gate-check", action="store_true", help="guard.py on two synthetic candidates")
    args = parser.parse_args()
    if args.gate_check:
        print(json.dumps(gate_check(), indent=2))
        return 0
    if not 1 <= args.limit <= 100:
        parser.error("--limit must be from 1 to 100")
    if args.fill and (args.offline or args.limit != 100):
        parser.error("--fill needs a live run of all 100 tasks")
    tasks = suite.build()
    suite_digest = digest(tasks)
    tasks = tasks[:args.limit]
    plan = [(args.model or os.environ.get("METANOIA_MODEL"), False)] + ([(args.raw_model, True)] if args.raw_model else [])
    table, rows = [], []
    for model, raw_only in plan:
        if model:
            os.environ["METANOIA_MODEL"] = model
        label = "SYNTHETIC stand-in" if args.offline else scrub(model or "CLI default")
        part = measure(Synthetic(tasks) if args.offline else Live(), tasks, label, raw_only)
        table.append(summarize(part, label, raw_only))
        rows += part
    args.out.mkdir(parents=True, exist_ok=True)
    stem = ("synthetic" if args.offline else "run") + "-" + digest([table, rows])[:12]
    (args.out / f"{stem}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    (args.out / f"{stem}.md").write_text(report(table, rows, suite_digest, args.offline), encoding="utf-8", newline="\n")
    print(report(table, rows, suite_digest, args.offline))
    failed = sum(r["status"] == "failed" for r in rows)
    if failed:
        print(f"{failed} calls failed. First error: {next(r['error'] for r in rows if r['status'] == 'failed')}", file=sys.stderr)
    if args.fill and not failed:
        print("Filled: " + ", ".join(fill(table)))
    elif args.fill:
        print("Tables not filled: the run is incomplete.", file=sys.stderr)
    return 2 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
