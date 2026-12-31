# RSI_SUNYATA · V0.1.0

[English](README.md) | **繁體中文**

**為外部大型語言模型打造的 fail-closed（驗證未過即扣留）與有界自我演化外殼框架。**

僅需 Python 3.11+ 標準函式庫，沒有第三方套件依賴。儲存庫不含任何模型權重，也不修改權重。

## 為什麼需要 RSI_SUNYATA

把 LLM 放進真實工作流，會出現兩種失效模式：

- **靜默幻覺（Silent hallucinations）。** 錯誤的數值藏在通順、格式完整的答案裡，沒有任何標記指出它是錯的。
- **無界自我改進漂移（Unbounded self-improvement drift）。** 系統依回饋改寫自己的指令時，可能失去原有能力，而且沒有紀錄說明何時、為何失去。

RSI_SUNYATA 在模型外圍設置五項確定性控制：

- **獨立重算驗證（Independent Recomputation）。** 對支援的題型，依輸入資料重新計算應有數值。另有第二種計算交叉核對驗證器，兩者不一致就中止。
- **零答案洩漏盲修正（Blind Revision）。** 初稿被退回後可修正一次。模型只會得知哪些條件未通過，不會得知正確數值。
- **未過即扣留（Fail-Closed Output: `held`）。** 修正後仍違反條件，就不交出答案。
- **封閉詞彙經驗庫與單類撤回（Closed-Vocabulary Learning, `experience.py`）。** 經驗只能存成代碼：固定的檢查名稱，或由 11 種題型、7 種動作和 14 種對象組成的組合。題目、答案和自由文字都無法寫入設定。新增的經驗可以按題型逐類撤回。
- **成對評測與人工升版／回退閘門（Gated Promotion & Rollback, `guard.py`）。** 候選設定須通過三輪成對評測且零流失，保住既有能力，再經人工核准。上一份設定會保留，供回退使用。

### 以自身閘門檢驗自身（Dogfooding the Gate）

> 隨附的 `candidate.json` 尚未通過自身的升版審查。依 `guard.py` 執行的規則，任一輪未通過、流失既有能力或資料不完整的候選，都無法被核准。因此它以未升版的實驗設定隨附，預設不啟用，只有明確加上 `--profile` 才會套用。本專案用提供給使用者的同一道閘門，檢驗自己的候選設定。

## 系統架構

![RSI_SUNYATA 系統架構](assets/architecture.zh-TW.png)

~~~text
User Query
    |
    v
External LLM  <--- active profile (closed-vocabulary codes)
    |
    v
Independent Check ---- pass ----------------------> [checked]
    |
    | violation
    v
Blind Revision (1 retry, failed fields only)
    |
    v
Independent Check ---- pass ----------------------> [checked]
    |
    | violation
    v
[held]  answer withheld

Open question, no verifier applies ---------------> [unchecked]
No valid model response --------------------------> [failed]

Offline improvement loop
Missed checks -> Closed-Vocabulary Lesson (experience.py)
              -> Paired Eval + Human Gate (guard.py)
              -> active profile, or rollback
~~~

## 實例對照

某物資發放計畫共 40 戶，11 戶已送達，8 戶在等候名單，3 戶同時計入兩邊，等候中有 2 戶已確認失敗，每戶 6 份。求已送達份數、狀況不明戶數、可再送份數。

| 階段 | 答案 | 獨立核對 | 狀態 |
|---|---|---|---|
| 初稿 | `66,6,138` | 欄位 2 和 3 與重算結果不符，重疊的 3 戶被重複計算。 | 退回 |
| 盲修正 | `66,3,156` | 三個欄位全部相符。 | `checked` |

修正提示只指出未通過的欄位，絕不包含正確數值。

本範例使用腳本化回覆，供離線重現。它展示的是驗證機制，不是模型準確率評測。

<details>
<summary>離線重現（不呼叫模型）</summary>

~~~python
import json, constraints

q = ("第一行三個整數，以半形逗號分隔，第二行起寫說明。\n"
     "資料列 " + json.dumps({"op": "ledger", "data": [40, 11, 8, 3, 2, 6]}))
replies = iter(["66,6,138\n初稿", "66,3,156\n修正"])
r = constraints.execute(lambda prompt: {"answer": next(replies)}, q)

print(r["trace"][0]["issues"])   # 指出欄位 2 和 3
print(r["status"], r["answer"].splitlines()[0])   # checked 66,3,156
~~~

</details>

## 快速開始

**1. 執行離線單元測試。** 需要 Python 3.11 以上，不會呼叫模型。

~~~sh
python -B -m unittest
~~~

**2. 準備即時查詢。** 安裝 Codex CLI 並登入，版本須支援 `live.py` 使用的參數。每次即時查詢都會消耗模型額度。可用 `METANOIA_MODEL` 指定模型，未設定時使用 CLI 預設值。

**3. 以基準模式查詢，不套用任何已存方法。**

~~~sh
python metanoia.py ask "規劃一個社區讀書會，請列出分工。"
~~~

**4. 以實驗設定執行同一查詢。**

~~~sh
python metanoia.py ask "規劃一個社區讀書會，請列出分工。" --profile candidate.json
~~~

**5. 執行驗證器可重算的結構化查詢。** 以 `資料列` 開頭的那一行帶入輸入資料。以下語法適用於 POSIX shell。

~~~sh
python metanoia.py ask '某物資發放計畫共 40 戶，11 戶已送達，8 戶在等候名單，3 戶同時計入兩邊，等候中有 2 戶已確認失敗，每戶 6 份。重疊算已送達。
第一行三個整數，以半形逗號分隔，依序為已送達份數、狀況不明戶數、可再送份數。第二行起寫說明，最多 450 字元。
資料列 {"op":"ledger","data":[40,11,8,3,2,6]}'
~~~

步驟 3 和 4 的開放題會回傳 `unchecked`。結構化查詢會依模型的回答回傳 `checked` 或 `held`。任何查詢若沒有有效的模型回應，一律回傳 `failed`。狀態為 `held` 或 `failed` 時，`ask` 的結束碼為 2。

## 輸出契約與儲存庫結構

| 狀態 | 條件 | 是否交出答案 |
|---|---|---|
| `checked` | 支援的欄位全部通過。欄位以外的文字未經驗證。 | 是 |
| `unchecked` | 開放題，沒有適用的驗證器，須由人審閱。 | 是 |
| `held` | 修正一次後仍違反條件。 | 否 |
| `failed` | 沒有有效的模型回應，不以任何內容代替。 | 否 |

| 路徑 | 職責 |
|---|---|
| `metanoia.py` | 命令列入口：`ask`、`check`、`tune`、`learn` |
| `live.py` | 每次呼叫使用一個隔離的 Codex 工作階段，並驗證回執 |
| `constraints.py` | 題型辨識、重算、修正與扣留 |
| `selftest.py` | 以第二種計算交叉核對驗證器 |
| `verify_claim.py` | 驗證答案中明列的主張 |
| `experience.py` | 封閉詞彙經驗，以及按題型撤回 |
| `guard.py` | 現行設定的成對試驗、核准、監看與回退 |
| `candidate.json` | 未升版的實驗設定 |
| `specs/` | 完整規格：[English](specs/SPEC.md)、[繁體中文](specs/SPEC.zh-TW.md) |

## 目前範圍與運作邊界

- **現行內建參考驗證器的覆蓋範圍（Reference Verifier Coverage）。** 內建參考驗證器涵蓋一組明確的繁體中文句型和六種結構化資料類型。超出範圍的問題不會被驗證，會以 `unchecked` 回傳；若有適用的格式規則，則只核對格式。
- **有限測試集。** 通過有限的測試集，不能證明其他能力沒有流失。
- **本地回執。** 工作階段回執僅為客戶端證據，無法確認模型供應商的內部狀態。
- **傳送至外部模型的資料。** 問題、修正中的初稿和漏項摘要都會傳送給模型供應商，使用前請先移除敏感資料。

## 授權與法律聲明

Copyright 2026 Second Species Authors (第二物種)。本專案採用 [Apache License, Version 2.0](./LICENSE) 授權。一切以授權條款原文為準，以下僅為摘要。

1. **署名。** 依第 4(d) 條，再散佈與衍生作品須保留隨附 [`NOTICE`](./NOTICE) 檔案中的署名聲明，該檔案標明來源為 `Second Species Authors (第二物種)`。
2. **無擔保與責任限制。** 依第 7、8 條，本專案按「現狀（AS IS）」提供，不附帶任何明示或默示擔保，亦不承擔損害賠償責任，但適用法律另有規定者除外。使用者須自行負責外部模型的選用、資料合規與實際部署。

## 聯絡窗口

技術合作、企業導入或機構洽談，請透過 https://x.com/SecondSpecies02 聯絡第二物種。
