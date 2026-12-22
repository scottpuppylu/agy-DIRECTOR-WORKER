# 07 品質閘門

## 規則

### 1. 工程狀態和成品狀態分開回報

- 工程：編譯、測試、雜湊、效能數字。成品：使用者實際看到、聽到、用到的東西。
- **數字不能代替看成品。** 單元測試、量測 JSON、build 成功、工具跑完，都不是成品通過。
- 下載、上傳、匯出也一樣：看到檔案、大小合理才算完成；按了按鈕不算（6.0.0，KI-378）。離開頁面之前就看。
- 寫了程式、worker 說完成、commit 成功、單一測試通過、文件更新，都不等於完成。必要驗收全部達成且有證據才是 PASS，沒驗證的寫 UNVERIFIED。
- 開發中就要看真實輸出：每個重要修改之後就看，不是只在最後看。
- 和真實影片對照（2.3.0）：AI、動作、物理這類「像不像真的」的成品，事後拿真實影片（例如真實比賽錄影）比對，涵蓋**每一種情境類型**，不是挑一兩段；在成品裡（遊戲內）和真實影片**並排**同時看，不是各看各的。
- 呈現方式也比對（2.3.0）：HUD、每個階段選哪個鏡頭、切鏡時機、重播，和真實轉播畫面並排，每一種情境類型都要。設計保持原創：只學版面和節奏，不複製任何轉播單位或其他產品的素材、標誌。
- 完成度（2.3.0）：被問「做到幾成」時用 `tools/completion.py`：每項只給 0/25/50/75/100，100 要附實際行為的證據路徑，沒附算 75；玩家看得到（visibility 高）的項目要延後，要有紀錄的決定。
- **讀回實際值（4.0.0）。** 驗收條件是「改某個設定、樣式或參數」時，驗證方法要讀回執行時真正生效的值（例如計算後的樣式、程式讀到的設定、服務實際監聽的連接埠），和想要的值並排比對；不是看原始碼或設定檔改了哪一行。被別的設定蓋掉的改動，等於沒改。
- **已知陷阱（4.0.0，選用）。** 踩過的坑寫進專案的 `KNOWN_TRAPS.md`（`templates/KNOWN_TRAPS.md`：症狀、為什麼、檢查指令、讀回實際值、出現時怎麼做），每條附一個能跑的檢查（`pygrep:` 正規表示式或 `run:` 指令），guard_check 每次跑。只有文字禁令、沒有檢查指令的陷阱，算還沒登記完（`TRAP_NO_CHECK`）。`tools/trap_export.py` 把 pygrep 那幾條匯出成 pre-commit 的設定片段（專案已經在用 pre-commit 才接；DW 不安裝），沒有 pre-commit 時用 `--scan` 直接查。

### 2. 三層盲審包

正式候選的成品審查，由 worker 準備三層，放在同一個審查包資料夾：

| 層 | 內容 | 不能有 |
|---|---|---|
| `BLIND/` | 成品本身（圖、錄影抽格、輸出樣本），固定檔名，附一份只描述「要審什麼」的問題 | 分數、PASS 字樣、作者結論、修了什麼、預期答案 |
| `TECHNICAL/` | 量測、log、測試結果、修改清單 | — |
| `ANSWER_KEY/` | 作者認為的已知缺陷、修正對照、預期結果 | — |

- 審查順序：盲審 reviewer 只看 `BLIND/` → 總監自己看關鍵成品 → 看 `TECHNICAL/` → 最後開 `ANSWER_KEY/` 對照。
- 盲審 reviewer 是總監開的 subagent，工具只給 Read / Glob / Grep，只指向 `BLIND/`。
- 每個審查包附 manifest（檔名、大小、SHA-256、來源 commit、分類）；單檔大小設上限（原專案 50 MB）。
- 不准為了好看而準備審查包：不挑隱藏缺陷的視角、不修圖、不在盲審層放任何暗示。
- **盲審稽核**：審完後檢查 subagent 的對話紀錄，每一個工具呼叫都必須是 Read / Glob / Grep，且路徑都在 `BLIND/` 內；不合格的審查作廢（`REVIEW_INVALID`）。審查因額度或錯誤中斷，也寫 `REVIEW_INVALID`，不寫通過。隔離要能驗證：MCP、外掛、hook、網搜「關掉了」只寫設定不算，要有這份稽核或 `doctor.py` 的 ENFORCED 證明（各平台的檢查程式放在 adapter）。
- 盲審一次只跑一個；只用在正式候選，中間迭代由總監看關鍵總覽。
- 總監自己的審查標 `DIRECTOR_REVIEW`，不是第三方獨立審查。
- 送審前跑 `tools/pack_check.py check <審查包>`（2.3.0）：抽格會不會漏掉短的動作階段或剛好和週期同步（aliasing）、主體每個機位每格都在畫面內、近景真的拍到那個部位、檔名沒有洩漏版本或結論（`_v3`、`_fix`、`_after`）、渲染設定不會自己做出假缺陷（動態模糊、景深、非 100% 解析度、有損格式、和參考不同的設定）。審查包的 README 用 `pack_check.py readme` 從包裡實際的檔案產生，不手寫。

### 3. 成品常識閘門（先於任何細部審查）

有成品的工單，常識閘門寫成 `REVIEW` 類型的驗收條件，開工前就寫明誰看、從哪個角度看、看多大範圍（`docs/02`）。看的角度不由實作者挑。

先用白話描述成品，當自己是第一次接觸這個產品的使用者：誰（或什麼）在做什麼、往哪裡、結果是什麼。然後逐題答 `OK / WRONG / 看不到`。「看不到」不算通過，要補證據。

| # | 問題 |
|---|---|
| 1 | 方向與目的：每個元素都朝向它該朝的目標、做它該做的事嗎？ |
| 2 | 因果：動作和結果銜接嗎？有沒有東西憑空出現、跳動、沒有原因就改變？ |
| 3 | 每個元素：不只主角，背景和次要元素都合理嗎？有沒有僵住、重複、消失的？ |
| 4 | 形狀與比例：整體輪廓和比例像真的嗎？ |
| 5 | 對稱：一側有問題，另一側一定要看；成對的東西兩邊都要答。 |
| 6 | 破損：破圖、空洞、穿插、閃爍、亂碼、截斷？ |
| 7 | 完整性：該有的元素都在嗎？數量對嗎（逐項點數）？ |
| 8 | 規格：尺寸、距離、單位、規則和真實世界或規格書一致嗎？ |
| 9 | 流程：從啟動到第一個可用畫面或結果，有沒有空白、閃爍、順序錯、跳接？ |
| 10 | 第一印象：不看任何說明，一般使用者 3 秒內會不會覺得哪裡怪？說出第一個覺得怪的地方。 |

- 證據規格不由作者挑：固定的視角或測試情境、全尺寸（全解析度）的局部、關鍵時刻前後的連續樣本、從啟動開始的完整流程抽樣。縮圖或總覽不算通過。
- Worker 交件前先填這張表，附在 TASK REPORT；沒附就退回。有 `REVIEW_PACK:` 的報告，`gate_check.py --report` 查 10 題都答了、`KNOWN_DEFECTS` 在 `RESULT` 前、`PO_FOUND_MISSES` 和 `REVIEW_SYSTEM_FAILURES` 都在；`--verdict` 還要 `PACK_CHECK: PASS`（`pack_check.py`：盲審包不准有分數、PASS、結論字樣，單檔 50 MB 以內）和 `BLIND_AUDIT: PASS`（`transcript_audit.py blind`），缺就是 `REVIEW_INVALID`（5.0.0）。請審訊息可先跑 `dispatch_check.py --review-request`（只提示）。
- **給 PO 之前，總監的責任**：
  1. 大量查看交給短上下文（新的 subagent 或短 session）逐項填表，每格附檔案路徑和位置；總監主 session 只開標 WRONG 或「不確定」的幾個（約 6 個以內），全部沒疑點時至少抽看 1 個。代看的人不是盲審。
  2. 盲審另外跑一次，和總監的表格對照，兩邊都沒有 WRONG 才給 PO。
  3. 有已知缺點仍要給，第一行就寫出來。
  4. PO 指定的急件也不能跳過第 1 點；第 2 點可以因時間省略，但要寫明沒有盲審。
- **漏檢紀錄**：每次 PO 先發現問題，就加一行（日期、PO 發現什麼、為什麼漏、補了哪條檢查），並把那條檢查加進閘門。

### 4. 修正

- **在隔離的候選版本裡修，不直接改主線**；每次修正先寫根因假設。
- **3 輪為一組**（1 個主修正 + 2 次有根因的定向修正）。同一根因兩輪沒進展就停，比對證據，判斷是不是環境、架構、測試或治理本身的問題。
- 一組沒過，第 4 輪（之後每組結束）必須是**深度根因研究**，寫進 `ROOT_CAUSE_STUDY.md`：問題實際出在哪裡（`WHERE:`）、有沒有更好的解法，例如現成素材、其他方法或改設計（`ALTERNATIVES:`）、決定（`DECISION:`）。研究完才開下一組 3 輪，可以循環。換人不重置次數（L-032）。
- **第 2 組也沒過，找獨立診斷**（2.5.0）：同一個實作者再試一組通常只是重複。研究那一節寫 `DIAGNOSIS_BY:`（不同的審查者或模型，只讀不改）和 `DIAGNOSIS_RESULT:`（它找到問題在哪）；診斷者不實作，實作的人照診斷改。`round_check.py` 沒看到就印 `~ WARN NO_INDEPENDENT_DIAGNOSIS`。根因要由別人審過才算夠深（Google SRE〈Postmortem Culture〉，https://sre.google/sre-book/postmortem-culture/ ，2026-11-16 查）。
- 根因研究的每一節**先放一張「測試條件 vs 參考條件」表**（2.3.0）：`| 項目 | 測試條件 | 參考條件 |`，逐項寫這次測試怎麼跑、被比對的參考（真實影片、基準版本、規格）怎麼跑：輸入、設定、版本、取樣、鏡頭、環境。條件不同就先對齊條件，再談修正；`round_check.py` 找不到這張表印 `~ WARN NO_CONDITIONS_TABLE`。
- 放寬量測標準之前（2.3.0）：先做一次盲測確認新標準不會放過真的缺陷（例如把已知有缺陷和沒缺陷的樣本混在一起，不告訴判讀者哪個是哪個）；確認之前舊標準照用，不先換。
- 宣告「這一組做完」之前（2.3.0）：核對資料夾、程式和提示詞是同一組：輸出資料夾是這組的、產生它的程式版本（commit 或雜湊）是這組的、用的提示詞或設定檔是這組的；三樣有一樣對不上，這組不算做完。
- **一個 run 一個資料夾（5.0.0，KI-130 之一）。** 量測、擷取、批次產出這類可重跑的工作，每跑一次輸出到一個新資料夾，裡面附狀態檔（指令、開始和結束時間、exit、HEAD）；資料夾已存在就報錯，不覆寫。目的：第二次跑不會蓋掉第一次的證據，事後對得出哪份輸出是哪次跑的。不算違規：① 同一個 run 中斷後接續，狀態檔寫著還沒做完，寫回自己的資料夾；② 草稿或暫存區的輸出，不拿來當證據；③ 只讀既有 run 的工具（例如 `metrics_report.py --run`）不建資料夾。合法出口：換一個新資料夾名（例如加上時間）重跑，舊的留著，要清由負責清理的人處理。DW 自己的工具照做：`evidence_record.py run` 每跑一次寫一份新紀錄、從不覆寫，紀錄就是狀態檔（exit、起訖時間、git 狀態、產物雜湊）；`gate_check.py --report-skeleton --out` 遇到已存在的檔就報錯。專案自己哪些輸出算一個 run 由專案判斷，DW 不另外擋。
- 開一組修正或凍結一個 gate 的數字之前，先用 CPU 搜尋有沒有可行解（`gate_check.py --feasibility 紀錄`，2.3.0）：找到 0 個解就不開這組；門檻值寫出來源（影片、動捕、規格）。
- 組別、輪次和研究檔路徑寫進 RESUME_STATE 的 `FIX_ROUNDS:`；`tools/round_check.py` 檢查，沒有研究就開第 4 輪的 FAIL，總監駁回。專案的 guard_check 對每個 worktree 跑它；接續前一張工單的缺陷（`CONTINUES_ROUNDS_OF`）跑 `round_check.py --across 舊 新…`，舊的在前（4.0.0，R-05）。
- 比對腳本要分出 `FIELD_MISSING`、`MISMATCH`、`N/A`：欄位缺失不能當成值不同，也不能靜默通過，報告寫明是工具問題。新增檢查段時，先確認它會輸出哪些欄位（L-022）。
- 每次修正後，用**同樣的情境、同樣的視角**重做一次，保留前後對照和差異（例如像素 diff），證據不刪。
- 不准為了 PASS 跳過 gate、偽造證據、刪測試、降低安全要求。
- **輪數跟著缺陷，不跟工單（4.0.0）。** 換人、換工單（補救單、拆單、重新編號）、換候選方案都不重置次數；換一個候選方案也算一輪（FIX_ROUNDS 行的 `candidates=a,b,c`）。缺陷 ID 照「問題紀錄」的意思：一個根本問題一個 ID，不因症狀換名字。補救單檔頭寫 `CONTINUES_ROUNDS_OF = <缺陷 ID>`（不是補救單寫 `NONE`），FIX_ROUNDS 從原本的輪數接著算。`round_check.py --across <RESUME_STATE 或工作資料夾…>` 把同一個缺陷 ID 在各檔的輪數加總，累計第 4 輪沒有根因研究就 FAIL（exit 1）；後面的檔沒寫接續、同一個缺陷卻又出現，印 `~ WARN ROUNDS_RESET_SUSPECT` 並照樣加總。
- **開始就鎖版本、先量雜訊（4.0.0）。** 第一輪之前寫下工具、資料和設定的版本，整組照用；先把同一版跑幾次量出雜訊（第 7 節 `measure_guard.py`），比雜訊小的「進步」不算進步。
- 說「修好了」要附一個修正前失敗、修正後通過的測試。根因不明時寫 `PRODUCT_CAUSE: unknown` 和 `ROLLBACK_IF:`（出現什麼結果就回退）。根因研究建議交給和實作者不同的模型（模型容易認同自己的輸出）。
- 同一類錯誤連續發生兩次，先停下所有要花錢的步驟，改了流程才繼續（停線）。

### 5. 不破壞已通過的東西

- 修一個地方後，檢查其他已通過的部分和凍結的基準。
- 核心邏輯的結果（例如固定輸入的輸出雜湊）必須維持一致，除非工單明確允許改。
- 新行為一律用新的版本 ID，不改凍結的歷史版本。
- **凍結清單寫正確性（4.0.0）。** 凍結清單（`templates/FROZEN_LIST.md`）每一項寫 `CORRECTNESS`：`VERIFIED`（附第 5a 節的 DOMAIN_REVIEW 或獨立 oracle 的證據路徑）或 `INHERITED_UNVERIFIED`（接手來的、沒驗證過的；意思和特性測試一樣：記下現在的行為，不代表它是對的）。凍結代表「不准無意中改變」，不代表「已驗證正確」。
- INHERITED_UNVERIFIED 的項目，第 5a 節審查確認要修的，可以直接修、不先解凍，但要用新的版本 ID，並記進日誌和決定紀錄；VERIFIED 的照舊先解凍。`tools/frozen_check.py` 查清單格式和證據；`gate_check.py --final` 對沒驗證過的項目印 `~ WARN FROZEN_UNVERIFIED`，沒寫 CORRECTNESS 的舊清單當成 INHERITED_UNVERIFIED。

### 5a. 領域正確性獨立審查（4.0.0）

- 什麼時候做：核心或領域邏輯第一次凍結之前；接手既有 repo 的第一張工單；每次正式發版之前。
- 誰審：不是實作者的人或模型，只讀不改；用固定的資料快照（寫檔名和 sha256）。兩種獨立都要有（借 IEEE 1012）：**技術獨立**，審查者用的模型或資料和作者不同（模型會偏好自己寫的東西，arXiv 2404.13076）；**管理獨立**，審查者不受被審者指揮。總監（協調者）自己的成品也送審，由不受總監指揮的人管審查者。
- 有幾個審查者互審時，隱去作者、打亂順序、放一組已知答案的對照組（照 `docs/02` R-10 互審那條）。
- 先便宜、後昂貴：測試和數字檢查先全過，才請人審；審查紀錄寫上跑過的便宜檢查（`CHEAP_CHECKS`）。
- 交什麼：`DOMAIN_REVIEW.md`（`templates/DOMAIN_REVIEW.md`）。每個發現寫證據和分類「立即修／先建模型／等資料」。證據要來自獨立來源（規格、文獻、真實資料），不是被測程式自己算出來的值。自我審查不算；同一個模型產生結果又自己驗證，也不算。
- `gate_check.py --final`：工單寫 `DW_RULES = 4.0.0` 以後的專案，發版時找不到審查現在這個候選、判 PASS 的 DOMAIN_REVIEW，就 `✗ NO_DOMAIN_REVIEW`（`--warn` 不放寬）；更舊的專案只印 WARN。沒有核心或領域邏輯的專案（純文件、純介面），在 DECISION_REGISTER 記一筆「DOMAIN_REVIEW 不適用」就好。

### 5b. 協調者自己的成品也送審（4.0.0，L-400-04）

- 為什麼：審查要「不歸被審者管」才算獨立（IEEE 1012 的管理獨立）。總監平常替別人審；總監自己動手做的東西，如果還是總監自己簽裁決、或交給聽總監指揮的人審，就等於沒審。
- 怎麼算「總監自己的成品」：交付紀錄（`evidence/DELIVERY.json`）那張工單的 `PRIMARY_WORKER` 是總監，或裁決寫了 `AUTHOR: 總監`。總監的名字有哪些：內建「總監、協調者、director、coordinator」，加上各工單的 `ISSUED_BY`，再加上 `director_work.json` 的 `runtime.roles.director_names`、`director_sessions`。PO 不歸任何人管，永遠算獨立。只認這三個來源（英文名字只比對整個字），總監還有其他名字時，請加進 `runtime.roles.director_names`。
- 誰可以審：PO，或不受總監指揮的審查者。裁決寫 `REVIEWER: <審查者>`（沒寫就看第二行簽名）和 `MANAGED_BY: <審查者聽誰的>`（審查者是 PO 時可省）。DOMAIN_REVIEW 也一樣：`AUTHOR` 是總監時，`REVIEWER`、`MANAGED_BY` 都不能是總監。
- `gate_check.py --final` 查這件事：總監自己簽、沒寫審查者、沒寫 MANAGED_BY、或審查者歸總監管，印 `✗ COORDINATOR_SELF_REVIEW`／`COORDINATOR_REVIEWER_UNKNOWN`／`COORDINATOR_REVIEW_NO_MANAGER`／`COORDINATOR_REVIEW_NOT_INDEPENDENT`（沒有裁決是 `COORDINATOR_NOT_REVIEWED`），後面接「next step」告訴你找誰審、寫哪兩行。工單寫 `DW_RULES = 4.0.0` 以後的專案判 FAIL，更舊的只印 WARN。名字對照表要放別處時，`--final` 可以加 `--config director_work.json`。交付紀錄 `DELIVERY.json` 的 `by` 欄只記錄誰跑了工具，不拿來判斷獨立；審查是否獨立，只看裁決的 `REVIEWER`／`MANAGED_BY`（`templates/GATE_VERDICT.md` 有這兩行）。
- 規格審查（工單本身）不在這項：工單不是成品，總監寫工單、別人照做是正常分工。

### 5c. 已知問題總表（5.0.0，KI-001、KI-006）

- 一個版本所有已知問題記在一份總表（`templates/KNOWN_ISSUES.md`），一列一個問題：負責工單、狀態、證據。總表放私有的總監資料夾，不放公開 repo。
- 每個沒結的問題都要有負責工單（工單編號，不是人名，不是「之後再說」）。沒有工單的問題沒人會修。
- 標「完成」要附找得到的證據：改到相關檔的 commit、回歸測試名或證據檔。沒有證據的完成改回 `reset-to-open`，還是那張工單要做完。修好的問題要綁回歸測試。
- 「不做」「等資料」「延後」都不是結案，要附決定編號（`DD-<數字>`），由總監或 PO 決定。
- CHANGELOG 的「延後」段由總表產生（`known_issues_check.py --changelog-deferred`），有沒結的問題就不能寫「沒有」；`release.py` 發版前比對，不一致就停。
- 發版規則：已知問題不帶過版本。發版時總表每一列都要是「完成且有證據」（open=0、reset=0）；`release.py` 的 ledger 步驟用 `known_issues_check.py --require-clear` 的規則，還有沒結的列（含有決定編號的延後）就停，印出 KI 編號和負責工單。
- 完成要證明「紅轉綠」（KI-158）：證據欄寫 `red:<commit>`（回歸測試在修正前的 commit 上實跑會失敗）和 `green:<commit>`（修正後通過）。只交報告、沒改程式的列，用不上的一邊寫 `N/A（理由）`。發版時（`--require-clear`）缺一邊就停。
- 新檢查不准誤擋（AR-083）：每個會擋的新檢查，至少附 3 個「不該擋」的反例測試（例如沒結的列不查紅綠、附理由的 N/A、小版號不要升級段）。
- 大版號要寫升級段（KI-157）：新版的大版號變大時，CHANGELOG 那一版要有 `### 從 <舊大版號>.x 升級` 段（例如 5.0.0 寫 `### 從 4.x 升級`），寫舊工單、舊設定要改什麼；`release.py` 沒看到就停。
- 檢查：`tools/known_issues_check.py`；`gate_check.py --final` 在總監資料夾有總表時也跑。

### 5d. 計畫對照總表和防重犯索引（5.0.0，KI-002）

- 計畫（`templates/PLAN.md`）每一項是一張工單，問題來源只有已知問題總表；總表每個沒結的問題，都要有一張工單帶它，或在「處置」段寫理由和決定編號。沒寫就是漏掉。
- 每一項對照防重犯索引（`templates/ANTI_REPEAT_INDEX.md`），寫「一致 AR-<n>」或「取代 AR-<n>，因為…」；推翻舊裁定要附新裁定，不能只寫「取代」。
- 計畫要列「研究覆蓋」：讀過哪些研究、讀到哪裡（READ／PARTIAL／MISSING），沒讀完的寫怎麼處理。
- 換計畫時，舊計畫每一項都要在新計畫有對應的工單，或寫搬到哪、或附決定編號。
- 檢查：`tools/plan_check.py`；`gate_check.py --final` 在總監資料夾有 `DIRECTOR/PLAN.md` 時也跑。

### 5e. 回歸測試登記（5.0.0，KI-003、KI-004）

- 修好一個已知問題，就寫一個回歸測試（名稱 `test_ki_<編號>_<短名>`），登記進 `tools/REGRESSIONS.json`，寫清楚預期值從哪裡來。預期值要來自規則、規格或量到的結果，不能是被測的程式自己算的。
- `tools/regress_all.py` 一次跑完所有登記的測試。登記過的測試被刪、改名、不再被跑到或被跳過，都算失敗；跳過不算通過，因為跳過的測試什麼都沒守住。
- 新測試（版本比 `VERSION` 新）在 CI 連跑 3 次（`regress_all.py --new --count 3`），有一次不同就是不穩，照下面的不穩測試規則處理。發版時 `release.py` 也跑一次，「新」從上一版之後算（`--since <上一版>`），不是 PASS 就停。
- 發版前跑一次全部回歸；標完成的已知問題沒有登記測試，`regress_all.py --ledger` 會擋。

### 6. 最終驗收屬於 PO

- 總監和 worker **絕不自稱最終通過**（例如 ART_PASS、OWNER_PASS、RELEASE_READY）。總監最高只寫「建議 PO 驗收」。
- 報告或裁決裡出現 ART_PASS、已驗收這類字時，要有一行 `PO_ACCEPTANCE: <日期> <PO 原話出處>`（檔名#行、訊息編號或原話），或寫 PO_ACCEPTANCE.json 的路徑（5.0.0）。代理可以記錄 PO 的核准，但不能自己核准。`gate_check.py --report／--verdict` 平常只提醒（WARN SELF_ACCEPTANCE）；加 `--strict` 時，紀錄查不到 PO 的話就擋，字句本身只提醒（6.0.0），有 DOWNSTREAMS 卻沒寫 `DOWNSTREAM_SYNC:` 的 P0／P1 報告也一樣。
- 審查系統本身沒驗證、審查失敗、或沒跑，都要照實寫，不可以說檢查通過。
- PO 的回覆要綁到 PO 看的那個成品：候選 ID、commit、入口檔、manifest SHA-256 和訊息編號，寫成 `PO_PRODUCT_REVIEW` 或 `PO_ACCEPTANCE.json`（`docs/02`）。綁不到的回覆不能拿來說「PO 看過這一版」。初衷卡改過之後，舊版的「看過」不算看過新條件。
- 「綁到成品」是指成品檔現在還在、內容和紀錄的雜湊相同（2.2）。只寫了雜湊、沒有檔可以核對的回覆是「成品待核對」，不是已驗收。
- 裁決要有「自己查證的證據」（2.3.0）：每份裁決（`templates/GATE_VERDICT.md` A 節）至少一行寫裁決的人自己跑的檢查，`- `<指令>` exit=<n> at=<HH:MM>`，用 `ran_line.py` 印；沒有這一行，判定不能是 PASS / PASS_WITH_WARNINGS / CONDITIONAL_PASS。`gate_check.py --verdict` 照專案設定 `director_work.json` 的 `"verdict_self_check"`：`"warn"`（2.3.x 預設：印 `~ WARN SELF_CHECK`，exit code 不變）或 `"fail"`（判 FAIL）；要擋就設 `"fail"`，3.0 可能改成預設 `"fail"`。worker 報告裡的指令不算。
- worker 自己寫的 PASS 和證據紀錄只是自述（2.2）。說「這版驗證過」要四樣都有：worker 自述、合格的證據紀錄、鎖定的初衷卡、總監自己重跑通過（DIRECTOR_LOG 的 `EVIDENCE_RERUN` 行）。重跑時加 `--brief` 發現初衷卡條件變了（行尾 `brief=stale` 或 `brief=unconfirmed`），這次重跑不算。
- `PO_PRODUCT_REVIEW` 只認整行紀錄，這是刻意的設計（2.2 說明），和 `DISPATCH`、`EVIDENCE_EQUIVALENT`、`EVIDENCE_RERUN` 一樣：一行從頭就是這個紀錄（前面可以有「日期 |」，後面可以有「| 備註」）。用 `>` 引用的、縮排的、在 ``` 區塊裡的、夾在別的句子中間的，都只是資料，不算 PO 回覆。理由：LOG 裡常會貼 worker 報告、聊天內容或範例；如果引用的字也算，貼一段文字就能假造「PO 看過」。總監記 PO 回覆時，自己另起一行寫完整的紀錄。
- 整行的 `PO_PRODUCT_REVIEW` 只綁 commit 和 manifest（沒有候選 ID、入口檔和它的雜湊），所以只算「對該 commit 的歷史回覆」，不等於這一份候選成品已驗收。要說「已驗收」，用 `PO_ACCEPTANCE.json`：它綁完整的候選身分（candidate_id、commit、entry、entry_sha256、manifest_sha256），工具也會核對檔案還在、內容沒變（`docs/02`）。

### 7. 新增閘門與來源資料

- 新增閘門時，同時列出所有既有素材，逐一補跑；沒過或還沒跑的標「未驗」，不能當成已過。
- 來源的中繼資料（影格率、單位、類型）在匯入時實測並記錄，不沿用假設。
- **證據的設定先寫、後比（2.5.0）。** 擷取、渲染、量測或審查之前，先寫打算用的設定（場景、設定檔、變體、標籤、紀錄編號、前置步驟），跑完從執行本身的輸出讀出實際用到的設定逐項比；任何一項不同，這次結果是 INVALID（照原設定重跑），不是候選的 FAIL，也不從它推根因。填 `templates/SETTINGS_MANIFEST.md`。（教訓：正式設定沒套上、兩組變體疊在一起、地點標籤寫錯、清單漏寫紀錄編號、漏跑匯入步驟，都被當成缺陷，還連帶發出錯誤的根因。）
- **核准閘門前先做可行性檢查（2.5.0）。** 每個條件都要：對到一個現有的量測工具、在現況 commit 上試跑過一次、原則上達得到；放寬量法時，另一個人（或另一個模型）拿一個已知有缺陷的樣本跑放寬後的量法，確認仍然抓得到，抓不到就不能放寬。填 `templates/GATE_FEASIBILITY.md`；有一格沒試跑就是 NOT_VERIFIED，不能核准。（教訓：比對工具漏比一項卻報 SAME、量法漏了區域，缺陷過關。概念參考 Google SRE workbook〈Canarying Releases〉：用注入的錯誤證明指標抓得到壞變更。）
- **量尺先證明看得到（2.6.0）。** 檢查器對到 0 筆、少於預期、對不上一行從實際輸出複製來的樣本（空白、大小寫、副檔名照原樣），或輸入被截斷，結果都是 INVALID：先修量尺或輸入再判，不報 FAIL 也不報 PASS。正、負對照各用一行實際輸出，不用手寫的乾淨字串。`tools/ruler_check.py lines|files` 印出找過的副檔名，`--real-line` 驗樣本，`--cap-key` 讀截斷計數。（收件匣 L-079、L-086）
- **計畫要對到程式碼，跑完比啟動參數（2.6.0）。** 測試計畫的每個開關、鏡頭、輸出項寫程式位置（檔案:行號），確認在要跑的那個 commit 裡；跑完先比 log 印出的啟動參數和計畫，不符的場次整場 INVALID，不判。`tools/run_plan_check.py --plan --repo --commit --log`。只在編輯器工具或別的分支才有的項目，在計畫裡寫明並另排。（收件匣 L-080）
- **表現層用模擬時鐘（2.6.0）。** 混合、停留、移動用模擬或比賽時鐘的 dt，不用牆鐘；擷取場次記錄每格 dt，判定動作前先確認那幾格的 dt 正常。只在擷取時出現的跳動先查時鐘，並記成「實機掉格時也會發生」的風險，不當成假象丟掉。（收件匣 L-081）
- **涵蓋數用獨特內容算（2.6.0）。** 審查包和證據的涵蓋數一律用內容 hash 去重；每個預先登記的必要片段都要有獨特的圖，缺一段就 INVALID。`pack_check.py` 最後一行的 `unique=n`、`~ DUPLICATE`，manifest 的 `required_segments`。（收件匣 L-085）
- **量測不被污染、先估次數（4.0.0）。** selftest、評測、benchmark 用 `tools/measure_guard.py -- <指令>` 包起來跑：每次前後算追蹤中檔案的雜湊和 HEAD，有變就整個結果 `MEASURE: INVALID`，列出哪些檔、哪一次；預設跑 5 次，報最小、中位、最大。讀數值用 `--metric` 時一定帶 `--unit`（數字沒有單位不算結果）。要比兩版時先跑一小組，`--diff <想分辨的差距>` 依這組的變異算出每版要跑幾次（`~ RUNS_NEEDED`），次數不夠印 `~ WARN UNDERPOWERED`。一輪只改一個變因。

### 8. 說「做完」之前、除錯、請人審查（2.4.0）

- **先重跑，再說做完。** 報告「完成 / 修好 / 測試通過」之前，在同一輪重新跑一次驗收指令，把指令和輸出結尾原樣貼上（`ran_line.py` 印 RAN 行）。前幾輪的結果、記得的結果、「應該會過」都不算；沒重跑就寫 `NOT_VERIFIED` 和原因。完成度表的 100 也一樣要指向實際行為的證據（`tools/completion.py`，沒有證據算 75）。
- **系統化除錯，一次只改一件事。** 順序固定：
  1. 重現：寫下最短的重現步驟和看到的結果；重現不了，先找條件差在哪（上面「測試條件 vs 參考條件」表），不猜著修。
  2. 一個假設：寫下根因假設和「如果它對，會看到什麼」。
  3. 一個改動：只改支持這個假設的一處。
  4. 重驗：用同一個重現步驟再跑一次，前後結果都留下。
  沒變好就退回改動，回到第 2 步；這算一輪，記進 `FIX_ROUNDS:`。三輪一組沒過，下一步是根因研究（第 4 節，`round_check.py` 會檢查），不是第四次嘗試。
- **請人審查時，給成品不給結論。** 審查請求只寫：要看的東西（路徑、commit、怎麼跑）、要回答的問題、驗收條件；不寫自己的判斷或「應該沒問題」。視覺類照第 2 節三層盲審包；程式類給 diff 範圍和要跑的測試。審查回來的每一項都要處理：修、或寫明為什麼不修，不能默默略過。
- 概念參考 obra/superpowers（MIT）的 verification-before-completion、systematic-debugging、requesting-code-review 三個做法，沒有複製文字或程式（CHANGELOG 2.4.0 Credits）。

## 範例：視覺類專案（選用）

- 固定機位：例如主體背後、正面、左側、右側四個固定攝影機，每個機位看完整動作，連續影格涵蓋開始到結束。
- 全解析度局部：畫面裡每一個人物的頭肩、雙手、雙腳，不只主角；人太小就再拍一個近的版本。
- 關鍵時刻（接觸、放開、落地）前後各至少 5 個連續影格。
- 從載入到第一個可用畫面，每 0.5 秒抽一張。
- 自動探針只用來提早抓錯：朝向角度、物體間距、長時間不動的角色、重複或跳動的位置、載入到第一個畫面的時間。探針數字正常不代表畫面正常。
- 看圖有上限：大量讀圖可能撞到一段時間內的讀圖額度（原專案約 2 小時 70 張），盲審一次只跑一個、每張只開一次、總覽優先。

## 為什麼

- 原專案最嚴重的漏檢，都是「數字對了，就沒人再看成品」：路徑正確，但主體的方向是反的；被問到的一側修好了，另一側沒人看；背景的角色一直僵著。
- 審查者看到作者的結論，就會被結論帶走；所以先看成品、後看答案。
- 作者挑的視角，常常剛好避開缺陷；固定視角讓缺陷沒地方躲。
- 修正沒有上限，就會一直修、一直花；三輪後換方法或回報，比第十輪更有價值。
- 最終驗收是 PO 對產品的判斷，不是流程能代替的。

## 發布前看 CI（1.3.2，L-046）

- 合併、打 tag、建 Release 之前先看遠端 CI（`gh pr checks <PR>`）：全綠才發布。發版順序（5.0.0 C1C 裁定 2）：先推分支 → 等 CI 綠 → `delivery.py ci` 取收據 → 打 tag；不先關 `ci_receipt` 再發。本機三版 selftest 通過不能取代 CI：runner 的 Python 小版本和本機不同。
- tag 打錯不移動、不刪；修好後發下一個 PATCH。
- CI 收據（4.0.0，C5，預設關閉）：要把「交付的這個 commit 在 CI 上的結果」留成紀錄，就在交付紀錄寫好之後跑 `python -I -X utf8 tools/delivery.py ci --director DIRECTOR`。它讀 `gh run list --commit <交付的 commit> --json ...` 和 `gh workflow list --json ...`，把每個 workflow 最新一次的 run id、attempt、結論，和 workflow 檔在那個 commit 的 sha256 寫進 `DELIVERY.json` 的 `ci` 區。印 `DELIVERY_CI: PASS`（全過）／`FAIL`（有沒過的）／`PENDING`（還在跑）／`NO_RUN`（有 workflow 但這個 commit 沒跑）／`NOT_AVAILABLE`（專案沒有 CI，不算失敗）；`gh` 不能用、沒登入、輸出讀不懂，印 `INVALID`、什麼都不寫。要強制每次交付都有收據，在 `director_work.json` 寫 `"delivery": {"ci_receipt": true}`；有收據或開了這個選項，`delivery.py check` 和 `gate_check.py --final` 才核對：收據不是交付的 commit（`CI_OTHER_COMMIT`）、workflow 檔後來改了（`CI_WORKFLOW_CHANGED`）、結論不是全過（`CI_NOT_PASSED`）、開了選項卻沒收據（`CI_RECEIPT_MISSING`）都判 FAIL。測試或離線時用 `--runs-json`、`--workflows-json` 讀存好的 gh 輸出檔；`DW_GH` 指定別的 gh 程式，`DW_GH=off` 當成 gh 不能用。
- CI 時間預算（4.0.0，R-08）：整個 CI job 跑完不超過它 `timeout-minutes` 的 80%；單一測試不超過總時間的 10%。超過就先拆或加速，不先調高逾時。pytest 專案用 `--durations=20` 找最慢的測試；pytest-timeout 給單一測試上限（Windows 用 `timeout_method=thread`）；workflow 每個 job 都寫 `timeout-minutes`。
- 不穩的測試（flaky，同一份程式有時過、有時不過）：第一次失敗、重跑就過的，就記進 `FLAKY_REGISTER.md`（`templates/FLAKY_REGISTER.md`），不只重跑。同一個測試記到第 3 次，必須開工單找根因；找根因的期間可以移到隔離的 job，但不刪測試。pytest-rerunfailures 只能用在那個隔離的 job，主 job 不自動重跑。
- 新測試要在 CI 條件下連過 3 次才算數：`python -I -X utf8 tools/repeat_groups.py --count 3 <selftest 組名>`，或 `tools/repeat_groups.py -- <命令>`（pytest 專案可用 pytest-repeat 的 `--count=3`）。印 `REPEAT: FLAKY` 就照上一條處理。參考：https://testing.googleblog.com/2016/05/flaky-tests-at-google-and-how-we.html ；https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions

## 不誤擋（5.0.0，KI-156、KI-188）

- 每條會擋下動作的規則（`guard_rules.json` 的 deny／ask 規則，和 hook_guard、stop_gate、dispatch_check、safety_gate、delete_guard 各自的 `BLOCK_RULES` 表）都寫三件事：`purpose`（要防什麼）、`why_not_remind`（為什麼提醒不夠）、至少 3 個貼近邊界、一定要放行的反例（`example_allow`／`negatives`）。只提醒、不擋的規則不用寫。
- `python -I -X utf8 tools/rules_purpose_check.py check`：缺欄位、反例不到 3 個、或反例被任何一道檢查（不只它自己那條）擋下，就印 `FAIL ...`、exit 1；全部正常時什麼都不印。
- `rules_purpose_check.py replay --calls tools/samples/normal_work_calls.jsonl`：一份手寫的正常工作紀錄，所有檢查一起跑；沒標 `"expect": "block"` 的被擋是 `FALSE_BLOCK`，標了卻放行是 `MISSED`。`corpus --transcript <檔或資料夾> --out <repo 外的檔>` 可從本機對話紀錄做一份只留工具名、指令、路徑的紀錄，再拿去 `replay`：對話、工具結果、檔案內容、編輯字串都不留，指令裡的 here-doc 內文、密鑰、email、家目錄也遮掉；`--out` 落在 git 工作樹裡會拒絕（exit 2），這份紀錄只放本機（C1A 裁定 4）。真實紀錄沒有 `expect` 標記，裡面本來就該擋的動作也會列成 `FALSE_BLOCK`，要逐條看是不是真的誤擋。
- 誤擋統計：`hook_guard.py --block-log FILE` 每次擋下記一行（時間、規則、類型、決定、工具、tool_use_id，不記指令內容）；`rules_purpose_check.py overrides --log <動作紀錄>` 算每條規則擋了幾次、之後照原樣執行了幾次；`doctor.py --block-overrides <動作紀錄>` 對「至少 2 次、過半照原樣執行」的規則印 WARN，代表疑似誤擋，回頭看它的目的和反例。
- 改這些檔案的工單要有「C1. 不誤擋」段（`templates/WORK_ORDER.md`），否則 `dispatch_check.py --order` 是 `FAIL FB_MISSING`；不動判斷的寫 `誤擋: N/A <理由>`。
- `rules_purpose_check.py latency` 量一次 hook 執行的時間（中位數、p95、最大），大部分是 Python 啟動。
- 變體的擋下規則模組（5.0.0 C3L1，KI-249）要登記在 `adapters/<x>/VARIANT.json` 的 `block_rule_modules`（從 repo 根算的 .py 路徑清單）。每個模組要有 `BLOCK_RULES`，每條規則要有 `purpose`、`why_not_remind`、出口（`exit`、`allowed` 或 `way_out`）和 3 個以上 `negatives`（只提醒、不擋的規則除外）；模組還要有 `false_block_probe(rule_id, negative) -> bool`。規則如果是某條基板規則的平台版，加 `"refines": "G40"` 這類欄位，擋下時就會顯示那條基板規則的原因和出口。

## hook 延遲（5.0.0，KI-107）

每次呼叫工具前，平台都會啟動一次 `hook_guard.py`。量法：`python tools/rules_purpose_check.py latency --runs 7`（每種呼叫跑 7 次，印 `LATENCY <呼叫> runs= median= p95= max=`）。5.0.0 發版前在 Windows 11、Python 3.11.9 量到：

| 呼叫 | 中位數 | p95 | 最大 |
|---|---|---|---|
| bash git status | 203 ms | 232 ms | 232 ms |
| bash pipeline | 212 ms | 253 ms | 253 ms |
| read file | 199 ms | 246 ms | 246 ms |
| write file | 200 ms | 225 ms | 225 ms |
| denied rm | 241 ms | 294 ms | 294 ms |

- 大部分是 Python 啟動和載入規則；擋下的那筆多約 40 ms（寫 stderr、找規則說明）。
- 數字會隨機器與防毒軟體變動；換機器或改規則後重量一次，貼在發版紀錄。
- 這是量測，不是門檻：沒有「超過幾 ms 就失敗」的規則。

## 規則登記與提醒（5.0.0）

- 每條新加或改過的規範句，都要在 `tools/RULES_REGISTRY.json` 登記它怎麼落實。
  - 登記的方式分成 block、ask、remind、hint、check、test、standard、text、judgment 幾種。
  - 檢查指令：`rules_registry.py check`。
- 新規則照這個順序選落實方式（R-6）：能刪就刪 → 檢查（工具或測試）→ 標準（範本或格式檔，form standard 要寫出檔案）→ 判斷（judgment，寫理由和驗證方法）。
  - 只寫成文字（form text）的規則，`guard_check.py` 會列成 MISSING；改登記成上面任一種就過。
- 判斷型規則（5.0.0 KI-187，R-7）：
  - 登記 judgment 要寫 `judgment_reason`（為什麼不用工具）和 `verify`（驗證情境：會用到這條規則的情境，和要看什麼）；少一項 `rules_registry.py check` 失敗。
  - 判斷型不做成關鍵字檢查，規則有沒有用看 AI 的行為。
  - 驗證方法：同一個情境分兩組跑，一組照常給規則，一組完全不給這條規則（對照組）；規則的每種寫法都要跑，每組每種寫法至少 5 次。
  - 每次記下有沒有做到 `verify` 寫的事。比兩組做到的比例，也看同一組每次結果差多少（變異）：變異大表示寫法不穩，先改寫法；兩組差不多表示規則可能沒用，照 R-6 考慮刪掉。
  - 5.0.0 只寫方法、不實跑；要跑時由總監排，用自己帳號的額度。
- 規則編號：基板和變體共用一份登記 `tools/RULE_IDS.json`（5.0.0 KI-192）。
  - G 加數字的編號歸基板。變體沿用基板的 G 編號，只能是同一條規則；變體自己的規則用自己的前綴（agy `AG`、cdx `CDX_`、dsh `DSH_`、cld `CLD_`）。
  - 撞號時 `rules_registry.py check` 失敗（RULE_ID_COLLISION／RULE_ID_PREFIX），訊息寫出改名建議。
  - 同一個編號在基板和變體指不同規則，由人判斷後記在登記檔的 `collisions`；變體還在用就失敗，直到改名。
- 同一條教訓第二次出事，就要升級成回歸測試。
  - 已知問題總表裡，同一個防重犯條目（AR）被兩列以上引用，至少一列要有回歸測試；`guard_check.py --ledger` 檢查。
  - 程式看不到的教訓，在登記表寫一列 judgment，`ar` 列出那個條目，寫明理由。
- 規則改動要留紀錄：
  - `rule_change.py diff --since <版>` 會列出改了哪幾句、哪條防護、哪個設定。
  - DW 自己的規則檔改了，這版的 CHANGELOG 段要寫到它，也要寫一行「對齊初衷」。發版時由 `rule_change.py changelog` 檢查。
- 專案規則最大：
  - 專案自己的規則檔（CLAUDE.md、AGENTS.md…）有寫的事，照專案的規則。
  - DW 預設讓位，讓位時記一行 `rule_override`。doctor 會用 `rule_change.py overrides` 列出來（`doctor.py --health`）。
  - 使用者改自己的規則檔時，稽核 hook 自動記一行 `rule_change`，不擋。
- 提醒只提醒、不擋：
  - `rule_hints.for_event` 在 Stop、PostToolUse、PreToolUse 給 `HINT <id>: …` 行（stop_gate、audit_log、hook_guard 都接上了）。
  - 沒觸發時沒有任何輸出，同一輪最多一次。
  - 一輪是指兩次 Stop 之間。
  - 設定在 `director_work.json` 的 `runtime.hints`：message_limit、go_board、heavy_patterns、approval_patterns、self_decide、director_log。
  - 用 `off` 列出 id，就能關掉那條提醒。
  - 各條提醒在什麼時候出現，看 `RULES_REGISTRY.json` 的 H-* 列。
- 影響結果的設定改了，算一次發版：
  - 在 DIRECTOR_LOG 寫兩行 `CHECK_AT <時間> <項>`，分別在 24 小時和 7 天後複查（`rule_hints.py check-at <項>` 產生；release.py 發版完成時也會印）。
  - 複查完記一行 `CHECKED <項>`。到期還沒複查，Stop 時會提醒（H-176）。
- 核准一次一件：
  - PO 的核准要記下原話（遮罩過）和範圍：`rule_hints.py approve`；`spec_gate.py approve --from-chat` 驗過原話後也記一份（核准只存一處）。
  - 範圍內的同一個動作，引用原話照做，不重問（H-185）。
  - 同類動作超出範圍，要另外問（H-185S）。
- 紀錄裡的時間要讀時鐘再寫：`check_future_time.py scan`（P-20 `FUTURE_TIMESTAMP`）；`gate_check.py --resume` 遇到紀錄欄位（`UPDATED:`、`ts:`…）晚於現在判不過，其他行只提醒，doctor 只顯示。
- 接手盤點：
  - `check_inventory.py handoff` 檢查秘密、可見性、部署快取、凍結清單四項（`handoff.py export --inventory` 一起跑）。
  - `check_inventory.py code --plan` 找出程式裡有、計畫裡沒寫的開關（`handoff.py export --code-inventory <計畫>`）。
- 狀態頁：`status_gen.py` 產生的 status.py 會跑 `rule_hints.py po-pending`，PO_PENDING 裡總監可以自己決定的項目印成 `~ WARN PO_PENDING_SELF`，不影響結果。
