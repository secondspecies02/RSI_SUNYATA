# RSI_SUNYATA · V0.1.0

<!-- DOI_BADGE -->

[English](README.md) | **繁體中文**

## 這就是RSI

模型輸出與自我改進，在通過驗證前一律不信，因為自我改進的過程也能自我改進，驗證也會自我改進。

你試試就知道了。

當然！

你得裝在大模型裡，只是特定的大模型會騙你，你自己斟酌。

以下為 AI 自行撰寫的測試，實際測試你直接裝到你想測的地方會更實際。

## 在這個版本裡，什麼會跟著經驗改變？

要看遞迴自我改進（Recursive Self-Improvement，RSI）在這個版本裡怎麼運作，可以從同一個錯誤追兩件事。這次答錯，系統怎麼發現？下次遇到新題，系統會改用什麼方法？

以重複計算戶數為例。`constraints.py` 會退回這次答錯的欄位。要讓下一題也受益，可以把獨立評分的漏項統計交給 `learn`。在儲存庫根目錄執行這段 Python，就能看到提示內容怎麼變。

~~~python
import metanoia as m

for misses in (1, 3):
    profile = m.learn({"ledger": [misses, 10]})
    print(misses, profile, m.routed(m.render(profile), "ledger"))
~~~

這裡的兩組次數是示例。十次漏一次，設定是 `[]`。漏三次，系統選出 `ledger`，在提示裡加入去重、差額與總量檢查。也可以用 `experience.py` 讓模型從漏項中組合新的檢核步驟。要知道這樣改有沒有用，還得拿新題比較。操作方式見[從錯誤學習](specs/SPEC.zh-TW.md#從錯誤學習)與[能力保留與回退](specs/SPEC.zh-TW.md#能力保留與回退)。

V0.1.0 透過 `live.py` 呼叫外部模型。可更新的是交給模型的檢核方法。模型權重、挑選方法的演算法和負責重算的 Python 程式碼保持不變。下面的離線測試可以驗證這些步驟如何運作，無法判定模型在你的任務上進步了多少。

核心共七個檔案、1,054 行。重播和基準測試另放在 [evals/](evals/)。

## 規則鐵律
1. **多重重算**（`constraints.py`、`selftest.py`）對六種結構化資料各算兩次。結果不一致時，在呼叫模型前以結束碼 2 停止。
2. **盲修正**（`constraints.py`）只重試一次。模型會收到原題、草稿和未通過的條件。驗證器不另外提供重算出的標準答案。
3. **扣留**（`metanoia.py`）在修正仍違規時回傳 `held`，沒有頂層 `answer`，結束碼為 2。草稿留在 `trace`。
4. **封閉記憶**（`experience.py`、`metanoia.py`）只接受 18 個固定檢核名或由 11 種題型、7 種動作與 14 種對象組成的代碼。設定檔拒收自由文字。`experience.retreat` 可撤回單一題型新增的經驗。
5. **升版閘門**（`guard.py`）要求三輪評測每輪六組都進步，既有檢核和保留題都沒有流失。通過後，操作人員以候選設定的完整摘要核准。手動執行 `watch` 時若能力檢查失敗，就還原保留的前一版。

## 驗證

~~~sh
python -B -m unittest            # 離線單元測試
python evals/replay_demo.py      # 三個案例，不呼叫模型，零 API 費用
~~~

在 Python 3.14.7、Windows 11 上執行的重播節錄如下。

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

`evals/en_suite_100.py` 用固定種子產生帳務重疊、容量分配、階梯上限、狀態對帳四類題目，各 25 題。每個應有數值都由兩套實作核對。`test_evals.py` 會檢查題庫摘要。

<!-- BENCHMARK:START -->
目前沒有公布真實模型的 100 題成績。`--offline` 使用合成回覆測試流程。
<!-- BENCHMARK:END -->

將 `YOUR_MODEL` 換成模型名稱。下列指令會使用你的額度，100 題都完成且無呼叫失敗時，才會把結果寫入本機的中英文 README。

~~~sh
python evals/run_benchmark.py --model YOUR_MODEL --fill
~~~

先看初稿通過幾題（Draft Pass）、修正後救回幾題（Recovered）、最後扣留幾題（Held）。評分只看第一行的數字與格式。末欄兩個百分比都以有初稿的題數為分母，分別計算初稿被標錯、以及交出的答案仍被同一個驗證器標錯的比例。系統會扣留被標錯的答案，所以後者即使是零，也看不出驗證器漏掉了多少錯誤。

### 實例對照：40 戶

某物資發放計畫共 40 戶，11 戶已送達，8 戶在等候名單，3 戶同時計入兩邊，等候中有 2 戶已確認失敗，每戶 6 份。重疊的戶數算已送達，確認失敗的可以重送。求已送達份數、狀況不明戶數、可再送份數。

| 階段 | 答案 | 獨立核對 | 狀態 |
|---|---|---|---|
| 初稿 | `66,6,138` | 欄位 2 和 3 與重算結果不符，重疊的 3 戶被重複計算。 | 退回 |
| 盲修正 | `66,3,156` | 三個欄位全部相符。 | `checked` |

已送達 `11 × 6 = 66` 份。等候名單中還有 `8 − 3 − 2 = 3` 戶狀況不明。剩下可送 `(40 − 11 − 3) × 6 = 156` 份。

初稿的 `66` 已經正確，修正提示會保留它。驗證器指出第 2、3 欄有錯，沒有把 `156` 補給模型。可在重播的 `feedback` 段落查看原文。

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

## 怎麼試用隨附的設定

`candidate.json` 有 10 個固定檢核名和 3 條經驗。直接用 `metanoia.py ask` 預設不載入設定，加上 `--profile candidate.json` 就能試用。這份檔案只有代碼，沒有評測或核准紀錄。重播案例 3 用的是另外兩組合成觀測值。

`guard.py init --profile` 可以直接指定起始設定。初始化後，`guard.py trial` 會比較現行與候選設定，通過後才能用 `guard.py approve` 升版。`guard.py ask` 會讀取現行設定。單獨執行 `metanoia.py ask --profile` 不會改變它。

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

**步驟 1. 執行單元測試。** 離線執行，不呼叫模型。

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

**步驟 5. 用開放題對照。** 第一行不套用任何已存方法，第二行套用隨附的設定。

~~~sh
python metanoia.py ask "規劃一個社區讀書會，請列出分工。"
python metanoia.py ask "規劃一個社區讀書會，請列出分工。" --profile candidate.json
~~~

兩者都走 `open` 路徑。取得有效回覆且未觸發核驗行錯誤時，狀態是 `unchecked`。

## 輸出契約與儲存庫結構

| 狀態 | 條件 | 是否回傳 `answer` | `ask` 結束碼 |
|---|---|---|---|
| `checked` | 支援的欄位全部通過。欄位以外的文字未經驗證。 | 是 | 0 |
| `unchecked` | 開放題，沒有適用的驗證器，須由人審閱。 | 是 | 0 |
| `held` | 修正一次後仍違反條件。 | 否 | 2 |
| `failed` | 沒有有效的模型回應，不以任何內容代替。 | 否 | 2 |

結束碼 0 也包含 `unchecked`。需要驗證數值時，請同時看 `status` 和 `route`。`format3`、`format8` 只檢查格式。已辨識的資料列在預檢失敗或兩套重算不一致時，`ask` 會在呼叫模型前以結束碼 2 停止，回傳 `error`，沒有 `status`。

用 Windows PowerShell 把中文程式碼透過管線傳給 Python 時，請先設定 `$OutputEncoding = [System.Text.UTF8Encoding]::new($false)`。如果 `資料列` 變成 `???`，程式可能改走開放題路徑，仍會呼叫模型。查詢上一個程式的結束碼請用 `$LASTEXITCODE`。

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
| `test_*.py` | 離線單元測試 |
| `candidate.json` | 供明確指定載入的設定範例 |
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
