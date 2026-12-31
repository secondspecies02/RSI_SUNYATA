import unittest
from verify_claim import inspect_claim, valid
from functools import lru_cache
from itertools import combinations

class Verification(unittest.TestCase):
    def test_no_substitution(self):
        self.assertEqual(inspect_claim("無可核對欄位"),"unchecked")
        self.assertEqual(inspect_claim('核驗 {"word":"ZZX","counts":{"Z":2,"X":1},"distinct":3}'),"conflict")
        self.assertEqual(inspect_claim('核驗 {"word":"ZZX","counts":{"Z":2,"X":1},"distinct":2}'),"consistent")

    def test_bounds(self):
        self.assertEqual(inspect_claim('核驗 {"x":1,"x":2}'),"invalid")
        self.assertFalse(valid(dict(moves=[True],wins={'1':[1]})))
        self.assertFalse(valid(dict(moves=[1],wins={})))
        self.assertFalse(valid(dict(moves=[2],wins={'9999':[]})))
        self.assertFalse(valid(dict(moves=[2],wins={'6':[2,2]})))
        self.assertFalse(valid(dict(moves=[2],wins={'6':[]})))

    def test_against_search(self):
        for moves in combinations(range(1,9),3):
            @lru_cache(None)
            def best(n,last):
                return [k for k in moves if k<=n and last!=k and not best(n-k,k)]
            v={str(n):best(n,None) for n in range(50)}
            self.assertTrue(valid(dict(moves=list(moves),wins=v)))
            v['0']=[moves[0]]
            self.assertFalse(valid(dict(moves=list(moves),wins=v)))
