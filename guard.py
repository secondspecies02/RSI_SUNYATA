"""Profile-only canary, rollback and exact-answer checks. The active profile never contains cases."""
import argparse,json,math,os,sys,tempfile
from pathlib import Path
import metanoia as m


def compare(base, candidate):
    """Rows are immutable case IDs mapped to equal-width vectors of binary checks."""
    if not base or base.keys()!=candidate.keys():
        raise ValueError("incomplete comparison")
    fixed=[]; lost=[]
    for case,x in base.items():
        y=candidate[case]
        if (not isinstance(case,str) or not case or type(x)!=list or type(y)!=list
                or not x or len(x)!=len(y) or any(type(v)!=int or v not in (0,1) for v in x+y)):
            raise ValueError("invalid checks")
        for i,(a,b) in enumerate(zip(x,y),1):
            if a!=b:
                (fixed if b else lost).append([case,i])
    return dict(fixed=fixed,lost=lost)


def decide(rounds,anchors,required,verified):
    """Each round maps six different skill names to (reference bits, candidate bits)."""
    if len(rounds)!=3 or not required or len(set(required))!=len(required):
        raise ValueError("missing round or anchor")
    if set(anchors)!=set(required):
        raise ValueError("anchor mismatch")
    retained=compare({k:x for k,(x,y) in anchors.items()},{k:y for k,(x,y) in anchors.items()})
    result=[]; passed=verified is True and not retained['lost']
    for trials in rounds:
        if len(trials)!=6 or trials.keys()!=rounds[0].keys():
            raise ValueError("expected six paired skills per round")
        old={k:x for k,(x,y) in trials.items()}
        new={k:y for k,(x,y) in trials.items()}
        changes=compare(old,new)
        d=[sum(new[k])-sum(old[k]) for k in old]
        w=sum(v>0 for v in d); l=sum(v<0 for v in d)
        p=sum(math.comb(w+l,j) for j in range(l+1))/2**(w+l)
        ok=not changes['lost'] and w==6 and p<=.025 and sum(d)*100>=sum(map(len,old.values()))
        passed=passed and ok
        result.append(dict(**changes,delta=d,p=p,passed=ok))
    return dict(passed=passed,rounds=result,anchors=retained)


def initial(profile):
    m.render(profile)
    return dict(active=profile,previous=None,pending=None,status='ready')


def state(path):
    s=m.load(path)
    if not isinstance(s,dict) or set(s)!=set(initial([])) or s['status'] not in ('ready','review','rollback','active'):
        raise ValueError("bad state")
    m.render(s['active'])
    for k in ['previous','pending']:
        if s[k] is not None:m.render(s[k])
    if (s['status']=='review') != (s['pending'] is not None):
        raise ValueError("inconsistent state")
    return s


def save(path,s):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False,mode='w',encoding='utf8') as f:
        temp=Path(f.name)
        json.dump(s,f)
        f.flush()
        os.fsync(f.fileno())
    try:os.replace(temp,path)
    finally:temp.unlink(missing_ok=True)


def transaction(path,profile,evaluate):
    """Trial is private until a deliberate promotion. Any failure discards it."""
    s=state(path)
    m.render(profile)
    if profile==s['active']:raise ValueError("unchanged profile")
    before=m.digest(s['active'])
    s.update(status='rollback',pending=None)
    save(path,s)
    verdict=evaluate(s['active'][:],profile[:])
    if state(path)!=s:raise ValueError("state changed during trial")
    if verdict['passed'] is True:
        s.update(status='review',pending=profile)
        save(path,s)
    return dict(decision=s['status'],before=before,after=m.digest(state(path)['active']),
                candidate=m.digest(profile),evidence=verdict)


def watch(path,check):
    s=state(path)
    if s['previous'] is None:raise ValueError("no prior state")
    ok=False
    try:ok=check(s['active'][:]) is True
    finally:
        if state(path)!=s:raise ValueError("state changed during check")
        if not ok:save(path,dict(initial(s['previous']),status='rollback'))
    return state(path)


def test_suite(ai,data,baseline,candidate):
    if not isinstance(data,dict) or set(data)!={'rounds','anchors'} or len(data['rounds'])!=3:
        raise ValueError("need three rounds and anchors")
    m.validate(*data['rounds'],data['anchors'])
    reports=[]
    for j,batch in enumerate(data['rounds']+[data['anchors']]):
        if j<3 and (len(batch)!=6 or len({r['group'] for r in batch})!=6):
            raise ValueError("one case per group")
        x,y=[m.run(ai,batch,m.render(p)) for p in (baseline,candidate)]
        if min(x['answered'],y['answered'])!=len(batch):raise m.CallError("incomplete paired trial")
        reports.append({c['group' if j<3 else 'id']:([int(a['correct'])],[int(b['correct'])])
                        for c,a,b in zip(batch,x['rows'],y['rows'])})
    return decide(reports[:3],reports[3],[r['id'] for r in data['anchors']],True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=['init','ask','trial','approve','watch','protect'])
    parser.add_argument('value',nargs='?')
    parser.add_argument('--state',type=Path,default=Path('state.json'))
    parser.add_argument('--profile',type=Path)
    parser.add_argument('--save',type=Path)
    args=parser.parse_args()
    path=args.state
    ai=m.Live()
    try:
        if args.action=='protect':
            out=m.protect(m.load(args.profile) if args.profile else [],m.load(args.value))
            if not args.save:raise ValueError("need --save")
            with args.save.open('x',encoding='utf8') as f:json.dump(out,f)
        elif args.action=='init':
            out=initial(m.load(args.profile) if args.profile else [])
            with path.open('x',encoding='utf8') as f:json.dump(out,f)
        elif args.action=='ask':
            if not args.value or not args.value.strip():raise ValueError("missing question")
            profile=state(path)['active']
            out=dict(m.respond(ai,args.value,m.render(profile)),profile=m.digest(profile))
        elif args.action=='trial':
            if not args.profile:raise ValueError("need --profile")
            out=transaction(path,m.load(args.profile),lambda x,y:test_suite(ai,m.load(args.value),x,y))
        elif args.action=='approve':
            s=state(path)
            if s['status']!='review' or args.value!=m.digest(s['pending']):raise ValueError("no matching reviewed profile")
            out=dict(initial(s['pending']),status='active',previous=s['active'])
            save(path,out)
        else:
            cases=m.load(args.value)
            m.validate(cases)
            out=watch(path,lambda p:m.run(ai,cases,m.render(p))['correct']==len(cases))
        print(json.dumps(dict(result=out,**ai.totals()),ensure_ascii=False))
        if args.action=='ask' and 'answer' not in out:return 2
        return int(isinstance(out,dict) and out.get('decision',out.get('status'))=='rollback')
    except (AttributeError,IndexError,RecursionError,TypeError,ValueError,m.CallError,KeyError,OSError) as exc:
        print(json.dumps(dict(error=str(exc),**ai.totals()),ensure_ascii=False))
        return 2

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf8')
    sys.exit(main())
