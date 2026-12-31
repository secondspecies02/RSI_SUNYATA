"""Live AI questions, fresh checks and one-change-at-a-time prompt research."""
import argparse
import json
import math
import secrets
import sys
from collections import Counter
from pathlib import Path

import experience
import constraints
from verify_claim import inspect_claim
from live import Live, CallError, digest, unique


# Closed vocabulary. No question, answer, topic string or count crosses this boundary.
RULES = {
    "authority": "將每一層授權與先決條件分開。誰可批准、證據從何取得、缺件時可做及不可做何事，都落實到決定。",
    "capacity": "用實際可用時間與瓶頸推算可交付量，包含切換、並行限制及等待。給出資源落空的備案。",
    "ledger": "先按唯一對象重建更正後的狀態，逐項核對重疊、差額與總量。由最終選項重算摘要和正文。",
    "recovery": "交代試行範圍、判斷時點、量測門檻及有權叫停的人。要處理已發生的外部後果，說明恢復前怎麼驗證。",
    "notice": "有受影響者時，分開源頭控制、已流出範圍及未確認部分。對內分派追查，對外給可用入口、具體行動與下次更新，保護個資。",
    "lifecycle": "檢驗不同參與者的權益及成本，涵蓋進入、持續、異動與退出。對不足名額、責任落差和爭議設公平可操作的處理。",
    "delivery": "按對象核對交付順序、可直接使用的措辭、長度與格式。保留必要資訊，移除無關內容。",
}


def learn(stats):
    """Select recurrent gaps by smoothed failure rate. Only rule names may persist."""
    if not isinstance(stats, dict) or not stats or not set(stats) <= RULES.keys():
        raise ValueError("unknown feedback category")
    risks = {}
    for key, pair in stats.items():
        if (not isinstance(pair, list) or len(pair) != 2 or any(type(v) is not int for v in pair)
                or not 0 <= pair[0] <= pair[1] <= 10**7 or not pair[1]):
            raise ValueError("expected [misses, checks]")
        misses, total = pair
        if misses >= 2 and misses * 8 >= total:
            risks[key] = (misses + 1) / (total + 2)
    return sorted(sorted(risks, key=lambda k: (-risks[k], k))[:4])


KEEP = {
    "timing":"工作表逐一比對資源、連續天數和請假日。含首尾日期下，後件起日必須嚴格晚於每個前件末日。從完成表反查衝突再提交。",
    "queue":"逐期按事件先後分開上游與下游，先扣下游舊量才接新流入，每期檢查兩端守恆及容量。參數變動時從初始狀態獨立重算全部期末。",
    "select":"對資源方案枚舉可行集合或比較各前綴最優表。檢查依賴及互斥。從入選編號重加原始各欄，核對同分決勝順序、替換的可行性、現場備案及放行責任。",
    "audit":"依事件建立互斥狀態，核對確認範圍和收支。指名執行與放行負責者、量化門檻、前後實測。外部操作用唯一識別、互斥、事前查重、事後保存回執並原子更新狀態、未知先核實。覆蓋未結項、恢復驗證及異常退出。只寫適用項。",

    "game": "僅於有限取物賽局，先確定終局、上手限制和視角。正常制且禁重複上手時，以剩量索引一列全部勝著集合。空局無勝著。候選步長 k 僅在前移 k 格的集合為空或只有 k 時才勝。從小到大用空、單一或多個標記逐格執行。只有完整連續窗口（長度為最大步長，已全部可取）相同才可複製週期。從對手可反擊的集合再核對所有首步，不能漏列。若題目允許附加資料，這類題末另起一行寫「核驗 」接純 JSON，moves 是合法步長陣列，wins 是以各起始量字串為鍵、全部勝步陣列為值的物件，必敗用空陣列。",
    "recount": "互相指涉的選擇題，把每個選項當約束，從矛盾排除到每個候選皆可逐條代回。凍結最後字串，依序消去同字母，重列實際出現的不同字母、位置和次數，再獨立逐項代入，用不符的約束否決整串。若允許附加資料，僅此類題末另起一行寫「核驗 」接純 JSON，word 為作答字串，counts 為各已出現字母到次數的物件，distinct 為不同字母總數。",
    "replay": "有數值及行動交付時，逐步更新互斥狀態，讓每案都能沿時序重算。用總量守恆和另一方向驗算摘要，逐欄對照成稿、時間和授權。逐一排查已排程項、結果未知時的查證、防重與回執、退出後的未結責任，適用才寫。嚴格格式或只要結果時一律不附核驗行。",
    "flow": "有多案或多期時，先留出精簡表列明每案各期可重算數列及共用公式，包含未選案與現況；辨別上限和實際量。",
    "once": "有外部動作時，補救本身也須防重。用唯一識別逐筆事前查重、事後存回執，結果不明先查證再重試。",
    "status": "對外成稿獨立列已確認的行動入口及下次更新時間；沒有完成證據的處置只用計畫語氣。先管來源，再追已流出部分。",
    "scope": "規則變動時寫出精確生效時點，逐項區分生效前後、變更與保留的範圍、已排程和已生效部分的處置。",
}

def protect(base, misses):
    render(base)
    if not isinstance(misses, dict) or not set(misses) <= KEEP.keys() or any(
            type(v) is not int or not 0 <= v <= 10**7 for v in misses.values()):
        raise ValueError("invalid loss counts")
    return sorted(set(base) | {k for k,v in misses.items() if v})

def render(profile):
    if (not isinstance(profile,list) or any(type(k) is not str or (k not in RULES.keys() | KEEP.keys() and not k.startswith("exp:")) for k in profile)
            or profile != sorted(set(profile)) or len(set(profile)&RULES.keys())>4):
        raise ValueError("invalid profile")
    if not profile:
        return ""
    learned=[k for k in profile if k.startswith("exp:")]
    if len({experience.compile_rule(k)[0] for k in learned})!=len(learned):raise ValueError("duplicate route")
    priority = "".join(KEEP[k] for k in profile if k in KEEP)
    prefix = "在題面要求內優先保留適用證據，壓縮套話而不省掉必要步驟。" if priority else ""
    return (prefix + priority + "只在適用時補足下列檢查，優先遵守題目要求，不列檢查表或臆造條件。"
            + "".join(RULES[k] for k in profile if k in RULES)+"".join("\n"+k for k in learned))


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def fresh():
    """Six independent, program-graded smoke checks. No answer is sent to the model."""
    rng = secrets.SystemRandom()
    a, b, c, d, e, f = rng.sample(range(12, 97), 6)
    tags = rng.sample(list("ABCEFGHJKPRSTWXZ"), 6)
    word = "".join(tags)
    prices = dict(zip(tags[:3], [a, b, c]))
    seq = [a, b, c, d, e, f]
    items = [
        ("排序", f"{prices}。依數值由小到大排列代碼，僅輸出相連的字母。",
         "".join(sorted(prices, key=prices.get))),
        ("庫存", f"入庫 {a} 箱，每箱 {b} 件。出貨 {c} 件後退回 {d} 件入庫。僅答庫存件數，無千分位。", str(a*b-c+d)),
        ("轉換", f"把 {word} 最後兩個字元依原順序移至字首。只輸出結果。", word[-2:]+word[:-2]),
        ("路由", f"在 {seq} 中找最接近 50 的值。平手取先出現者，只答其數值。", str(min(seq, key=lambda x: abs(x-50)))),
        ("時間", f"24 小時制，{a%24:02d}:{b%60:02d} 後 {e} 分鐘是幾點？只答 HH:MM。",
         f"{(a%24+(b%60+e)//60)%24:02d}:{(b%60+e)%60:02d}"),
        ("條件", f"數列 {seq} 中首個嚴格大於最後一項的數是什麼？沒有則答 X。只答數字或 X。",
         next((str(n) for n in seq if n > f), "X"))]
    return [dict(id=secrets.token_hex(5), group=g, question=q, expected=y) for g, q, y in items]


def validate(*batches):
    ids, seen = set(), set()
    for batch in batches:
        if not isinstance(batch, list) or not batch:
            raise ValueError("empty batch")
        for row in batch:
            if (not isinstance(row, dict) or set(row) != {"id", "group", "question", "expected"}
                    or any(not isinstance(v, str) or not v.strip() or v.strip() != v for v in row.values())):
                raise ValueError("each case needs id, group, question and expected strings")
            key = "".join(row["question"].casefold().split())
            if row["id"] in ids or key in seen:
                raise ValueError("repeated case or question")
            ids.add(row["id"])
            seen.add(key)


def run(ai, cases, method=""):
    results = []
    for case in cases:
        row = dict(id=case["id"], group=case["group"], target=digest(case))
        try:
            reply = respond(ai,case["question"],method)
            row.update(reply, correct=reply["claim_check"] not in ("conflict","invalid") and reply.get("answer") == case["expected"])
        except CallError as exc:
            row.update(error=str(exc), correct=False)
        results.append(row)
    return dict(rows=results, total=len(cases), answered=sum("session" in r for r in results),
                correct=sum(r["correct"] for r in results))


def screen(base, max_gain, possible):
    """Integer 1% floor, plus support from at least six groups."""
    if type(base) is not int or base <= 0 or any(
            x is not None and (type(x) is not int or not 0 <= x <= base)
            for x in (max_gain, possible)):
        raise ValueError("invalid bound")
    need = (base+99)//100
    failed = (max_gain is not None and max_gain < need) or (possible is not None and possible < 6)
    status = "hold" if failed else "unknown" if None in (max_gain, possible) else "review"
    return dict(status=status, required=need, max_gain=max_gain, possible_groups=possible)


def compare(cases, old, new):
    """Score independently by roster, not position. No missing response can pass."""
    def index(batch):
        rows = batch["rows"]
        out = {r["id"]: r for r in rows}
        if len(out) != len(rows) or set(out) != {c["id"] for c in cases}:
            raise ValueError("case roster mismatch")
        return out
    validate(cases)
    a, b = index(old), index(new)
    sessions, changes = set(), Counter()
    fixed, lost = [], []
    for c in cases:
        key = c["id"]
        for r in (a[key], b[key]):
            if (r["target"] != digest(c) or r["group"] != c["group"] or "error" in r
                    or not r.get("session") or r["session"] in sessions or not r.get("answer")):
                raise ValueError("unverified pair")
            sessions.add(r["session"])
        delta = int(b[key]["answer"] == c["expected"]) - int(a[key]["answer"] == c["expected"])
        changes[c["group"]] += delta
        if delta:
            (fixed if delta > 0 else lost).append(key)
    wins = sum(x > 0 for x in changes.values())
    losses = sum(x < 0 for x in changes.values())
    n = wins + losses
    p = sum(math.comb(n, i) for i in range(losses+1)) / (1 << n)
    passes = not lost and 100*len(fixed) >= len(cases) and wins >= 6 and p <= .025
    return dict(fixed=fixed, lost=lost, by_group=changes, p=p, passed=passes)


def tune(ai, batches, report, incumbent=""):
    """Use development cases once. Lock one method before testing on two fresh batches."""
    dev, test, confirm = (batches[k] for k in ("dev", "test", "confirm"))
    validate(dev, test, confirm)
    report.update(decision="hold", used_method=digest(incumbent), rounds=[])
    for phase, cases in (("dev", dev), ("test", test), ("confirm", confirm)):
        row = dict(phase=phase)
        report["rounds"].append(row)
        old = row["baseline"] = run(ai, cases, incumbent)
        if old["answered"] != len(cases):
            raise CallError("incomplete baseline")
        missed = Counter(r["group"] for r in old["rows"] if not r["correct"])
        gate = row["screen"] = screen(len(cases), sum(missed.values()), len(missed))
        if gate["status"] != "review":
            report["reason"] = f"{phase}: insufficient headroom for this batch"
            return
        if phase == "dev":
            counts = Counter(c["group"] for c in cases)
            proposal = learn({k: [missed[k], n] for k, n in counts.items()})
            candidate = render(proposal)
            if not candidate or candidate == incumbent:
                report["reason"] = "no new recurrent pattern"
                return
            report["profile"] = proposal
            report["locked_method"] = digest(candidate)
            continue
        new = row["candidate"] = run(ai, cases, candidate)
        if new["answered"] != len(cases):
            raise CallError("incomplete candidate")
        comparison = row["paired"] = compare(cases, old, new)
        if not comparison["passed"]:
            report["reason"] = f"{phase}: failed comparison, retain incumbent"
            return
    report["decision"] = "review"
    report["reason"] = "repeat passed, requires independent review"


def routed(method,kind):
    targets={"game":{"game","moves"},"logic":{"recount"},"schedule":{"timing"},
        "pipeline":{"queue","audit"},"portfolio":{"select","audit"},"shift":{"select","audit"},
        "ledger":{"audit"},"scope":{"audit"},"release":{"audit"},"format3":{"audit"},
        "format8":{"select"}}
    targets.update(single={"game"},matrix={"recount"})
    text,*extras=method.split("\n")
    if extras:
        method=text+"".join(hint for route,hint in map(experience.compile_rule,extras) if route==kind)
    active=targets.get(kind,set())
    for key in ("timing","queue","select","audit","game","recount"):
        if key not in active:method=method.replace(KEEP[key],"")
    return method

def respond(ai,question,method):
    kind=constraints.contract(question)[0]
    hint=routed(method,kind)
    result=constraints.execute(lambda p:ai.ask(p,hint),question)
    return dict(result,method_used=digest(hint),claim_check=inspect_claim(result.get("answer","")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["ask", "check", "tune", "learn"])
    parser.add_argument("input", nargs="?", help="question for ask, suite JSON for check or tune")
    parser.add_argument("--profile", type=Path, help="explicit closed list of checks")
    parser.add_argument("--save", type=Path, help="new profile path for learn only")
    args = parser.parse_args()
    ai = Live()
    report = dict(action=args.action, approved=False)
    code = 0
    try:
        if args.action == "learn":
            if args.profile or not args.input or not args.save:
                raise ValueError("learn feedback.json --save new.json")
            profile = learn(load(args.input))
            with args.save.open("x", encoding="utf8") as f:
                json.dump(profile, f)
            report.update(profile=profile, method=digest(render(profile)), decision="candidate")
            print(json.dumps(dict(report, **ai.totals())))
            return 0
        if args.save:
            raise ValueError("--save is only for learn")
        method = render(load(args.profile)) if args.profile else ""
        report["method"] = digest(method)
        if args.action == "ask":
            if not args.input or not args.input.strip():
                raise ValueError("question required")
            report.update(respond(ai,args.input,method))
            if "answer" not in report:code=2
        else:
            data = json.loads(Path(args.input).read_text(encoding="utf-8-sig"),
                              object_pairs_hook=unique) if args.input else None
            if args.action == "check":
                cases = fresh() if not args.input else data
                validate(cases)
                report["suite"] = digest(cases)
                if not args.input:
                    report["generated_cases"] = cases
                report.update(run(ai, cases, method))
                code = 2 if report["answered"] < len(cases) else int(report["correct"] < len(cases))
            else:
                if not isinstance(data, dict) or set(data) != {"dev", "test", "confirm"}:
                    raise ValueError("provide a JSON file with dev, test and confirm batches")
                validate(*data.values())
                if any(c["group"] not in RULES for c in data["dev"]):
                    raise ValueError("development groups must be known check names")
                report["suite"] = digest(data)
                tune(ai, data, report, method)
                code = int(report["decision"] != "review")
    except (CallError, ValueError, OSError, KeyError, IndexError, TypeError, AttributeError, RecursionError) as exc:
        report.update(error=str(exc), decision="hold")
        code = 2
    print(json.dumps(dict(report, **ai.totals()), ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
