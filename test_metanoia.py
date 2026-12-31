"""Offline fault injection only. These tests never count as live AI results."""
import json
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

import live
import metanoia as m
import guard


def events(nonce="abc"):
    return [
        dict(type="thread.started", thread_id="example"),
        dict(type="turn.started"),
        dict(type="item.completed", item=dict(type="agent_message",
             text=json.dumps(dict(nonce=nonce, answer="test")))),
        dict(type="turn.completed", usage=dict(input_tokens=50, output_tokens=8))
    ]


def lines(data):
    return "\n".join(map(json.dumps, data))


class Faults(unittest.TestCase):
    def test_receipt(self):
        self.assertEqual(live.receipt(lines(events()), "abc")["answer"], "test")

    def test_replay(self):
        with self.assertRaises(live.CallError):
            live.receipt(lines(events()), "def")

    def test_no_tokens(self):
        e = events()
        e[-1]["usage"]["output_tokens"] = 0
        with self.assertRaises(live.CallError):
            live.receipt(lines(e), "abc")

    def test_tool_or_incomplete(self):
        for event in [dict(type="item.completed", item={"type": "command_execution"}),
                      dict(type="turn.failed"), events()[2]]:
            with self.assertRaises(live.CallError):
                live.receipt(lines(events()[:-1] + [event, events()[-1]]), "abc")
        with self.assertRaises(live.CallError):
            live.receipt(lines(events()[:-1]), "abc")

    def test_no_provider_no_score(self):
        with patch("live.shutil.which", return_value=None):
            ai = live.Live()
            result = m.run(ai, m.fresh())
            self.assertEqual((result["answered"], result["correct"], len(ai.sessions)), (0, 0, 0))

    @patch("live.shutil.which", return_value="codex")
    @patch("live.subprocess.run")
    def test_outage_and_empty_usage(self, proc, _):
        ai = live.Live()
        proc.side_effect = OSError()
        with self.assertRaises(live.CallError):
            ai.ask("hello")
        proc.side_effect = None
        proc.return_value.returncode = 0
        e = events()
        del e[-1]["usage"]
        proc.return_value.stdout = lines(e).encode()
        with self.assertRaises(live.CallError):
            ai.ask("hello")
        self.assertEqual(len(ai.sessions), 0)

    @patch("live.shutil.which", return_value="codex")
    @patch("live.subprocess.run")
    def test_session_repeat(self, proc, _):
        ai = live.Live()
        proc.return_value.returncode = 0
        proc.return_value.stdout = lines(events()).encode()
        with patch("live.secrets.token_hex", return_value="abc"):
            ai.ask("one")
            with self.assertRaises(live.CallError):
                ai.ask("two")

    def test_headroom(self):
        self.assertEqual(m.screen(601, 6, 6)["status"], "hold")
        self.assertEqual(m.screen(600, 6, 6)["status"], "review")
        self.assertEqual(m.screen(600, 8, 5)["status"], "hold")
        self.assertEqual(m.screen(600, None, 8)["status"], "unknown")
        with self.assertRaises(ValueError):
            m.screen(600, True, 8)

    def test_case_leak(self):
        batch = m.fresh()
        with self.assertRaises(ValueError):
            m.validate(batch, [dict(batch[0], id="different")])

    def test_pairing(self):
        cases = m.fresh()
        def batch(prefix, correct):
            return dict(rows=[dict(id=c["id"], group=c["group"], session=prefix+c["id"],
                                   target=live.digest(c), answer=c["expected"] if correct else "?")
                              for c in cases])
        a, b = batch("a", False), batch("b", True)
        b["rows"].reverse()
        self.assertTrue(m.compare(cases, a, b)["passed"])
        self.assertFalse(m.compare(cases, b, a)["passed"])
        b["rows"][0]["target"] = "changed"
        with self.assertRaises(ValueError):
            m.compare(cases, a, b)
        b["rows"].pop()
        with self.assertRaises(ValueError):
            m.compare(cases, a, b)

    def test_confirm_and_rollback(self):
        batches = {s: [dict(id=s+str(i), group=list(m.RULES)[i % 7], question=s+str(i), expected="yes")
                       for i in range(14)] for s in ("dev", "test", "confirm")}

        class Stub:
            def ask(self, question, method=""):
                ok = method and (repeat or not question.startswith("confirm"))
                return dict(session=question+method, answer="yes" if ok else "no")

        for repeat in (True, False):
            result = {}
            m.tune(Stub(), batches, result)
            self.assertEqual(result["decision"], "review" if repeat else "hold")

    def test_profile_is_closed(self):
        for bad in [["notice", "secret answer"], ["notice", "notice"], [7], ["notice", "capacity"],
                    {"answer": "7"}, ["notice\nhere"], "notice", sorted(m.RULES)[:5]]:
            with self.assertRaises(ValueError):
                m.render(bad)
        self.assertEqual(m.render([]), "")
        self.assertEqual(m.render(["notice"]), m.render(m.learn({"notice":[3,5]})))

    def test_feedback_rejects_payloads(self):
        for bad in [{"authority":[2,1]}, {"notice":[False,1]}, {"notice":[3,4,"answer"]},
                    {"case2026":[1,1]}, {"ledger":[1,0]}, {"ledger":[2.0,3]}, {}]:
            with self.assertRaises(ValueError):
                m.learn(bad)

    def test_learning_depends_on_failures(self):
        self.assertEqual(m.learn({"authority":[0,10],"ledger":[3,10]}),["ledger"])
        self.assertEqual(m.learn({"authority":[4,10],"ledger":[1,10]}),["authority"])
        self.assertEqual(m.learn({"authority":[2,30],"ledger":[0,12]}),[])
        self.assertEqual(len(m.learn({key:[2,3] for key in m.RULES})),4)

    def test_only_rendered_profile_reaches_transport(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"profile.json"
            f.write_text('["capacity"]')
            with patch("sys.argv",["app","ask","q","--profile",str(f)]), patch("builtins.print"), patch.object(m.Live,"ask",return_value={"answer":"ok"}) as call:
                self.assertEqual(m.main(),0)
                call.assert_called_once_with("q", m.render(["capacity"]))
                f.write_text('["capacity", "42"]')
                self.assertEqual(m.main(),2)
                self.assertEqual(call.call_count,1)

    def test_profile_never_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"feedback.json"
            f.write_text('{"capacity":[3,5]}')
            with patch("sys.argv",["app","learn",str(f),"--save",str(f)]),patch("builtins.print"):
                self.assertEqual(m.main(),2)
            self.assertEqual(m.load(f),{"capacity":[3,5]})


class Retention(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/'state.json'
        self.base = ["notice"]
        self.next = m.protect(self.base,{"once":2,"flow":0})
        self.rounds = [{str(i):([1,0],[1,1]) for i in range(6)} for _ in range(3)]
        self.anchors = {"prior": ([1,0],[1,1])}
        guard.save(self.path,guard.initial(self.base))

    def trial(self, verified=True):
        return guard.transaction(self.path,self.next,lambda a,b:
            guard.decide(self.rounds,self.anchors,['prior'],verified))

    def test_closed_retention(self):
        self.assertEqual(self.next,["notice","once"])
        self.assertEqual(m.protect(self.next,{}),self.next)
        self.assertIn(m.RULES["notice"],m.render(self.next))
        for bad in [{"flow":False},{"scope":"example"},{"my secret":4}]:
            with self.assertRaises(ValueError):m.protect(self.base,bad)

    def test_one_loss_beats_net_gain(self):
        self.rounds[2]["0"]=([1,0,0],[0,1,1])
        result=self.trial()
        self.assertEqual(result["decision"],"rollback")
        self.assertEqual(result["before"],result["after"])
        self.assertEqual(result["evidence"]["rounds"][2]["lost"],[["0",1]])

    def test_previous_repair_lost(self):
        self.anchors["prior"]=([1,0],[0,1])
        self.assertEqual(self.trial()["decision"],"rollback")

    def test_game_policy(self):
        import json
        base = ["authority","lifecycle","notice","recovery"]
        selected=m.protect(base,{"game":2})
        self.assertEqual(set(selected)-set(base),{"game"})
        self.assertEqual(m.protect(base,{"game":0}),base)
        self.assertFalse(any(c.isdigit() for c in m.KEEP["game"]))
        for key in base:self.assertIn(m.RULES[key],m.render(selected))
        with self.assertRaises(ValueError):m.protect(base,{"game":"answer"})

    def test_no_promotion_on_incomplete(self):
        self.assertEqual(self.trial(False)["decision"],"rollback")
        self.rounds[0].pop("2")
        with self.assertRaises(ValueError):self.trial()
        self.assertIsNone(guard.state(self.path)["pending"])

    def test_stage_interrupted(self):
        self.trial()
        with self.assertRaises(InterruptedError):
            guard.transaction(self.path,self.next,lambda *_:self.interrupt())
        self.assertEqual(guard.state(self.path),dict(guard.initial(self.base),status="rollback"))

    @staticmethod
    def interrupt():
        raise InterruptedError()

    def promote(self):
        result=self.trial()
        self.assertEqual(result["decision"],"review")
        self.assertEqual(guard.state(self.path)["active"],self.base)
        for token,expected in [("wrong",2),(result["candidate"],0)]:
            with patch("sys.argv",["guard","approve",token,"--state",str(self.path)]),patch("builtins.print"):
                self.assertEqual(guard.main(),expected)
        self.assertEqual(guard.state(self.path)["active"],self.next)

    def test_post_promotion_rollback(self):
        self.promote()
        self.assertEqual(guard.watch(self.path,lambda p:True)["active"],self.next)
        self.assertEqual(guard.watch(self.path,lambda p:False)["active"],self.base)
        with patch("sys.argv",["guard","ask","test","--state",str(self.path)]),patch("builtins.print"),patch.object(m.Live,"ask",return_value={"answer":"ok"}) as f:
            self.assertEqual(guard.main(),0)
            f.assert_called_once_with('test',m.render(self.base))

    def test_exception_during_watch(self):
        self.promote()
        with self.assertRaises(InterruptedError):
            guard.watch(self.path,lambda p:self.interrupt())
        self.assertEqual(guard.state(self.path)['active'],self.base)

    def test_reject_bad_evidence(self):
        for x in [[],[True],[2],['1']]:
            with self.assertRaises(ValueError):guard.compare({'x':[1]},{'x':x})
        with self.assertRaises(ValueError):guard.decide(self.rounds,{},['prior'],True)
        with self.assertRaises(ValueError):guard.decide(self.rounds[:2],self.anchors,['prior'],True)

    def test_exact_suite(self):
        def case(n):
            return dict(id=str(n),group=str(n%6),question=str(n),expected="ok")
        data={"rounds":[[case(i*6+j) for j in range(6)] for i in range(3)],"anchors":[case(99)]}
        class Stub:
            def ask(self,q,p):
                return dict(answer="ok" if "防重" in p or q=="99" else "no",session=q+p)
        self.assertTrue(guard.test_suite(Stub(),data,self.base,self.next)["passed"])

if __name__ == "__main__":
    unittest.main()
