import unittest,json
from unittest.mock import patch
from test_metanoia import events,lines
import live,experience as e,metanoia as m,selftest,constraints as c
class Local(unittest.TestCase):
    def test_partial_only(self):
        prev=['audit'];p=['audit','exp:scope:plan.fallback','exp:shift:assign.coverage']
        new=e.retreat(prev,p,'scope',[([1,0],[0,1],True)])
        self.assertEqual(new,[prev[0],p[-1]])
        self.assertEqual(e.retreat(prev,p,'shift',[([1],[1],False)]),p[:2])
        self.assertEqual(e.retreat(prev,p,'shift',[([0],[1],True)]),p)
        self.assertIn('接替人',m.routed(m.render(new),'shift'))
        self.assertEqual(m.routed(m.render(new),'scope'),m.render(prev))
    def test_input_is_closed(self):
        for v in ('{"shift":["raw.answer"]}','{"bad":["assign.coverage"]}','{"scope":["plan.fallback","plan.fallback"]}'):
            with self.assertRaises(ValueError):e.parse(v)
        with self.assertRaises(ValueError):m.render(['exp:shift:自訂文字'])
        self.assertEqual(e.distill(None,[]),([],None))
    def test_conservation(self):
        z=dict(op='pipeline',data=[[2,0],[8,6],[1,3],9,6])
        q='資料列 '+json.dumps(z)
        self.assertEqual(c.contract(q)[1],selftest.secondary(z))
        with patch.object(c,'fields',return_value=[1,2,3]):
            with self.assertRaises(ValueError):c.contract(q)
    def test_false_rejection(self):
        with self.assertRaises(ValueError):selftest.preflight('3 顆，7 顆時、9 顆呢',('game',([1,3],['7']),''),c.valid)
        with self.assertRaises(ValueError):selftest.preflight('3 顆，7 顆時、9 顆呢',('game',([1,3],['7','9']),''),lambda *_:False)
    def test_transport(self):
        items=events();items.insert(2,dict(type='error',message='Reconnecting... 1/5'))
        self.assertEqual(live.receipt(lines(items),'abc')['reconnects'],1)
        for r in [items[:-1],items+items,items+[dict(type='error',message='failed')]]:
            with self.assertRaises(live.CallError):live.receipt(lines(r),'abc')
