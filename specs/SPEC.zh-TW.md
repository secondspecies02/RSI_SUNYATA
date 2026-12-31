# RSI_SUNYATA · V0.1.0 規格

[English](SPEC.md) | **繁體中文**

離線檢查需要 Python 3.11 以上，僅用標準函式庫。實際呼叫模型時，需另安裝支援 `live.py` 所用參數的 Codex CLI 並登入。作答會使用模型額度。可用 `METANOIA_MODEL` 指定模型。

~~~sh
python -B -m unittest
python metanoia.py ask "規劃一個社區讀書會，請列出分工。"
python metanoia.py ask "規劃一個社區讀書會，請列出分工。" --profile candidate.json
~~~

省略 `--profile` 時，`metanoia.py ask` 不加入設定檔的提示，仍會使用 `live.py` 的通用指令。`candidate.json` 裡有通用檢查和按題型套用的檢查。指名試用這份設定不會改動 `guard.py` 的現行設定。請勿將包含題目與輸出的私人紀錄納入 Git。

## 提煉經驗與局部撤回

本套件是推理與驗證程式，使用外部模型，沒有模型權重。預設指令不讀舊工作階段。執行前先移除敏感資料，問題、修訂時的初稿、提煉時提供的漏項摘要都會送給 AI。測試與私人實驗紀錄應分開保存。

建立 missed.json，內容是經過核對的漏項短句 JSON 陣列，每條 1 至 239 字元，只放檢核需求。請在外部先去除題號、原題、答案、識別資訊及重複項目。程式只檢查輸入型別和長度。base.json 是欲延續的代碼陣列，空白起點可用 []。

~~~sh
python experience.py missed.json base.json proposal.json
python metanoia.py ask "新的測試問題" --profile proposal.json
~~~

有漏項時呼叫一次 AI，在 `experience.py` 所列的題型、動作及對象中組合方法。空陣列不呼叫 AI。輸出只保留通過語法與詞彙檢查的代碼，不覆寫已有檔案。產生候選不會改變現行設定。上面第二行指令可以直接試用候選，不經升版評測。

對每類新經驗，以 experience.retreat(base, candidate, route, observations) 建立隔離設定。observations 是非空列表，每筆含舊方法與候選的同題逐項整數 0/1 陣列及資料完整布林值。請把每個對照組和三輪所有同類配對都傳入，缺件時標記 False。只要有失分或缺件，移除該類新增經驗，保留其餘代碼。此函式不寫入狀態。局部調整後必須另換新題驗證。全域升級由 guard.py 另外管理。

## 作答契約

每次執行 `ask` 最多使用兩個模型工作階段。`trace` 保留提示、回覆與違規項。修正提示包含原題、適用的格式指令、草稿與未通過的條件。題目或草稿裡已有的正確數字會保留，驗證器不另外提供標準答案。呼叫失敗即停止。讀取頂層 `answer` 之前請檢查 `status`。`guard.py` 的作答包在 `result` 內。

- checked 表示已通過支援的欄位檢查，沒有涵蓋所有文字含義。
- unchecked 表示一般開放題。仍需另行審閱。claim_check 只核對額外的核驗行。
- held 表示修正後仍違規。failed 表示無有效傳輸。兩者不提供頂層答案，ask 退出碼為 2。
- 支援有限的繁體中文句型。可解析的兩人連續排程最多八件，檢查人員、請假、相依、工期及最短性。另支援正常取物禁重複、特定互指計數與定長藏頭句型。題意特殊時請直接核對程式辨識的 route 和實際題意。format3 和 format8 只驗證格式。未解析到的語意不可當成已驗證。

## 以公開資料檢核

selftest.py 在支援的六種資料列上以第二種計算核對結果。取物賽局另外核對題面數量與上一手狀態。排程、互指與定長句子有部分結構檢查。判讀不一致時中止，不將驗證器算到的答案交給模型。文字與資料列是否表達相同條件仍需自行確認。

問題中單獨一行寫「資料列 」加 JSON 物件，鍵為 op 和 data。題目還須交代順序、條件及欄位，要求第一行三個整數以半形逗號分隔，正文最多 450 字元。data 依序如下。全為非負整數，不傳標準答案。

| op | data | 核對值 |
|---|---|---|
| pipeline | [期初前後存量陣列,到達陣列,出口陣列,後站容量,移交上限] | 先收再出舊件再移交，前後末值及前站期末峰值 |
| portfolio | [成本效益人力三欄表,人力上限,互斥對,依賴對,預算] | 至多十五案，編號自 1 起。最大效益、成本、人力。同分先省錢再省人 |
| ledger | [總戶,成功,等候,重疊,等候中確認失敗,每戶份數] | 重疊算成功，核對成功份數、未知戶數、可送份數 |
| scope | [總數,甲,乙,兼有,兼有暫停乙,只甲暫增乙] | 只甲、只乙、雙區 |
| shift | [開始結束收益三欄表,整備時間] | 單人最大收益、實作分鐘、場數。同分先短再少 |
| release | [每批數,延遲百分比上限,延遲陣列,重複陣列,錯配陣列] | 每批延遲上限、去重延遲總數、末端連續合格批數。錯配須為零 |

## 能力保留與回退

guard.py 是單機、單一寫入者的設定管理器。state.json 只存 active、previous、pending 與 status。所有設定都是封閉的檢查代碼。請把狀態檔放在可信的私人目錄，所有命令使用同一工作目錄，或明確指定 --state 路徑。勿同時啟動兩個寫入流程。直接執行 metanoia.py ask --profile 可以試用指定候選，會繞過狀態管理。受保護的作答請用 guard.py ask。

~~~sh
python guard.py init
python guard.py ask "請替小型展場安排兩個入口的分流方式。"
python guard.py trial suite.json --profile candidate.json
~~~

init 預設為空白檢查，也可用 --profile 載入你已核准的設定。不會覆蓋既有狀態。trial 在隔離狀態檢查新候選，原 active 持續提供服務。若發生流失、資料不齊、呼叫失敗或中斷，狀態留在 rollback，未採用的候選無法被批准。若完整通過，只進入 review。核閱後才以 guard.py approve 加上本次輸出的 candidate 完整摘要啟用，並保存上一份設定。

suite.json 包含 rounds 和 anchors。rounds 是三批全新題的陣列，每批恰六題，六個不同 group，三輪的 group 集合相同。anchors 是非空的舊能力檢核題陣列。每一題使用後文的四字串格式，題號及問題全域唯一。只適合答案可逐字核對的題目。每題對現行與候選各呼叫一次，各組若違規可各再修訂一次。三輪都要六類進步、至少增加一個百分點、單尾 p ≤ 0.025 且零流失，舊能力亦不得流失。基準滿分時無法證明優越。若要外接多指標評分，使用 guard.decide 及 guard.transaction，傳入同題逐項通過的 0/1 陣列，資料來源及題目對應須由呼叫端驗證。本次研究使用此外接介面，題目和答案沒有放入本目錄。

~~~sh
python guard.py watch anchors.json
~~~

watch 在啟用新設定後按需執行。anchors.json 是上一份設定已全對的非空題目陣列。任一答錯、缺答或檢查函式拋錯，會自動切回上一份設定；只保留一層。請用獨立複核過的題庫，若輸入格式本身錯誤，會在執行檢查前停止。它不會在背景常駐，不會撤銷已送出的回答或外部行動。結束碼 0 表示命令完成，1 表示回退或檢查未過，2 表示錯誤。狀態檔以同目錄暫存後取代。

## 學習保留項

在既有檢查上，protect 可加入十一種保留要求。losses.json 為失分類型對非負整數次數的映射，可用 flow（同尺度逐期核對）、once（補償防重）、scope（生效邊界）、status（公告與執行狀態）、game（賽局狀態與對手回應）、recount（互指一致性）、replay（狀態重算）、timing（排程先後）、queue（串接容量）、select（方案選擇）、audit（執行查核）。至少失分一次才加入，既有代碼不會被擠掉。檔案可只含部分種類。

~~~sh
python guard.py protect losses.json --profile current.json --save proposed.json
~~~

current.json 是現行設定的代碼陣列。省略 --profile 可從空白產生。分開保留原始評分記錄，先確定失分屬性，再製作統計。提供的 candidate.json 只供實驗，不能當成已通過升級的設定。

## 從錯誤學習

把獨立開發集的檢核統計存成 feedback.json。每一項是 [失敗數, 有效檢核數]。用相同的評分尺度比較各類，建議先保留逐筆判斷供本機稽核。不要交出題面或答案。

~~~json
{"authority":[4,10],"capacity":[1,12],"ledger":[5,18],"recovery":[0,9]}
~~~

~~~sh
python metanoia.py learn feedback.json --save trial.json
python metanoia.py ask "一份新的工作要求" --profile trial.json
~~~

learn 只在本機選擇方法，不作答。每次使用完整的當期統計重算，舊檔不會被覆蓋。至少錯兩次且失敗比例滿八分之一的類別，以 (失敗數+1)/(檢核數+2) 排序，平手按代碼，最多選四種基本檢查，再依字母順序存檔。若無符合項目則輸出空陣列。規則由人編寫，資料決定啟用哪些規則，沒有修改底層模型權重。

|代碼|檢查面向|
|---|---|
|authority|權限、前提與核准|
|capacity|瓶頸、排程與資源|
|ledger|去重、流量與對帳|
|recovery|回退、補償與再開條件|
|notice|傳達、影響範圍與入口|
|lifecycle|加入、維護、退出和爭議|
|delivery|格式、完整性與受眾|

CLI 經驗檔只接受按字母排序、不重複的代碼陣列，拒絕自由文字和未知欄位。送給模型的是程式內固定的通用檢查，沒有附訓練統計或舊答案。資料來源與題目本身仍須可信。直接改程式或自行呼叫低階 Live.ask 不受 CLI 的輸入限制。

## 自備測試及兩輪複驗

check cases.json 使用下列 UTF-8 陣列，逐字比對整個答案。每列四欄，字串不得空白或有頭尾空格。

~~~json
[{"id":"a1","group":"capacity","question":"在這裡填入一個有唯一答案的新問題","expected":"在這裡填入唯一答案"}]
~~~

tune suite.json 讀取包含 dev、test 和 confirm 三個陣列的物件。每題 group 為能力類別，dev 要用上表代碼。每批至少要有六個能改善的類別。請用真正獨立的題組，確保沒有同源改寫；程式會檢查題號與正規化後的題面重複。開放題請另設逐項評審。舊的自由文字 --method 參數已停用。tune 重新選出基本檢查，並不繼承保留代碼。要在既有能力上補強，請使用 protect 與 trial。

~~~sh
python metanoia.py check cases.json
python metanoia.py tune suite.json
python -B -m unittest -v
~~~

tune 只依 dev 的答錯次數與類別產生候選，test 和 confirm 分開比較。可用 --profile 選擇基線。若改善空間不足或出現流失就停止。每批須有至少六類改善、正確率增加至少一個百分點、單尾配對符號檢定 p ≤ 0.025 且無原正確題失分，才可進入 review。通過也不會寫回或自動啟用。一般題目無法靠有限樣本證明全域零流失。

## 如何核對 AI 呼叫

每次呼叫都在空白暫存目錄內的 codex exec，採用 --ephemeral、--ignore-user-config、--no-read-memories、--no-subagents、--web-search disabled、--sandbox read-only。檢查工作階段、完成事件、隨機識別碼及有效用量，拒收工具事件和重複工作階段。呼叫超時或無效即記錄失敗，不回填離線答案。attempts 是嘗試次數，verified_ai_turns 是有效呼叫，correct 是答對數。CLI 收據屬本機證據，無法確認供應商內部狀態。報告可能含作答或開發資料，請留在私人工作區。單元測試只測程式，沒有呼叫 AI。
