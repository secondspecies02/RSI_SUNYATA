"""Offline tests for evals/. No test here calls a model."""
import contextlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent / "evals"))
import constraints
import en_suite_100 as suite
import live
import replay_demo
import run_benchmark as bench

DIGEST = "99f3d9bdcdd3e282907b7c976cc965212ea56a4e88d41a3774636fec1be80b39"


def line(values):
    return ",".join(map(str, values)) + "\nbecause"


class Suite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks = suite.build()

    def test_fixed_and_balanced(self):
        self.assertEqual(live.digest(self.tasks), DIGEST)
        self.assertEqual(live.digest(suite.build()), DIGEST)
        self.assertEqual(len({t["question"] for t in self.tasks}), 100)
        self.assertEqual({c: sum(t["category"] == c for t in self.tasks) for c in suite.CATEGORIES},
                         dict.fromkeys(suite.CATEGORIES, 25))

    def test_two_calculations_agree_beyond_the_suite(self):
        for category in suite.CATEGORIES:
            for n in range(150):
                data, _, width = suite.MAKERS[category](suite.Stream(f"fuzz:{category}:{n}"), n)
                self.assertEqual(suite.PRIMARY[category](data), suite.SECOND[category](data))
                self.assertEqual(len(suite.PRIMARY[category](data)), width)

    def test_disagreement_stops_before_any_call(self):
        calls = []
        for table in (suite.PRIMARY, suite.SECOND):
            with patch.dict(table, ledger=lambda d: [1, 2, 3]), self.assertRaises(suite.VerifierDisagreement):
                suite.execute(calls.append, self.tasks[0])
        self.assertEqual(calls, [])

    def test_no_value_reaches_the_prompt(self):
        for task in self.tasks:
            values = suite.expected(task)
            self.assertNotIn(",".join(map(str, values)), task["question"])
            prompts = []

            def send(prompt):
                prompts.append(prompt)
                return dict(answer=line([v + 1 for v in values]))
            self.assertEqual(suite.execute(send, task)["status"], "held")
            added = prompts[1][len(task["question"]):]
            issues = json.loads(added[added.index("{"):])["violations"]
            self.assertEqual(issues, [f"field {n} does not match recomputation" for n in range(1, task["width"] + 1)])

    def test_statuses(self):
        task = self.tasks[2]
        good, bad = line(suite.expected(task)), line([9] * task["width"])
        for replies, status, calls in (([good], "checked", 1), ([bad, good], "checked", 2), ([bad, bad], "held", 2),
                                       (["about 9", good], "checked", 2)):
            seen = iter(replies)
            result = suite.execute(lambda _: dict(answer=next(seen)), task)
            self.assertEqual((result["status"], len(result["trace"]), "answer" in result), (status, calls, status == "checked"))

        def down(_):
            raise live.CallError("no response")
        self.assertEqual(suite.execute(down, task)["status"], "failed")

    def test_same_contract_as_core(self):
        core = '資料列 {"op":"ledger","data":[40,11,8,3,2,6]}'
        for script in (("bad", "bad"), ("bad", "good"), ("good",)):
            a, b, task = iter(script), iter(script), self.tasks[0]
            one = constraints.execute(lambda _: dict(answer={"good": "66,3,156\nx", "bad": "1,1,1\nx"}[next(a)]), core)
            two = suite.execute(lambda _: dict(answer=line(suite.expected(task) if next(b) == "good" else [1, 1, 1])), task)
            self.assertEqual((one["status"], len(one["trace"]), "answer" in one), (two["status"], len(two["trace"]), "answer" in two))


class Benchmark(unittest.TestCase):
    def run_main(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(sys, "argv", ["run_benchmark.py", *argv]), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            return bench.main(), out.getvalue()

    def test_offline_pipeline_is_labelled(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, text = self.run_main("--offline", "--out", tmp)
            rows = [json.loads(s) for f in Path(tmp).glob("*.jsonl") for s in f.read_text(encoding="utf-8").splitlines()]
        self.assertEqual((code, len(rows)), (0, 100))
        self.assertIn("SYNTHETIC PIPELINE TEST. NOT A MODEL RESULT.", text)
        self.assertEqual({r["status"] for r in rows}, {"checked", "held"})
        self.assertIn("-> 0.0%", text)

    def test_no_cli_is_a_failure_not_a_score(self):
        with tempfile.TemporaryDirectory() as tmp, patch("live.shutil.which", return_value=None):
            code, text = self.run_main("--limit", "3", "--out", tmp)
        self.assertEqual(code, 2)
        self.assertIn("Failed calls: 3", text)
        self.assertIn("n/a", text)

    def test_flag_rates_include_failed_revisions_but_exclude_missing_drafts(self):
        rows = [
            dict(status="checked", answers=["1"], draft_correct=True, issues=[[]]),
            dict(status="failed", answers=["2"], draft_correct=False, issues=[["field 1"]]),
            dict(status="failed", answers=[], draft_correct=False, issues=[]),
        ]
        self.assertEqual(bench.summarize(rows, "example"),
                         ["example", "3", "1 (50.0%)", "0", "0", "50.0% -> 0.0%"])

    def test_fill_needs_a_full_live_run(self):
        for argv in (("--fill", "--offline"), ("--fill", "--limit", "5")):
            with self.assertRaises(SystemExit):
                self.run_main(*argv)

    def test_fill_replaces_only_the_marked_block(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(bench, "ROOT", Path(tmp)):
            page = Path(tmp) / "README.md"
            page.write_text(f"top\n{bench.START}\nold\n{bench.END}\nend", encoding="utf-8")
            self.assertEqual(bench.fill([["m", "100", "1", "2", "3", "4"]]), ["README.md"])
            text = page.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("top\n") and text.endswith("\nend"))
        self.assertIn("| m | 100 | 1 | 2 | 3 | 4 |", text)
        self.assertNotIn("old", text)

    def test_scrub(self):
        with patch.dict(os.environ, SOME_TOKEN="abcd1234efgh"):
            text = bench.scrub(f"{Path.home()} C:\\Users\\someone\\x /home/someone/y abcd1234efgh")
        self.assertFalse(re.search(r"someone|abcd1234|Users", text))

    def test_gate(self):
        good, bad = bench.gate_check()
        self.assertEqual((good["verdict"], good["state"], good["active"]), ("ELIGIBLE FOR HUMAN APPROVAL", "review", []))
        self.assertEqual((bad["verdict"], bad["state"], bad["active"]), ("REJECTED", "rollback", []))


class Replay(unittest.TestCase):
    def test_exit_codes(self):
        self.assertEqual([replay_demo.ask(n)[0] for n in (1, 2)], [0, 2])
        self.assertNotIn("answer", replay_demo.ask(2)[1])

    def test_replay_shows_actual_feedback_including_partly_correct_draft(self):
        for case in (1, 2):
            _, revision = replay_demo.ask(case)[1]["trace"]
            feedback = revision["prompt"].removeprefix(replay_demo.QUESTION).strip()
            self.assertEqual(json.loads(feedback.splitlines()[-1]), {
                "draft": "66,6,138\nscripted reply",
                "violations": ["欄位2與輸入重算不符", "欄位3與輸入重算不符"],
            })
            self.assertNotIn("156", feedback)
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                replay_demo.show(case)
            self.assertIn(feedback, output.getvalue())


if __name__ == "__main__":
    unittest.main()
