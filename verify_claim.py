"""Validate a model's explicit claims. No answer generation, code evaluation or I/O."""
import json
from collections import Counter
from live import unique

def integer(n,lo,hi):
    return type(n) is int and lo<=n<=hi

def valid(data):
    if type(data) is not dict:return False
    if set(data)=={'word','counts','distinct'}:
        word=data['word']; counts=data['counts']
        return (type(word) is str and word.isalpha() and 0<len(word)<=256
                and type(counts) is dict and all(integer(v,1,len(word)) for v in counts.values())
                and counts==dict(Counter(word)) and integer(data['distinct'],1,len(word))
                and data['distinct']==len(counts))
    if set(data)!={'moves','wins'}:return False
    moves=data['moves']; wins=data['wins']
    if not (type(moves) is list and 0<len(moves)<=24 and all(integer(k,1,5000) for k in moves)
            and len(set(moves))==len(moves) and type(wins) is dict and 0<len(wins)<=64):return False
    for n,row in wins.items():
        if not (type(n) is str and n.isascii() and n.isdecimal() and len(n)<=4 and n==str(int(n))
                and int(n)<=5000 and type(row) is list and len(row)<=len(moves)
                and all(type(k) is int and k in moves for k in row) and len(set(row))==len(row)):return False
    # One pile, no repeated last move, player without a legal move loses.
    table=[set()]
    for n in range(1,max(map(int,wins))+1):
        table.append({k for k in moves if k<=n and not table[n-k].difference([k])})
    return all(set(v)==table[int(n)] for n,v in wins.items())

def inspect_claim(text):
    rows=[s[3:].strip() for s in text.splitlines() if s.startswith('核驗 ')]
    if not rows:return 'unchecked'
    if len(rows)!=1 or len(rows[0])>8192:return 'invalid'
    try:
        return 'consistent' if valid(json.loads(rows[0],object_pairs_hook=unique)) else 'conflict'
    except (ValueError,TypeError,RecursionError):
        return 'invalid'
