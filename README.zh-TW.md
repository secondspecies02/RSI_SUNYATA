# RSI_SUNYATA · V0.1.0

[English](README.md) | **繁體中文**

> **狀態：實驗候選。** 這個版本未通過自身的升級審核。隨附的 `candidate.json` 只供實驗，不是已核准的設定。

RSI_SUNYATA 是包在外部語言模型外面的一層推理與驗證程式。它向模型提問，把答案中可以核對的部分重算一次，允許修訂一次；若仍違反條件，就不交出答案。過去的失誤只會存成封閉詞彙裡的代碼，新的一組代碼要先通過同題配對比較，再經人核准，才會取代現行設定。

本套件沒有模型權重，也不會修改模型權重。

![RSI_SUNYATA 系統架構](assets/architecture.zh-TW.png)

## 前後對比：一個被核對的答案

題目：共 40 戶，11 戶已送達，8 戶在等候名單，3 戶同時在兩邊，等候中 2 戶已確認失敗，每戶 6 份。求已送達份數、狀況不明戶數、可再送份數。

| | 答案第一行 | 結果 |
|---|---|---|
| 初稿 | `66,6,138` | 退回。欄位 2 和 3 與輸入重算不符，漏算了重疊的 3 戶。 |
| 修訂 | `66,3,156` | `checked` |

修訂提示只指出哪些欄位不符，不會附上正確數值。

這個例子用預先寫好的回覆，任何人都能離線重現。它說明驗證器做什麼，不是模型正確率的量測。

<details>
<summary>自己跑一次（不呼叫模型）</summary>

~~~python
import json, constraints

q = ("第一行三個整數，以半形逗號分隔，第二行起寫說明。\n"
     "資料列 " + json.dumps({"op": "ledger", "data": [40, 11, 8, 3, 2, 6]}))
replies = iter(["66,6,138\n初稿", "66,3,156\n修訂"])
r = constraints.execute(lambda prompt: {"answer": next(replies)}, q)

print(r["trace"][0]["issues"])   # 指出欄位 2 和 3
print(r["status"], r["answer"].splitlines()[0])   # checked 66,3,156
~~~

</details>

## 快速開始

Python 3.11 以上，僅需標準函式庫。要取得真實作答，需另安裝 Codex CLI 並登入，版本須支援 `live.py` 使用的參數。每次作答會使用你的模型額度。

~~~sh
python -B -m unittest
python metanoia.py ask "規劃一個社區讀書會，請列出分工。"
python metanoia.py ask "規劃一個社區讀書會，請列出分工。" --profile candidate.json
~~~

單元測試離線執行，不會呼叫模型。可用 `METANOIA_MODEL` 指定模型。省略 `--profile` 表示不套用任何方法。

## 怎麼讀結果

| 狀態 | 意思 |
|---|---|
| `checked` | 支援的欄位已通過檢查，其餘文字沒有驗證。 |
| `unchecked` | 一般開放題，請自行審閱。 |
| `held` | 修訂一次後仍違反條件，不提供答案。 |
| `failed` | 模型沒有有效回應，不會補上任何內容。 |

## 檔案說明

| 檔案 | 用途 |
|---|---|
| `metanoia.py` | 主指令：`ask`、`check`、`tune`、`learn` |
| `live.py` | 每次呼叫開一個全新的 Codex 工作階段，並檢查收據 |
| `constraints.py`、`selftest.py`、`verify_claim.py` | 作答條件、第二種獨立計算、明列主張的核對 |
| `experience.py` | 把漏項轉成封閉詞彙的方法，並可按類別撤回 |
| `guard.py` | 現行設定的試用、核准、監看與回退 |
| `candidate.json` | 實驗用設定 |
| `specs/` | 完整規格：[English](specs/SPEC.md)、[繁體中文](specs/SPEC.zh-TW.md) |

## 限制

- 自動核對只涵蓋有限的繁體中文句型和六種資料列，其餘一律標為 `unchecked`。
- 通過有限的測試題，不能證明其他能力沒有流失。
- 工作階段收據是本機證據，無法確認模型供應商內部的狀態。
- 問題、修訂中的初稿和漏項摘要都會送給模型，請先移除敏感資料。

## 授權

[Apache License 2.0](LICENSE)。Copyright 2026 Second Species Authors (第二物種)。再散布時請保留 [NOTICE](NOTICE)。

## 聯絡

研究合作、企業洽詢或機構討論，請聯絡 https://x.com/SecondSpecies02 。
