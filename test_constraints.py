import unittest,json
from constraints import *
import metanoia as m
class ContractTests(unittest.TestCase):
    def test_followup_quantity(self):
        q='每次只能拿 2 或 5 顆，不能和對手上一次相同，無法合法行動落敗。13 顆時呢？ 17 顆呢？'
        spec=contract(q)
        self.assertEqual(spec[1],([2,5],['13','17']))
        self.assertTrue(check(spec,'13 必敗'))
    def test_no_solution_feedback(self):
        q='資料列 '+json.dumps(dict(op='ledger',data=[40,11,8,3,2,6]))
        calls=[]
        def send(p):
            calls.append(p)
            return dict(answer=('1,2,3' if len(calls)==1 else '66,3,156')+'\n正文')
        r=execute(send,q)
        self.assertEqual(r['status'],'checked')
        self.assertNotIn('66,3,156',calls[1])
        self.assertEqual(len(r['trace']),2)
        r=execute(lambda _:dict(answer='xxx'),q)
        self.assertEqual(len(r['trace']),2)
        self.assertNotIn('answer',r)
        self.assertEqual(r['status'],'held')
    def test_no_retry(self):
        errors=[]
        def send(p):
            errors.append(p)
            raise CallError('no AI')
        self.assertEqual(execute(send,'test')['status'],'failed')
        self.assertEqual(len(errors),1)
    def test_dependency(self):
        spec=({'M':1,'N':2},{'M':set(),'N':{'M'}},{'N':'乙'},[0,1])
        self.assertTrue(schedule(spec,'3 M甲1-1 N乙1-2\n3 M甲1-1 N乙2-3'))
        self.assertFalse(schedule(spec,'3 M甲1-1 N乙2-3\n3 M乙1-1 N乙2-3'))
    def test_specs(self):
        self.assertEqual(pipeline([3,2],[1,4],[7,1],5,3),[2,5,2,11])
        self.assertEqual(portfolio([[1,2,1],[3,5,2]],2,[],[[2,1]],4),[2,1,1,1])
        self.assertEqual(fields(dict(op='shift',data=[[[1,4,8],[4,7,8],[1,8,12]],0])),[16,6,2])
        with self.assertRaises(ValueError):fields(dict(op='scope',data=[4,2,1,3,3,1]))
        with self.assertRaises(ValueError):fields(dict(op='invalid',data=[0]))
    def test_routing(self):
        r=m.render(['queue','timing'])
        self.assertNotIn(m.KEEP['queue'],m.routed(r,'schedule'))
        self.assertIn(m.KEEP['timing'],m.routed(r,'schedule'))
        self.assertEqual(m.routed('','ledger'),'')
