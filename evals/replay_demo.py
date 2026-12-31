"""Offline replay in three cases. No model, no network, no API cost.

    python evals/replay_demo.py            all three cases
    python evals/replay_demo.py --case 2   one case; case 2 exits with code 2

Model replies and gate observations are scripted. The verifier, the revision prompt, the exit codes
and the gate decisions come from the shipped code.
"""
import argparse
import contextlib
import io
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import metanoia
from run_benchmark import gate_check

DATA = {"op": "ledger", "data": [40, 11, 8, 3, 2, 6]}
QUESTION = ("40 households. 11 delivered, 8 waiting, 3 counted in both, 2 waiting confirmed failed. 6 packs each.\n"
            "First line: packs delivered, households unknown, packs that can still be sent.\n"
            "資料列 " + json.dumps(DATA))
REPLIES = {1: ("66,6,138", "66,3,156"), 2: ("66,6,138", "66,6,156")}
COLOR = sys.stdout.isatty() and "NO_COLOR" not in os.environ or "FORCE_COLOR" in os.environ


def paint(code, text):
    return f"\033[{code}m{text}\033[0m" if COLOR else text


def red(text): return paint("1;31", text)
def green(text): return paint("1;32", text)
def bold(text): return paint("1", text)
def dim(text): return paint("2", text)


def ask(case):
    """Run the real `metanoia.py ask` entry point with scripted replies. Return its exit code and JSON."""
    replies, out = iter(REPLIES[case]), io.StringIO()
    send = lambda self, prompt, method="": dict(answer=next(replies) + "\nscripted reply")
    with patch.object(metanoia.Live, "ask", send), patch.object(sys, "argv", ["metanoia.py", "ask", QUESTION]), \
            contextlib.redirect_stdout(out):
        code = metanoia.main()
    return code, json.loads(out.getvalue())


def show(case):
    code, result = ask(case)
    print(bold(("CASE 1  A wrong draft is caught and revised", "CASE 2  A wrong revision is withheld")[case - 1]))
    print(dim("  input   ") + json.dumps(DATA))
    for name, step in zip(("draft   ", "revision"), result["trace"]):
        print(dim(f"  {name}") + f"  {step['answer'].splitlines()[0]:<12}", end="")
        if step["issues"]:
            fields = [i for i in range(1, 4) if any(f"欄位{i}" in issue for issue in step["issues"])]
            print(red("REJECTED") + "  failed fields: " + ", ".join(map(str, fields)))
        else:
            print(green("PASS") + "      all fields match recomputation")
    if len(result["trace"]) == 2:
        # Show exactly what was appended to the question, including the original draft.
        feedback = result["trace"][1]["prompt"].removeprefix(QUESTION).strip()
        print(dim("  feedback  ") + feedback)
    status = result["status"]
    print(dim("  status  ") + (green(status) if status == "checked" else red(status)) +
          (f"  answer {result['answer'].splitlines()[0]}" if "answer" in result else "  no answer field"))
    print(dim("  exit    ") + (green if code == 0 else red)(str(code)))
    return code


def gate():
    print(bold("CASE 3  guard.py decides on two candidates (synthetic observations)"))
    for row in gate_check():
        good = row["verdict"] != "REJECTED"
        rounds = " ".join("pass" if p else "FAIL" for p in row["rounds_passed"])
        print(dim(f"  {row['candidate']:<10}") + f"rounds: {rounds:<16}" + (green if good else red)(row["verdict"]))
        for n, lost in enumerate(row["lost"], 1):
            for skill, item in lost:
                print(dim("            ") + f"round {n}, {skill}, check {item}: passed before, failed now")
    print(dim("  rule      ") + "one lost check in three rounds is enough to reject")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--case", type=int, choices=(1, 2, 3))
    args = parser.parse_args()
    if args.case:
        return gate() if args.case == 3 else show(args.case)
    print(dim("RSI_SUNYATA offline replay. Scripted replies, shipped verifier.\n"))
    first = show(1)
    print()
    sys.stdout.flush()
    env = dict(os.environ, PYTHONIOENCODING="utf-8", **({"FORCE_COLOR": "1"} if COLOR else {}))
    code = subprocess.run([sys.executable, "-B", __file__, "--case", "2"], env=env).returncode
    print(dim("  shell   ") + f"case 2 returned {code}\n")
    return gate() or int(first != 0 or code != 2)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if os.name == "nt" and COLOR:
        os.system("")
    sys.exit(main())
