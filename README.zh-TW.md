# RSI_SUNYATA · V0.1.0

<!-- DOI_BADGE -->

[English](README.md) | **繁體中文**

大多數「自我改進」的 LLM 代理，只是把靜默錯誤與提示詞漂移包進流暢的文字。`RSI_SUNYATA` 把每一個模型回答，以及自我改進本身，一律視為驗證通過前不可信任的操作。

`僅用 Python 3.11+ 標準函式庫 · 零第三方依賴 · 不含模型權重 · 可一次讀完審計`

核心共七個檔案、1,054 行。基準測試另有 658 行。

## 五條不可違反的系統鐵律

**1. 連驗證器本身都要複驗（Verify the Verifier）**（`constraints.py`、`selftest.py`）<br>
六種結構化資料類型的應有數值，先在模型外部重算，再由第二套實作重算一次。兩者不合，流程在呼叫模型之前就停止，結束碼為 2。其他支援的題型則做結構檢查。

**2. 零答案洩漏盲修正（Zero-Leakage Blind Revision）**（`constraints.py`）<br>
草稿被退回後限修一次。提示詞只帶草稿和未通過的條件，絕不帶正確數值。`test_constraints.py` 的 `test_no_solution_feedback` 對此有斷言。

**3. 未過即扣留的 UNIX 契約（Fail-Closed UNIX Contract）**（`metanoia.py`）<br>
修正後仍違反條件，狀態就是 `held`，輸出沒有 `answer` 欄位，`ask` 以結束碼 2 結束。管線會停下來，不會把錯值交給下游。被退回的草稿保留在 `trace`，供審計使用。

**4. 零自由文本記憶（Zero Free-Text Memory）**（`experience.py`、`metanoia.py`）<br>
設定檔只接受代碼：18 個固定檢核名，或由 11 種題型 × 7 種動作 × 14 種對象組成的經驗。題目、答案和自由文本在載入時就會被拒絕。`experience.retreat` 可撤回單一題型的經驗，其餘不受影響。

**5. 零流失升版閘門與回退（Zero-Loss Promotion Gate & Rollback）**（`guard.py`）<br>
候選設定須通過三輪成對評測且零流失，既有能力沒有退步，再由人工以完整摘要值明確核准，才會成為現行設定。前版設定保留在磁碟上，保留一層。之後若 `watch` 檢查未通過，`guard.py` 會還原前版。

## 10 秒驗證

~~~sh
python -B -m unittest            # Ran 53 tests in 0.53s
python evals/replay_demo.py      # 三個案例，不呼叫模型，零 API 費用
~~~

在 Python 3.14.7、Windows 11 上實測。重播輸出如下：

~~~text
CASE 1  A wrong draft is caught and revised
  draft     66,6,138    REJECTED  failed fields: 2, 3
  revision  66,3,156    PASS      all fields match recomputation
  status  checked  answer 66,3,156
  exit    0

CASE 2  A wrong revision is withheld
  draft     66,6,138    REJECTED  failed fields: 2, 3
  revision  66,6,156    REJECTED  failed fields: 2
  status  held  no answer field
  exit    2

CASE 3  guard.py decides on two candidates (synthetic observations)
  qualified rounds: pass pass pass  ELIGIBLE FOR HUMAN APPROVAL
  flawed    rounds: pass FAIL pass  REJECTED
~~~

重播中的模型回覆與閘門觀測值是腳本化的。驗證器、修正提示、結束碼和閘門判定都來自隨附的程式碼。

### 100 題英文基準

`evals/en_suite_100.py` 以固定種子產生 100 題多步驟題目，四類各 25 題：帳務與重疊計算、資源與容量分配、階梯門檻與上限、多狀態對帳。每個應有數值都由互不相關的兩套程式各算一次。題庫摘要值固定在 `test_evals.py`。

<!-- BENCHMARK:START -->
| Model | Tasks | Draft Pass | Blind-Revision Recovered | Fail-Closed Held (exit 2) | Residual Silent Error Rate: Before -> After |
| --- | --- | --- | --- | --- | --- |
| `<RUN_OUTPUT_REQUIRED>` | 100 | `<RUN_OUTPUT_REQUIRED>` | `<RUN_OUTPUT_REQUIRED>` | `<RUN_OUTPUT_REQUIRED>` | `<RUN_OUTPUT_REQUIRED>` |
<!-- BENCHMARK:END -->

目前尚未公布即時實測結果。以下一行指令會用你自己的額度跑完 100 題，並填入此表：

~~~sh
python evals/run_benchmark.py --model YOUR_MODEL --fill
~~~

*Before* 是初稿有任一欄位錯誤的比例。*After* 是外殼交出錯誤欄位的比例。本題庫的每個欄位都會重算，所以只要驗證器正確，*After* 依設計必為零。描述模型表現的是 Draft Pass、Recovered 和 Held 三欄。

### 實例對照：40 戶

某物資發放計畫共 40 戶，11 戶已送達，8 戶在等候名單，3 戶同時計入兩邊，等候中有 2 戶已確認失敗，每戶 6 份。求已送達份數、狀況不明戶數、可再送份數。

| 階段 | 答案 | 獨立核對 | 狀態 |
|---|---|---|---|
| 初稿 | `66,6,138` | 欄位 2 和 3 與重算結果不符，重疊的 3 戶被重複計算。 | 退回 |
| 盲修正 | `66,3,156` | 三個欄位全部相符。 | `checked` |

修正提示只指出未通過的欄位，絕不包含正確數值。

本範例的回覆是腳本化的，供離線重現。它展示的是驗證機制，不是模型準確率評測。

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

## 為什麼隨附的候選設定預設停用

`candidate.json` 共有 13 個代碼：10 個固定檢核名和 3 條學得的經驗。它尚未通過自身的升版審查。

> 未達三輪閘門、出現退步或資料不全的候選，`guard.py` 一律拒絕升版。本專案不為自己的候選破例。`candidate.json` 以未核准、預設停用的狀態出貨，只有明確傳入 `--profile` 才會執行。用在使用者身上的那把尺，先用在這裡。

## 系統架構

![RSI_SUNYATA 系統架構](assets/architecture.zh-TW.png)

~~~text
User Query
    |
    v
Verifier self-check --- disagreement -------------> stop, no model call, exit 2
    |
    v
External LLM  <--- active profile (closed-vocabulary codes)
    |
    v
Independent Check ---- pass ----------------------> [checked]    exit 0
    |
    | violation
    v
Blind Revision (1 retry, failed conditions only)
    |
    v
Independent Check ---- pass ----------------------> [checked]    exit 0
    |
    | violation
    v
[held]  no answer field, exit 2

Open question, no verifier applies ---------------> [unchecked]  exit 0
No valid model response --------------------------> [failed]     exit 2

Offline improvement loop
Missed checks -> Closed-Vocabulary Lesson (experience.py)
              -> Paired Eval + Human Gate (guard.py)
              -> active profile, or rollback
~~~

## 快速開始

**步驟 1. 執行單元測試。** 離線執行，53 項測試，不呼叫模型。

~~~sh
python -B -m unittest
~~~

**步驟 2. 執行離線重播。** 不需要 Codex CLI。單獨執行案例 2 會以結束碼 2 結束。

~~~sh
python evals/replay_demo.py
python evals/replay_demo.py --case 2; echo "exit code: $?"
~~~

**步驟 3. 執行英文基準測試。** 安裝 Codex CLI 並登入，版本須支援 `live.py` 使用的參數。每次即時呼叫都消耗你自己的模型額度。每題呼叫一次，初稿被退回時呼叫兩次。

~~~sh
python evals/run_benchmark.py --offline                           # 管線測試，合成替身
python evals/run_benchmark.py --model YOUR_MODEL --limit 5        # 冒煙測試
python evals/run_benchmark.py --model YOUR_MODEL --fill           # 全部 100 題
python evals/run_benchmark.py --model SMALL --raw-model LARGE     # 小模型加外殼，對照大模型裸跑
~~~

**步驟 4. 執行一題結構化算題。** 以 `資料列` 開頭的那一行帶入輸入資料。可用 `METANOIA_MODEL` 指定模型，未設定時使用 CLI 預設值。語法適用於 POSIX shell。

~~~sh
python metanoia.py ask '某物資發放計畫共 40 戶，11 戶已送達，8 戶在等候名單，3 戶同時計入兩邊，等候中有 2 戶已確認失敗，每戶 6 份。重疊算已送達。
第一行三個整數，以半形逗號分隔，依序為已送達份數、狀況不明戶數、可再送份數。第二行起寫說明，最多 450 字元。
資料列 {"op":"ledger","data":[40,11,8,3,2,6]}'
echo "exit code: $?"
~~~

結果是 `checked`（結束碼 0）或 `held`（結束碼 2）。沒有有效的模型回應時為 `failed`（結束碼 2）。

**步驟 5. 用開放題對照。** 第一行不套用任何已存方法，第二行套用未核准的候選設定。

~~~sh
python metanoia.py ask "規劃一個社區讀書會，請列出分工。"
python metanoia.py ask "規劃一個社區讀書會，請列出分工。" --profile candidate.json
~~~

兩者都回傳 `unchecked`。沒有驗證器涵蓋這個問題，輸出會如實標明。

## 輸出契約與儲存庫結構

| 狀態 | 條件 | 是否回傳 `answer` | `ask` 結束碼 |
|---|---|---|---|
| `checked` | 支援的欄位全部通過。欄位以外的文字未經驗證。 | 是 | 0 |
| `unchecked` | 開放題，沒有適用的驗證器，須由人審閱。 | 是 | 0 |
| `held` | 修正一次後仍違反條件。 | 否 | 2 |
| `failed` | 沒有有效的模型回應，不以任何內容代替。 | 否 | 2 |

| 路徑 | 職責 |
|---|---|
| `metanoia.py` | 命令列入口：`ask`、`check`、`tune`、`learn` |
| `live.py` | 每次呼叫使用一個隔離的 Codex 工作階段，並驗證回執 |
| `constraints.py` | 題型辨識、重算、修正與扣留 |
| `selftest.py` | 以第二種計算交叉核對驗證器 |
| `verify_claim.py` | 驗證答案中明列的主張 |
| `experience.py` | 封閉詞彙經驗，以及按題型撤回 |
| `guard.py` | 現行設定的成對試驗、核准、監看與回退 |
| `evals/en_suite_100.py` | 100 題英文約束題，每個應有數值都計算兩次 |
| `evals/run_benchmark.py` | 成對基準測試、去識別 JSONL 紀錄、Markdown 報表 |
| `evals/replay_demo.py` | 三個案例的離線重播 |
| `evals/record_demo.sh` | 錄製短片用的終端機腳本 |
| `test_*.py` | 53 項離線單元測試 |
| `candidate.json` | 未核准的實驗設定 |
| `specs/` | 完整規格：[English](specs/SPEC.md)、[繁體中文](specs/SPEC.zh-TW.md) |

## 目前範圍與運作邊界

- **最小可審計參考驗證集（minimal auditable reference verifier suite）。** 內建驗證器涵蓋一組明確的繁體中文句型和六種結構化資料類型。刻意維持精簡，是為了能完整讀完並擴充：新增一種結構化類型，只需在 `fields()`（`constraints.py`）和 `secondary()`（`selftest.py`）各加一個分支。超出範圍的問題以 `unchecked` 回傳；若有適用的格式規則，則只核對格式。
- **英文題庫。** 100 題英文題由 `evals/` 內的程式驗證，`ask` 指令不會辨識這些題型。在題庫之外，英文問題只有帶 `資料列` 時才會被驗證。
- **有限測試集。** 通過有限的測試集，不能證明其他能力沒有流失。
- **本地回執。** 工作階段回執僅為客戶端證據，無法確認模型供應商的內部狀態。
- **傳送至外部模型的資料。** 問題、修正中的初稿和漏項摘要都會傳送給模型供應商，使用前請先移除敏感資料。

## 授權與法律聲明

Copyright 2026 Second Species Authors (第二物種)。本專案採用 [Apache License, Version 2.0](./LICENSE) 授權。一切以授權條款原文為準，以下僅為摘要。

1. **署名。** 依第 4(d) 條，再散佈與衍生作品須保留隨附 [`NOTICE`](./NOTICE) 檔案中的署名聲明，該檔案標明來源為 `Second Species Authors (第二物種)`。
2. **無擔保與責任限制。** 依第 7、8 條，本專案按「現狀（AS IS）」提供，不附帶任何明示或默示擔保，亦不承擔損害賠償責任，但適用法律另有規定者除外。使用者須自行負責外部模型的選用、資料合規與實際部署。

## 聯絡窗口

技術交流、研究合作、機構洽談：https://x.com/SecondSpecies02
