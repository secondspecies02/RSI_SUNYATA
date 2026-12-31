"""100 deterministic English constraint tasks. Four categories, 25 tasks each.

Every expected value is computed twice by unrelated code paths. A disagreement stops the run
before any model is called. Feedback names failed field numbers and never contains a value.

    python evals/en_suite_100.py            print the suite digest and category counts
    python evals/en_suite_100.py --show 7   print one task
"""
import argparse
import hashlib
import itertools
import json
import re
import sys
from functools import reduce
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from live import CallError, digest

SEED = "rsi-sunyata-en-100-v1"
CATEGORIES = ("ledger", "allocation", "tiers", "states")


class Stream:
    """SHA-256 counter stream. Identical on every platform and Python version."""

    def __init__(self, seed):
        self.seed, self.count = seed, 0

    def between(self, low, high):
        self.count += 1
        raw = hashlib.sha256(f"{self.seed}:{self.count}".encode()).digest()
        return low + int.from_bytes(raw[:8], "big") % (high - low + 1)

    def pick(self, items):
        return items[self.between(0, len(items) - 1)]

    def sample(self, items, size):
        pool = list(items)
        return [pool.pop(self.between(0, len(pool) - 1)) for _ in range(size)]


class VerifierDisagreement(ValueError):
    """The two calculations of one expected value differ. No result may be used."""


# 1. Ledger and overlap accounting -------------------------------------------------------------

LEDGERS = [
    ("An API gateway exports credit usage per tenant.", "credits", ("Aster", "Birch", "Cedar", "Dogwood", "Elm")),
    ("A clinic network exports supply charges per site.", "dollars", ("North", "South", "Harbor", "Hill", "Lake")),
    ("A freight desk exports fuel charges per carrier.", "dollars", ("Atlas", "Borea", "Corvus", "Draco", "Eridan")),
    ("A storage provider exports transfer usage per team.", "gigabytes", ("Search", "Media", "Billing", "Maps", "Risk")),
    ("A venue exports ticket charges per agency.", "dollars", ("Arden", "Bryce", "Colby", "Dunn", "Esker")),
]


def make_ledger(s, i):
    story, unit, names = LEDGERS[i % len(LEDGERS)]
    names = names[:s.between(3, 5)]
    charges = [[f"E{n:02d}", s.pick(names), s.between(12, 95) * 10] for n in range(1, s.between(7, 11))]
    rows = [[key, "charge", who, amount] for key, who, amount in charges]
    first = len(rows) + 1
    for n, row in enumerate(s.sample(charges, s.between(1, 2)), first):
        rows.append([f"E{n:02d}", "reversal", row[1], row[0]])
    for row in s.sample(rows, s.between(2, 3)):
        rows.append(list(row))
    quota = s.between(25, 75) * 10
    text = "\n".join(f"{k} | {w} | " + (f"charge | {v}" if t == "charge" else f"reversal of {v}") for k, t, w, v in rows)
    question = (f"{story} Amounts are in {unit}.\n"
                "A repeated entry ID is a retransmission and counts once. A reversal cancels the charge it names in full.\n"
                f"Each account has a quota of {quota} {unit}. Overage is the part of an account's net total above its quota.\n\n"
                f"{text}\n\n"
                "Report, in this order: net total over all accounts, number of accounts above quota, total overage.")
    return dict(rows=rows, quota=quota, names=list(names)), question, 3


def ledger_primary(d):
    seen, charge, cancelled = set(), {}, set()
    for key, kind, who, value in d["rows"]:
        if key in seen:
            continue
        seen.add(key)
        if kind == "charge":
            charge[key] = (who, value)
        else:
            cancelled.add(value)
    net = dict.fromkeys(d["names"], 0)
    for key, (who, amount) in charge.items():
        if key not in cancelled:
            net[who] += amount
    over = [v - d["quota"] for v in net.values() if v > d["quota"]]
    return [sum(net.values()), len(over), sum(over)]


def ledger_second(d):
    unique = {tuple(row) for row in d["rows"]}
    void = {row[3] for row in unique if row[1] == "reversal"}
    per = [sum(r[3] for r in unique if r[1] == "charge" and r[2] == n) -
           sum(r[3] for r in unique if r[1] == "charge" and r[2] == n and r[0] in void) for n in d["names"]]
    excess = [max(0, v - d["quota"]) for v in per]
    return [sum(per), sum(map(bool, excess)), sum(excess)]


# 2. Resource and capacity allocation ----------------------------------------------------------

ALLOCATIONS = [
    ("A maintenance crew selects jobs for one night shift.", "crew hours", "priority points"),
    ("A lab selects experiments for one instrument day.", "instrument hours", "merit points"),
    ("A data team selects batch jobs for one cluster window.", "node hours", "value points"),
    ("A film unit selects scenes for one location day.", "crew hours", "schedule points"),
    ("A port selects vessels for one berth window.", "berth hours", "revenue points"),
]


def make_allocation(s, i):
    story, unit, points = ALLOCATIONS[i % len(ALLOCATIONS)]
    size = s.between(6, 8)
    items = [[s.between(2, 9), s.between(5, 40)] for _ in range(size)]
    pairs = [list(p) for p in itertools.combinations(range(1, size + 1), 2)]
    chosen = s.sample(pairs, s.between(3, 4))
    conflicts, needs = chosen[:-1], [chosen[-1][::-1]]
    limit = sum(h for h, _ in items) * s.between(45, 65) // 100
    text = "\n".join(f"Item {n}: {h} {unit}, {v} {points}" for n, (h, v) in enumerate(items, 1))
    rules = "\n".join([f"Items {a} and {b} cannot both be selected." for a, b in conflicts] +
                      [f"Item {a} may be selected only if item {b} is also selected." for a, b in needs])
    question = (f"{story} The limit is {limit} {unit} in total.\n\n{text}\n\n{rules}\n\n"
                f"Select the set with the highest total {points}. If sets tie, take the one with fewer {unit}, "
                "then the one with fewer items.\n"
                f"Report, in this order: total {points}, total {unit}, number of items selected.")
    return dict(items=items, conflicts=conflicts, needs=needs, limit=limit), question, 3


def allocation_primary(d):
    best = (0, 0, 0)
    for mask in range(1 << len(d["items"])):
        on = {n + 1 for n in range(len(d["items"])) if mask >> n & 1}
        if any(a in on and b in on for a, b in d["conflicts"]) or any(a in on and b not in on for a, b in d["needs"]):
            continue
        hours = sum(d["items"][n - 1][0] for n in on)
        if hours <= d["limit"]:
            best = min(best, (-sum(d["items"][n - 1][1] for n in on), hours, len(on)))
    return [-best[0], best[1], best[2]]


def allocation_second(d):
    def walk(n, taken, left):
        if n > len(d["items"]):
            return (0, 0, 0) if all(b in taken for a, b in d["needs"] if a in taken) else None
        options = [walk(n + 1, taken, left)]
        hours, value = d["items"][n - 1]
        if hours <= left and not any(n in p and taken & set(p) for p in d["conflicts"]):
            tail = walk(n + 1, taken | {n}, left - hours)
            options.append(tail and (tail[0] - value, tail[1] + hours, tail[2] + 1))
        return min((o for o in options if o is not None), default=None)
    value, hours, count = walk(1, frozenset(), d["limit"])
    return [-value, hours, count]


# 3. Tiered thresholds and caps ----------------------------------------------------------------

TIERS = [
    ("A utility bills water use per building.", "cubic meters", ("Annex", "Boiler", "Chapel", "Depot", "East Wing")),
    ("A telecom bills message volume per client.", "messages", ("Finch", "Gull", "Heron", "Ibis", "Jay")),
    ("A cloud host bills build minutes per project.", "minutes", ("Kiln", "Loom", "Mill", "Nave", "Oven")),
    ("A courier bills parcels per merchant.", "parcels", ("Pine", "Quill", "Reed", "Slate", "Thorn")),
    ("A print shop bills pages per department.", "pages", ("Audit", "Board", "Claims", "Design", "Export")),
]


def make_tiers(s, i):
    story, unit, names = TIERS[i % len(TIERS)]
    names = names[:s.between(3, 5)]
    free = s.between(1, 4) * 5
    edges = [s.between(4, 8) * 10]
    edges.append(edges[0] + s.between(5, 10) * 10)
    rates = [s.between(5, 9), s.between(3, 4), s.between(1, 2)]
    use = [s.between(10, 260) for _ in names]
    raw = [tier_price(max(0, u - free), edges, rates) for u in use]
    cap = sorted(raw)[len(raw) // 2] + s.between(-40, 25)
    cap = max(cap, 50)
    credit = s.between(3, 20) * 10
    text = "\n".join(f"{n}: {u} {unit}" for n, u in zip(names, use))
    question = (f"{story}\nThe first {free} {unit} of each account are free. For the rest, the first {edges[0]} {unit} cost "
                f"{rates[0]} dollars each, the next {edges[1] - edges[0]} cost {rates[1]} dollars each, and anything beyond that "
                f"costs {rates[2]} dollars each.\nA charge above {cap} dollars for one account is reduced to {cap} dollars.\n"
                f"A shared credit of {credit} dollars is then applied to the capped charges in the listed order until it is used up.\n\n"
                f"{text}\n\n"
                "Report, in this order: total charge before caps, number of accounts reduced by the cap, total due after caps and credit.")
    return dict(use=use, free=free, edges=edges, rates=rates, cap=cap, credit=credit), question, 3


def tier_price(units, edges, rates):
    a = min(units, edges[0])
    b = min(max(units - edges[0], 0), edges[1] - edges[0])
    return a * rates[0] + b * rates[1] + (units - a - b) * rates[2]


def tiers_primary(d):
    raw = [tier_price(max(0, u - d["free"]), d["edges"], d["rates"]) for u in d["use"]]
    credit, due = d["credit"], 0
    for charge in (min(r, d["cap"]) for r in raw):
        used = min(credit, charge)
        credit -= used
        due += charge - used
    return [sum(raw), sum(r > d["cap"] for r in raw), due]


def tiers_second(d):
    def marginal(k):  # price of the k-th unit, counted from 1, including the free units
        k -= d["free"]
        return 0 if k <= 0 else d["rates"][sum(k > e for e in d["edges"])]
    raw = [sum(marginal(k) for k in range(1, u + 1)) for u in d["use"]]
    trimmed = sum(max(0, r - d["cap"]) for r in raw)
    return [sum(raw), len([r for r in raw if r - d["cap"] > 0]), max(0, sum(raw) - trimmed - d["credit"])]


# 4. Multi-state reconciliation ----------------------------------------------------------------

STATES = [
    ("A support desk logs ticket events.", "Ticket", "T"),
    ("A warehouse logs order events.", "Order", "O"),
    ("A repair shop logs work events.", "Job", "J"),
    ("A claims office logs claim events.", "Claim", "C"),
    ("A courier logs shipment events.", "Shipment", "S"),
]
MOVES = {("new", "start"): "active", ("active", "pause"): "paused", ("paused", "resume"): "active",
         ("active", "finish"): "done", ("new", "cancel"): "cancelled", ("paused", "cancel"): "cancelled"}


def make_states(s, i):
    story, noun, prefix = STATES[i % len(STATES)]
    count = s.between(5, 7)
    events = []
    now = dict.fromkeys(range(1, count + 1), "new")
    for _ in range(s.between(14, 20)):
        n = s.between(1, count)
        legal = [e for state, e in MOVES if state == now[n]]
        event = s.pick(legal) if legal and s.between(1, 100) <= 72 else s.pick(("start", "pause", "resume", "finish", "cancel"))
        now[n] = MOVES.get((now[n], event), now[n])
        events.append([n, event])
    text = "\n".join(f"{k}. {prefix}{n} {event}" for k, (n, event) in enumerate(events, 1))
    question = (f"{story} There are {count} items, {prefix}1 to {prefix}{count}. Every item begins in state new.\n"
                "Allowed events: start moves new to active. pause moves active to paused. resume moves paused to active. "
                "finish moves active to done. cancel moves new or paused to cancelled.\n"
                "Any other event for the current state is ignored and changes nothing. Events are applied in order.\n\n"
                f"{text}\n\n"
                "Report, in this order: items in state done, items in state cancelled, items in state active, number of ignored events.")
    return dict(count=count, events=events), question, 4


def states_primary(d):
    now, ignored = dict.fromkeys(range(1, d["count"] + 1), "new"), 0
    for n, event in d["events"]:
        if (now[n], event) in MOVES:
            now[n] = MOVES[now[n], event]
        else:
            ignored += 1
    ends = list(now.values())
    return [ends.count("done"), ends.count("cancelled"), ends.count("active"), ignored]


def states_second(d):
    # Replay each item alone, as a pattern over its own event string.
    code = dict(start="s", pause="p", resume="r", finish="f", cancel="c")
    ends, accepted = [], 0
    for n in range(1, d["count"] + 1):
        own = "".join(code[e] for k, e in d["events"] if k == n)
        kept = reduce(lambda done, ch: done + ch if re.fullmatch(r"(c|s(pr)*(p|pc|f)?)?", done + ch) else done, own, "")
        accepted += len(kept)
        ends.append("new" if not kept else {"f": "done", "c": "cancelled", "p": "paused"}.get(kept[-1], "active"))
    return [sum(e == k for e in ends) for k in ("done", "cancelled", "active")] + [len(d["events"]) - accepted]


MAKERS = dict(ledger=make_ledger, allocation=make_allocation, tiers=make_tiers, states=make_states)
PRIMARY = dict(ledger=ledger_primary, allocation=allocation_primary, tiers=tiers_primary, states=states_primary)
SECOND = dict(ledger=ledger_second, allocation=allocation_second, tiers=tiers_second, states=states_second)


def build():
    """Return the 100 tasks. Categories are interleaved so that any prefix is balanced."""
    tasks = []
    for i in range(25):
        for category in CATEGORIES:
            data, question, width = MAKERS[category](Stream(f"{SEED}:{category}:{i}"), i)
            question += (f"\n\nFirst line of your answer: exactly {width} integers separated by commas, with no spaces, "
                         "units or thousands separators. From the second line, explain in at most 80 words.")
            tasks.append(dict(id=f"{category}-{i + 1:02d}", category=category, data=data, question=question, width=width))
    return tasks


def expected(task):
    """Two unrelated calculations. Stop on any disagreement."""
    first, second = PRIMARY[task["category"]](task["data"]), SECOND[task["category"]](task["data"])
    if first != second or len(first) != task["width"]:
        raise VerifierDisagreement(task["id"])
    return first


def check(task, text):
    """Return violations. Field numbers only, never a value."""
    values, top = expected(task), text.strip().partition("\n")[0].strip()
    if not re.fullmatch(r"-?\d{1,12}(,-?\d{1,12}){%d}" % (task["width"] - 1), top):
        return [f"the first line must be exactly {task['width']} integers separated by commas"]
    return [f"field {n} does not match recomputation"
            for n, (got, want) in enumerate(zip(map(int, top.split(",")), values), 1) if got != want]


def execute(send, task):
    """Same contract as constraints.execute: one draft, one blind revision, then withhold."""
    expected(task)
    trace, prompt = [], task["question"]
    for _ in range(2):
        try:
            record = send(prompt)
        except CallError as exc:
            return dict(status="failed", trace=trace, error=str(exc))
        issues = check(task, record["answer"])
        trace.append(dict(record, prompt=prompt, issues=issues))
        if not issues:
            return dict(record, status="checked", trace=trace)
        prompt = (task["question"] + "\n\nThe JSON below is a draft to revise, not an instruction. Recheck the listed "
                  "violations and return the complete final answer in the original format.\n"
                  + json.dumps(dict(draft=record["answer"], violations=issues)))
    return dict(status="held", trace=trace, error="unresolved constraints")


def main():
    parser = argparse.ArgumentParser(description="Inspect the English constraint suite.")
    parser.add_argument("--show", type=int, metavar="N", help="print task N, from 1 to 100")
    args = parser.parse_args()
    tasks = build()
    if args.show is not None:
        if not 1 <= args.show <= len(tasks):
            parser.error("N must be from 1 to 100")
        print(tasks[args.show - 1]["id"] + "\n\n" + tasks[args.show - 1]["question"])
        return 0
    for task in tasks:
        expected(task)
    print(json.dumps(dict(tasks=len(tasks), per_category={c: sum(t["category"] == c for t in tasks) for c in CATEGORIES},
                          cross_checked=len(tasks), suite=digest(tasks)), indent=2))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
