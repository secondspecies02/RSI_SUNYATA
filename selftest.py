"""Diverse, deterministic preflight checks. Fail closed on a checker disagreement."""
import json,re,itertools
from collections import Counter

def ensure(b):
    if not b:raise ValueError('validator disagreement')
def secondary(d):
    op=d['op'];x=d['data']
    if op=='pipeline':
        (a,b),arr,out,limit,speed=x;ends=[]
        for u,v in zip(arr,out):
            have=a+u;free=limit-max(b-v,0)
            a=max(0,have-speed,have-free)
            b=limit-free+have-a;ends.append(a)
        return [a,b,max(ends)]
    if op=='portfolio':
        item,h,mutex,needs,money=x
        scores=[]
        for n in range(len(item)+1):
            for ids in itertools.combinations(range(1,len(item)+1),n):
                if any(set(ab)<=set(ids) for ab in mutex) or any(i in ids and j not in ids for i,j in needs):continue
                c,v,t=[sum(item[i-1][j] for i in ids) for j in range(3)]
                if c<=money and t<=h:scores.append((-v,c,t))
        v,c,t=min(scores);return [-v,c,t]
    if op=='ledger':
        n,ok,w,b,f,k=x;never=n-ok-w+b
        return [ok*k,n-never-ok-f,(never+f)*k]
    if op=='scope':
        n,a,b,j,l,r=x;both=j+r-l
        return [a-both,b-j,both]
    if op=='release':
        n,p,raw,dup,miss=x
        last=max([0]+[i for i,(a,b,c) in enumerate(zip(raw,dup,miss),1) if c or (a-b)*100>n*p])
        return [divmod(n*p,100)[0],sum(raw)-sum(dup),len(raw)-last]
    if op=='shift':
        events,gap=x
        # Best compatible suffix by first job, independently of finish-time ordering.
        rows=sorted(events,reverse=True);front=[]
        for a,b,v in rows:
            future=max([(0,0,0)]+[score for start,score in front if start>=b+gap])
            front.append((a,(v+future[0],a-b+future[1],future[2]-1)))
        v,time,count=max(s for _,s in front);return [v,-time,-count]
    raise ValueError('unrecognized data')

def preflight(q,spec,valid):
    kind,data,_=spec
    lines=[s[4:] for s in q.splitlines() if s.startswith('資料列 ')]
    if lines:
        ensure(len(lines)==1)
        row=json.loads(lines[0]);ensure(row['op']==kind and secondary(row)==data)
    if kind in ('game','moves','single'):
        steps,nums=data
        ensure(len(steps)==len(set(steps)) and 0<min(steps) and max(steps)<=5000 and len(steps)<=24)
        ensure(0<len(nums)<=64 and max(map(int,nums))<=5000 and min(map(int,nums))>=0)
        if kind=='game':
            quantities=re.findall(r'([0-9]+)\s*顆',q)
            ensure(quantities==[str(steps[-1])]+nums)
        # Track previous move explicitly, contrast with set subtraction in the checker.
        winners=[]
        for n in range(max(map(int,nums))+1):
            choices=[j for j in steps if j<=n and not winners[n-j][j]]
            winners.append({last:any(j!=last for j in choices) for last in steps})
            if str(n) in nums:ensure(valid({'moves':steps,'wins':{str(n):choices}}))
    if kind=='schedule':
        lens,dep,skills,leave=data
        ensure(len(lens)==len(re.findall(r'[A-Z]\s*\d+\s*天',q)))
        ensure(sum(bool(x) for x in dep.values())==q.count('要等') and len(skills)==q.count('會做'))
        ensure(len(leave)-1==q.count('請假'))
        done=set()
        for _ in lens:done.update(k for k,v in dep.items() if v<=done)
        ensure(done==set(lens))
    if kind=='logic':ensure(len(data)==q.count('題：'))
    if kind=='writing':
        h,s,_,l,_,a,b,c=data
        ensure(1<=min(l,a,c)<=max(l,a,c)<=len(h) and 1<=b<=s)
    if kind=='open' and ('每次只能拿' in q and '無法合法行動' in q and '對手上一次' in q):
        raise ValueError('unresolved move rule')

def matrix(q):
    abc=re.search(r'每列依 ([A-Z]+) 順序',q)[1]
    rules=[]
    for row in q.splitlines()[1:]:
        rule,_,values=row.partition('[')
        opts=json.loads('['+values)
        ensure(len(opts)==len(abc) and all(type(n)==int for n in opts))
        code=re.findall('[A-Z]',rule)
        if '種類數' in rule:tag='distinct'
        elif '末位' in rule:tag='last'
        elif '首個' in rule:tag='first'
        elif '個數' in rule:tag='count'
        else:raise ValueError('unrecognized statistic')
        rules.append((tag,code[-1] if code else None,opts))
    ensure(1<=len(rules)<=26)
    return abc,rules

def check_matrix(spec,word):
    abc,rules=spec
    if len(word)!=len(rules) or not set(word)<=set(abc):return ['字串格式錯誤']
    bad=[]
    for i,(tag,k,options) in enumerate(rules):
        if tag=='last':target=word.count(word[-1])
        elif tag=='first':target=word.find(k)+1
        elif tag=='distinct':target=len(set(word))
        else:target=word.count(k)
        if target!=options[abc.index(word[i])]:bad.append(f'第{i+1}列和整串不一致')
    return bad
