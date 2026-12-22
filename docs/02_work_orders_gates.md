# 02 工單、Gate、報告與測試

## 規則

### 治理模式（依風險選）

- **Direct**：純查詢、文件、沒有風險。
- **Standard**：一般隔離開發，可以回退。
- **Strict**：核心邏輯、資料格式、存檔、對外介面、跨分支整合、發布。
- 流程：`Baseline → Plan → Isolated Change → Build/Test → 成品檢查 → Evidence → Gate → Checkpoint`。

### 工單

- 一律落檔：`DIRECTOR/orders/WO-<編號>-<短名>.md`，格式見 `templates/WORK_ORDER.md`。訊息只附路徑、一句摘要和必要的決定。
- 必填：`PRIMARY_WORKER / MODEL / EFFORT / FALLBACK / GOVERNANCE / BASE_REF / SCOPE / FORBIDDEN / ACCEPTANCE / DELIVERABLES / STOP_RULES`。
- BASE_REF 寫 `origin/main @ <commit>`：派工前先 `git fetch`，填 fetch 後遠端分支的最新 commit（2.2.2）。`gate_check.py --order <工單> --repo <專案>` 會自己 fetch 再比：commit 不存在或落後遠端時印 `~ WARN BASE_REF`，加 `--strict-base` 判不過；fetch 失敗或不是 git checkout 會印「not compared with the remote」，不當作通過。故意從舊版開工就在工單寫明理由。開關在 `director_work.json` 的 `"base_ref"`（`check`、`fetch`、`strict`，預設 true／true／false）。
- 內容分段：A 背景、B 目標（MUST / OPTIONAL / OUT OF SCOPE，加上 SCOPE / FORBIDDEN 路徑清單）、C 執行前檢查、D 實作要求、E 驗收條件、F 安全與版控、G 完成定義。
- 驗收條件每項有：ID、類型、要求、驗證方法、預期。結果（實際、證據、狀態）寫在 TASK REPORT 的 ACCEPTANCE 表，不寫回工單。Mock 和單元測試不能當成真實環境的驗收。
- 類型 `AUTO / REVIEW / PO`：
  - AUTO：有指令可以重跑，總監重跑後判定。核准的指令寫在工單的 `CHECKS:`（`templates/WORK_ORDER.md` E 節），派工雜湊一起鎖住。
  - REVIEW：要有人看成品，獨立審查後由總監判定。開工前寫明誰看、從哪個角度看、看多大範圍、看哪些常識閘門項目（`docs/07`）。
  - PO：只有 PO 能判。
  - worker 能填的狀態以 `tools/vocabulary.json` 為準：REVIEW 最多填 `READY_FOR_REVIEW`，PO 只填 `PENDING_PO`。
- `TRACES_TO` 寫這張工單服務的需求或決定編號，沿用專案已有的編號；格式寫在 `director_work.json` 的 `trace_id_pattern`。
- 初衷卡改了以後（2.1，shadow：只加 `~` 提示，不改 exit code；舊工單照樣通過）：
  - 工單可以選填 `BRIEF_REVISION` 和 `BRIEF_FINGERPRINTS_V1`，值照抄 `gate_check.py --brief BRIEF.md` 印的兩行。每條 B 的指紋是 `brief-row-v1\n` 加上 [ID, 類別, 內容, 怎麼算做到] 精簡 JSON 的 sha256。
  - `--order / --match / --preflight` 加 `--brief BRIEF.md`：工單記的那條 B 被改掉，印 `~ BRIEF_STALE <WO> <B> <受影響的 AC>`（舊條件驗過，新條件待重驗）；被刪掉是「需求已取消，待調整範圍」。同一編號出現兩次、欄數不對，或工單沒記指紋，印 `~ BRIEF_UNCONFIRMED`（依據未確認）。
  - 初衷卡定版時，使用者在對話裡說對，代理就跑 `spec_gate.py approve --from-chat`（有宿主對話紀錄就加 `--transcript <檔>`，工具在紀錄裡找使用者原話，找不到或只在代理自己的話裡就拒絕；沒有紀錄或紀錄讀不到時原話照寫在卡上、記成 UNVERIFIED（verified=false），閘門給警告、不擋，KI-223）。核准是使用者的決定，代理只負責把證據交給工具，不能自己核准（5.0.0 KI-031）；同一個工具 `spec_gate.py approve --brief BRIEF.md`（3.0.0；舊的 `gate_check.py --brief BRIEF.md --snapshot brief-history` 寫同一個快照）：只收 LOCKED、有版次、有使用者確認時間和原話、未決事項清掉、現成方案調查有寫的卡，原子寫入快照（`brief-history/` 只由這兩個工具寫，其他寫入 hook 擋下：G45，5.0.0 KI-211），印一行 `BRIEF_LOCKED rev=<n> sha=<雜湊> snapshot=<路徑>`，原樣寫進 `DIRECTOR_LOG`。沒過這一關，`--hash` 不印工單的 DISPATCH 行；使用者自己關閉了規格閘門（平台 hook 驗過原話的紀錄）時照印，另加一行 `SPEC_GATE: OFF`（5.1.0，KI-313）。之後加 `--dispatch-log` 時，以最新一行 BRIEF_LOCKED 為依據；定版後的草稿不算。
  - 派工時用 `--hash 工單 --snapshot order-history` 留下工單原檔。工單改版、用 `EVIDENCE_EQUIVALENT` 沿用舊證據時，`--match ... --order-history order-history` 拿舊工單記的指紋比對；條件變了就印 `BRIEF_STALE`，找不到舊工單就印 `BRIEF_UNCONFIRMED`。
- Worker 不改工單的驗收條件和規格。發現條件做不到、互相矛盾或有錯，回報 `BLOCKED` 並寫明原因，由總監裁決後改工單。
- 總監改工單時 `REVISION` 加 1，在 H 節記一列（誰改、原因、影響的 AC）。派工時用 `gate_check.py --hash` 印出工單雜湊，把它印的 `DISPATCH <WO-ID> rev=<n> sha=<雜湊>` 那行原樣寫進 `DIRECTOR_LOG`（同一工單以最新一行為準）；worker 在報告填 `ORDER_SHA256`。審查時 `--match ... --dispatch-log DIRECTOR_LOG.md` 拿派工紀錄比對：工單被改過再重算雜湊也會被查出；DISPATCH 必須獨占一行，引用、縮排或圍欄裡的不算；沒有紀錄時各模式都失敗。這是事後查出，不是事前防止：誰都還是改得動工單。
- 發工單前想清楚需求、現有結構、相依、邊界條件、測試方法，一次給完整。
- 先用 DW 現有的工具（2.3.0）：要檢查、計數、比對、等待、整理狀態之前，先查 `tools/README.md` 有沒有現成的；有就用，沒有才自己寫，並在報告寫為什麼現有工具不夠。工單的 D 節列出這次要用的 DW 工具。
- 工具分工表（5.0.0）：專案有指定或已付費的工具時，在 `DECISION_REGISTER.md` 或專案規則檔寫一張工具分工表（哪類工作用哪個工具、誰決定的）。找現成候選、核准做法前先看這張表；表上有工具的工作不另寫腳本代替（`docs/10` 第 167 條）。操作軟體時，有程式介面（API、命令列、腳本介面）就先用程式介面，不動使用者的桌面；沒有介面才用畫面點擊，並在報告寫為什麼。
- 製作類工單的第一步固定是「既有資產盤點」：未合併的分支（`git log --all -- <路徑>`）、需求方提供過的檔案、舊報告。盤點結果寫進 gate 報告。盤點不只看專案內：RESEARCH_CLASS = NEEDS_RESEARCH 的工單另外交 C0 既有做法調查（`templates/WORK_ORDER.md`），交了才准開第 1 輪（4.0.0）。
- 規格審查：Strict 和 Standard 工單放上待決頁前必做（Desktop 的做法見 `docs/11`；2.2.5 起 Standard 也必做），Direct 不做。總監開一個短上下文、只讀的 subagent，照 `templates/SPEC_REVIEW.md` 審工單；結果只給總監參考，不增加 PO 的工作。每次在 `DIRECTOR_LOG` 記下花費（subagent 回報的 token）、抓到的問題和審查者的 `session=`；花費高過它省下的返工時報 PO，要不要降回選用由 PO 決定。
- 多個 AI 一起做外部研究（4.0.0，R-10）：開始前凍結一份快照（檔名、行數、sha256 列成清單），寫一張專案身分卡（專案做什麼、限制、已決定的事、不要碰的東西），每個 AI 用同一份提示詞（`templates/EXTERNAL_RESEARCH_PROMPT.md`）。每個 AI 先各自獨立回答，之後才互相看對方的答案。
  - 彙整（`templates/RESEARCH_CONSOLIDATION.md`）：每一輪列出來源檔和閱讀狀態 `READ_FULL`／`READ_PARTIAL`／`NOT_READ`；還有 `NOT_READ` 就不下結論。
  - 每條結論標 `立即修`、`先建模型` 或 `等資料`；`等資料` 的不開工單。一般工單的結論也照這三類標（報告的 `CONCLUSION_CLASS:`）。
  - 外部 AI 給的數字標「未查證」，本機重算過才拿掉。
  - 互審時隱去作者，只寫 A、B、C；盲審的順序打亂，並放一組已知答案的對照組。被測的模型不當審查者；不用使用者自費的服務。領域審查（`docs/07` 第 5a 節）也照這幾點。
  - 外部建議（其他 AI、審查報告、轉貼）照四種狀態處理：採用、改寫後採用、不採用（寫理由）、待查證（寫要查什麼）；判斷前自己讀原文，不只讀摘要。處理結果記在 `DECISION_REGISTER.md` D 節。
- 下游同步（4.0.0，R-11）：有下游（從本專案複製或衍生出去的 repo）的專案，在 `DIRECTOR_STATE.md` 寫 `DOWNSTREAMS:` 清單（`<owner>/<repo>` 和複製的範圍）。修了 P0／P1 的報告加 `DOWNSTREAM_SYNC: <repo> pending | done | n/a`（`templates/TASK_REPORT.md`）。`pending` 時總監通知那個下游的總監；改下游的檔要那邊的 PO 核准，本專案不直接改。比對哪些檔不同用 `tools/base_sync_check.py`（`CHANGED`、`OVERRIDE_STALE`）。
- 驗收條件的 4.0.0 欄位（R-02）：工單寫 `DW_RULES = 4.0.0` 以後，每條 AC 另寫測試層級、測試類型、預期來源、參考樣本（選項和寫法見 `templates/WORK_ORDER.md` E 節；預期來源怎麼對應到 SELF／INDEPENDENT 見 `docs/13`）。預期裡的數字帶單位。每條 AC 的預期來源都是 SELF 時印 `~ WARN ORACLE_SELF_ONLY`；缺欄是 WARN，`gate_check.py --order --strict` 判 FAIL。測試全部通過，只證明程式和自己一致，不證明領域上算得對（`docs/07` 第 5a 節）。補救單另寫 `CONTINUES_ROUNDS_OF`（`docs/07` 第 4 節）。

### 使用者的要求和做過的東西（6.0.0，KI-340～344、KI-347）

- 使用者每提一個要求，總監同一輪在 `DIRECTOR/REQUESTS.md` 記一列（範本 `templates/REQUESTS.md`）。狀態寫「已生效」只在使用者拿到的版本裡看得到之後。使用者不用填這張表。
- `tools/request_ledger.py` 自動核對：要求過期、寫已生效但提交沒進成品、開關沒打開、做出來七天沒有決定、使用者講過兩次卻還沒有自動檢查。派工、收尾、交件和發版時自己會跑，平常只提醒；`release.py` 列出來讓總監逐項處理。
- 這張表只知道有人登記的事，所以另外查三件（6.0.0，KI-373～375）：
  - 沒提交的檔：每個工作樹裡改了沒提交、七天沒動的檔會列出工作樹、檔數和最後修改日。提交；或在成果表寫明處置（資料夾名稱要寫進那一列）。
  - 程式碼裡的開關：總監看一次專案的開關寫在哪裡，把取名稱的樣式填進 `requests.switch_patterns`；沒填時 `NOT_CHECKED` 會一直寫「沒有查」。開發用的開關和參數寫進 `switches_ok`。
  - 使用者後來說的話：表上次更新之後使用者又說了什麼，下一輪開頭會列出來，每則只提一次。總監讀：有新要求就記一列；沒有就跑一次 `request_ledger.py seen --upto <編號> --note 無新要求`。程式不判斷哪句是要求。
- 派「做新東西」的工單前先查有沒有做過：`dispatch_check.py --order` 會自動跑 `have_it.py`，把找到的檔案、未合併的分支和紀錄寫進工單。要重做，寫一行 `已有的東西: N/A <原因>`。
- 使用者說不做的，在決策登記寫 `停做：關鍵字`；再出現在工單或待辦時會被指出。使用者說要重新做，寫 `重啟：關鍵字`。
- 用 `start_session` 或子代理交辦也要先有工單（平台內建動作不會經過 `dispatch_check.py`），否則 hook 會提醒。

### 檢查要說查了什麼（6.0.0，KI-348）

- 每個檢查印兩行：查了幾個、哪些沒查。查到 0 個是檢查壞了，不是通過。
- 專案自己的檢查放 `DIRECTOR/tools/local_checks/*.py`，用 `SCOPE` 宣告範圍；同類檔案在範圍外會被指出。寫完跑 `doctor.py --local-checks`，看它載不載得起來、會在哪個閘門跑（KI-370）。

### 研究與設計：限制性規則（4.0.0，G-17）

- 每條限制性規則（不做、擋掉、只准）都寫明理由、適用範圍、誰決定的、什麼時候回頭看，記在 `DECISION_REGISTER.md` E 節（`KIND`、`REASON`、`SCOPE`、`DECIDED_BY`、`REVIEW_AT`）。
- 換架構或換計畫前，從程式和線上設定列 `DECISION_REGISTER.md` F 節「換架構功能清單」；不搬的用白話整批告訴 PO，PO 知道了才算定案（4.0.0，G-20）。
- 開新計畫、換計畫用 `templates/PLAN.md`：每項工單對照防重犯索引（`templates/ANTI_REPEAT_INDEX.md`）寫一致或取代，總表沒結的問題都有工單帶或附決定編號，列研究覆蓋，舊計畫每項寫在「舊承諾對照」；交出前跑 `python -I tools/plan_check.py PLAN.md --ledger KNOWN_ISSUES.md --index ANTI_REPEAT_INDEX.md --old-plan 舊計畫.md`（5.0.0，KI-002）。
- 限制分兩類，分開記：
  - `SAFETY_FLOOR` 安全底線（資料外洩、權限、花費上限、不可逆操作）：只有 PO 能改。
  - `TASTE_OR_PHASE` 品味或階段目標（風格、先後順序、比較範圍）：每個大階段結束時重新檢查一次，`REVIEW_AT` 寫日期或哪個階段結束。沒寫，`gate_check.py --final` 印 `~ WARN RESTRICTION_NO_REVIEW`。
- 研究和設計因為某條規則排除了選項，報告要列出「被哪條規則擋掉、擋掉什麼、解開會怎樣」，不默默濾掉：`templates/RESEARCH_CONSOLIDATION.md` 的「被規則排除的選項」一節，沒有就寫 `NONE`。研究彙整缺這一節，`gate_check.py --final` 印 `~ WARN RESEARCH_EXCLUDED_MISSING`。
- PO 放寬或推翻一條規則時，搜尋這條規則在程式、文件、工單、記憶裡的所有副本，一次改完；舊的那列標 `SUPERSEDED_BY <新 ID>`。`tools/rule_copies.py <ID> --root . --root <記憶資料夾> --register DECISION_REGISTER.md --new <新 ID>` 列出所有副本，舊列沒標就 FAIL（5.0.0）。
- 引用 PO 的限制，照原話的程度寫：「輕微可以」不能寫成「一律擋」。
- 重大升級前，盤點一次「被擋掉的好建議」（哪條規則、擋掉什麼、建議解開還是維持），交給 PO 決定。
- 這幾項只提醒、不擋。為什麼：限制寫成「永遠」，又沒寫回頭條件，PO 早已放寬的事還被擋著，好建議幾週沒做也沒人看到（`docs/10` 第 152 條）。

### Gate 與回報

- Worker 在 gate 完成、卡住、需要裁決、要偏離工單時回報，一個 gate 只送**一則完整**的 TASK REPORT（`templates/TASK_REPORT.md`）。
- 暫存檔位置（2.2.3，L-053）：harness 給的 scratchpad 和系統暫存資料夾（`%TEMP%`、`/tmp`）算工作區外：不在工單範圍內，總監看不到也重跑不到，session 結束可能就沒了。自寫的腳本、暫存輸出一律放工單的 `WORK_DIR`，RAN 寫的也是 WORK_DIR 裡的路徑。開工時先把 TEMP、TMP（及 TMPDIR）設成 `WORK_DIR/tmp`（2.2.4），工具和測試自己開的暫存檔也落在 WORK_DIR。2.2.5：Git Bash 裡 `export TEMP=...` 管不到 Windows 的 Python：Git Bash 自己匯出 TMPDIR（指向系統暫存資料夾），Python 的 tempfile 先讀 TMPDIR 才讀 TEMP；agent 每次 Bash 呼叫是新的 shell，上一次的 export 也不留。所以設了環境變數 `WORK_DIR` 時，DW 工具自己把暫存檔指到 `WORK_DIR/tmp`；自寫的腳本要在同一個呼叫裡設 `TMPDIR=<WORK_DIR>/tmp`。
- 交件前 worker 跑三支工具，把結論行貼進 TASK REPORT：`tools/scope_check.py`（改動有沒有超出工單）、`tools/gate_check.py`（欄位和用詞）、`tools/evidence_record.py`（驗收指令留下重跑指令和產物雜湊）。AUTO 條件在最後一次 commit 之後記錄，ACCEPTANCE 表的證據欄寫紀錄的 `.json` 檔名；總監用 `gate_check.py --match 報告 工單 --evidence-dir 證據資料夾` 核對紀錄真的 exit 0、HEAD 相同。
- 總監審查時自己重跑 `scope_check.py`、`evidence_record.py verify 紀錄 --rerun --order 工單 --dispatch-log DIRECTOR_LOG.md --repo <候選 commit 的乾淨 worktree> --candidate <40 位>` 和 `gate_check.py --match 報告 工單 --dispatch-log DIRECTOR_LOG.md`，不只看報告怎麼寫。`--rerun` 跑的是工單 `CHECKS:` 裡核准的指令，不是 worker 寫在紀錄裡的；紀錄的指令不同或不是在候選 commit 記的，都算不符。它在候選 commit 的 tree 複製出來的暫存資料夾裡跑，仍會執行候選 commit 的測試碼，不是沙箱；`--repo` 用 `git worktree add --detach` 開的乾淨目錄。worker 記證據時加 `--order 工單`，紀錄就綁住工單版次；工單改版後要沿用舊證據，總監在 DIRECTOR_LOG 寫整行 `EVIDENCE_EQUIVALENT <WO-ID> rev=<舊> sha=<舊雜湊> to rev=<新>`，否則 Strict 失敗。Strict 工單再加 `--evidence-dir 證據資料夾 --candidate <git rev-parse worker 分支>`，少一個就失敗：報告、證據紀錄和裁決的 `CANDIDATE_HEAD` 都要指向同一個 commit。只有 `verify --rerun` 才算重跑驗證；`--match --evidence-dir` 和不加 `--rerun` 的 `verify` 只是讀 worker 自己寫的紀錄，`--rerun-recorded` 跑的也是紀錄裡寫的指令。`--match` 檢查每條驗收條件都有結果、狀態符合類型、PASS 附證據、工單雜湊和派工紀錄相符；不給 `--dispatch-log` 就只能和工單現在的樣子比。工具通過只代表格式、範圍和檔案對得上，不代表做對了；下面四階段照做。
- AC 用 git（2.2.3，L-055）：`CHECKS:` 的程式寫裸名稱會被 `--rerun` 擋下（PATH 會選到哪支程式說不準），git 是例外，只限唯讀子指令 `diff`、`show`、`log`、`status`、`rev-parse`、`ls-files`、`cat-file`，例如 `["git", "diff", "--exit-code", "<BASE_REF commit>", "--", "tests/"]`。子指令前不能有選項（`-c`、`-C`），其他子指令（push、commit、reset、checkout…）和會寫檔或執行程式的選項（`--output`、`--ext-diff`、`--textconv`、`--filters`、`--no-index`）都擋。git 檢查要用歷史，所以在 `--repo` 裡跑（不是複製出來的資料夾），跑完照樣重讀 repo，有變就不符。只要確認鎖定的測試檔沒被改，也可以不用 git：工單寫 `TESTS_LOCKED: <路徑> sha256=<64 位>`，CHECKS 用 python 算雜湊比對，不需要歷史。
- 總監審查四階段：
  1. 對照原始需求逐項核對，不接受 worker 自行縮減的驗收條件。REVIEW 條件交給獨立審查（`docs/07`），PO 條件放上待決頁。
  2. 審證據：修改範圍、意外修改、build、測試是否足夠、回歸、未驗證項。沒有親自取得的證據要寫「依 worker 報告」。
  3. 判定：`PASS / PASS_WITH_WARNINGS / CONDITIONAL_PASS / PARTIAL / HOLD / BLOCKED / FAIL / NOT_RUN`。
  4. 下一步只選一個：`ACCEPT_AND_CLOSE / CONTINUE_SAME_WORKER / SWITCH_TO_OTHER_WORKER / REQUEST_INDEPENDENT_REVIEW / REQUEST_OWNER_AUTHORIZATION / STOP_AND_REPORT_BLOCKER`。
- 裁決格式（`templates/GATE_VERDICT.md`）：A 判定 → B 已證實成果 → C 問題 P0/P1/P2 → D 取捨 → E 下一張工單（落檔）→ F 停止狀態（預設 NO MERGE / NO PUSH / NO FINAL ACCEPTANCE）。
- 證據等級：`VERIFIED_LOCAL / VERIFIED_REMOTE / REPORTED / SUPPORTED / ESTIMATED / ASSUMPTION / UNKNOWN / NOT_TESTED / INVALID`。
- 狀態分開寫：工程、功能、成品、效能、穩定性、整合、PO 驗收，不用一個 PASS 蓋過其他。
- 跳過的測試不算 PASS；既有失敗維持原樣寫 `NO_NEW_REGRESSION`，不是 ALL PASS。
- 裁決的「自己查證的證據」（2.3.0）：A 節至少一行裁決者自己跑的 `- `<指令>` exit=<n> at=<HH:MM>`（`ran_line.py` 印），沒有就不能判 PASS 類；`gate_check.py --verdict` 檢查，嚴重度看 `director_work.json` 的 `verdict_self_check`（`warn` 預設 / `fail`；`docs/07` 第 6 節）。
- 交接時用 `RESUME_STATE.md`（`docs/06`）；原 worker 先停在安全狀態，接手者先核對 repo 和交接資料一致，不重做已通過的工作。
- TASK REPORT 可以加 `SESSION_ID:` 和 `RAN:`（一行一個實際跑過的指令，寫 exit 和時間）。總監用 `tools/report_vs_audit.py --report 報告 --log <動作紀錄>` 核對：報告說跑過的 selftest、Unity、Blender、雜湊檢查，動作紀錄裡有沒有、結果和時間對不對得上。它只核對有沒有跑，不代表跑的內容對。
- RAN 行和時間戳（2.2.5）：RAN 行用 `tools/ran_line.py` 產生（代跑指令或剛跑完補記），裁決表頭和 DIRECTOR_LOG 的時間用 `ran_line.py --stamp`，不手打。報告的 `WORKTREE:` 行照抄 `scope_check.py` 印的那一行（依 `git worktree list` 判斷隔離 worktree 或共用 checkout）。共用 checkout 裡用 `scope_check.py --shared` 只算這張工單自己的 commit。
- 安全閘門強度（3.0.0，D1，`tools/safety_gate.py`）：`director_work.json` 的 `strength` 決定 Standard / Strict 工單要過哪些閘門，Direct 不受影響。light 全關；standard（預設）只開 `tests_first`；strict 全開：`tests_first`、`plan_gate`、`spec_review_for_standard`、`stop_after_rounds` 1、`prefer_auto`。`tests_first`：工單寫 `TESTS_LOCKED`（見 `templates/WORK_ORDER.md` E 節；2.2.3 的一行寫法照樣讀），鎖住的測試檔變了就 FAIL；`--match --candidate` 從候選 commit 讀檔比對（取自 dshdw ds.7）。路徑可以有空白、可以加引號（取自 agy）。**worker 不能自己關掉開關**：`strength` 設成 light，或在 `safety` 把開關調得比強度鬆，都要 PO_PENDING 裡有一筆寫明這個開關、PO 已回覆的紀錄，否則 FAIL；值的型別不對、設定檔讀不了也 FAIL，不會往寬鬆的方向猜。調嚴不需要 PO。各開關的作用見 `tools/README.md` 的 safety_gate 一節。大小上限和保護測試（3.0.0 B4）有宣告才查，三種強度都一樣：工單的 `ORDER_LIMITS = files=<n> lines=<n> test_lines=<n>`、`TESTS_LOCKED`，或 `director_work.json` 的 `order_limits`、`protected_tests`；`scope_check.py` 判超過上限、保護的測試檔被改（只能在檔尾加），報告照抄它印的 `PROTECTED_CHANGED:` 行。
- 閘門順序（2.2.5，Standard / Strict）：先 DISPATCH、SPEC_REVIEW，再 PLAN_APPROVED，然後 worker 才開工（格式見 `templates/DIRECTOR_FILES.md` 的 DIRECTOR_LOG）。`gate_check.py --sequence 工單 --dispatch-log DIRECTOR_LOG.md --repo <repo>`：核准晚於 worker 的第一個 commit、沒有核准、沒有規格審查、審查和作者同一個 session，都 FAIL；缺 session id 是 WARN。
- 裁決之後鎖程式碼（2.2.5）：`gate_check.py --after-verdict` 預設 FAIL。裁決之後的 commit 只改文件（`DIRECTOR/`、`docs/`、`.md` / `.rst` / `.txt`）照樣放行；改到程式碼（SCOPE 內也算）要再審、寫指向新 commit 的裁決；裁決的 commit 已不在分支上（歷史被改寫）也 FAIL。導入舊專案時加 `--warn`。
- 最終驗收（2.2.5）：最終裁決前，lead 照規格的情境，從交付物唯一的公開入口（CLI 或可呼叫的函式）實際跑一次，證據放 `evidence/E2E/`，每份紀錄寫 `ENTRY_POINT:`。`gate_check.py --final <DIRECTOR 資料夾>` 找不到證據就 FAIL；3.0.0 起（硬底線）紀錄要寫出結束結果：至少一份有 `EXIT_CODE: 0` 或 `RESULT: PASS`，任何非零結束碼、Traceback、`RESULT: FAIL`（或 BLOCKED、PARTIAL、ERROR）、「N failed」都擋，`--warn` 也不能放行；DECISION_REGISTER 的 DD 沒有「驗收案例」印 WARN。3.0.0 起也查交付紀錄（硬底線，C2、C4）：`delivery.py record` 只在候選 commit 就是要交付的 HEAD、也是這張工單最新裁決的 `CANDIDATE_HEAD` 時寫 `evidence/DELIVERY.json`（一定要 `--order`；只有 `GOVERNANCE = Direct` 的工單不用裁決），記下每個交付檔的大小和 SHA-256；`check` 再比一次目前的 HEAD（或 `--delivered <要推的 SHA>`），紀錄之後又有 commit 就是 `HEAD_MOVED`；`delivery.py judge` 每個驗收條件、每個環境各記一筆，自動跑（auto）和手動 E2E（manual）分開記；沒有紀錄、沒寫工單、成品變了、哪個環境少判定、驗收表的類型讀不懂（`UNKNOWN_KIND`）或一列都沒有（`NO_CONDITIONS`）、E2E 紀錄沒寫 `CANDIDATE:`，`--final` 都是 FAIL，PO 條件只印 `PENDING_PO`。清單在 `templates/GATE_VERDICT.md` G 節。
- worker 輪數上限與交接（2.2.5）：worker 預設到 80 輪或 context 60% 就停（工單 `WORKER_LIMIT` 可改），寫 `HANDOFF.md`（`templates/HANDOFF.md`）回報 lead；lead 開新的 worker 接續，不讓原 worker 繼續長下去。lead 只讀 TASK REPORT 的摘要段（首行到 RESULT）和 HANDOFF.md，不讀 worker 的完整過程。
- 要看「哪個需求做到哪裡」時，用 `tools/trace_report.py` 從工單、報告和裁決產生追溯表（需求 → 工單 → AC → 證據 → 裁決），不另外人工維護。
  - 加 `--brief BRIEF.md` 時，每條 B 多一列三欄：有人負責／這版有驗證紀錄／你看過這個成品嗎。
  - `--director-log` 讀 PO 看過哪個成品，`--acceptance PO_ACCEPTANCE.json` 讀 PO 的驗收紀錄。
  - 2.2 起「這版有驗證紀錄」拆成四欄：worker 自述、證據有效、綁鎖定依據、總監重跑。四欄都齊才寫「有」；只有 worker 自述的寫「部分」，不會再顯示成已驗證。總監重跑過 `evidence_record.py verify --rerun` 後，把它印的 `LOG_LINE: EVIDENCE_RERUN …` 整行貼進 DIRECTOR_LOG。
  - 只給 `--decisions BRIEF.md` 時，初衷卡裡用清單列出的 DD 編號也算找得到；PO 編號再加 `--decisions DECISION_REGISTER.md`。
- PO 看過成品要留下看的是哪一版（2.1，shadow）：
  - 總監在 `DIRECTOR_LOG` 寫整行 `PO_PRODUCT_REVIEW <WO-ID> candidate=<commit> outcome=seen|changes|accepted ref=<訊息> [manifest=<64 位>] [brief=B-2:<指紋>]`。
  - 要正式綁定時，寫 `PO_ACCEPTANCE.json`（schema `po-acceptance-v1`：candidate_id、commit、entry、manifest_sha256、offered_message_ref；有回覆時再加 reply_ref 和 outcome）。用 `gate_check.py --po-acceptance 檔 [--candidate <40 位>]` 檢查，少綁一項就印 `~ UNBOUND_PO_REPLY`。
  - 2.2 起還要能核對成品本身：再寫 `entry_sha256` 和 `manifest`（manifest 檔的路徑），檔案放在驗收紀錄檔旁邊（或用 `--artifact-root` 指定）。檔不見、內容變了、一則回覆用在兩份成品，都算綁不到；沒寫這兩欄的舊紀錄顯示「成品待核對」。同一 commit 有多份成品時，報告寫 `CANDIDATE_ID:` 指定是哪一份。
  - 裁決可以選填 `ORDER_SHA256:` 和 `REPORT_SHA256:`。之後檔案被改，`--match` 會印 `~ VERDICT_RECORD`。
- 「領域正確」也分開寫（4.0.0）：工程、功能通過不代表領域上算得對。它的證據是 `docs/07` 第 5a 節的 DOMAIN_REVIEW，發版前 `gate_check.py --final` 檢查。TASK REPORT 和 ACCEPTANCE 表裡機器讀的數值寫單位（`200 ms`，不寫 `200`；結束碼和版本號除外）。

### 合併（5.0.0）

- 一個 repo 只有一個合併者：同一個主線只由一條總監線合併，是哪一條寫在 `DIRECTOR_STATE.md` 的 `MERGER:` 行（沒有這行時，`scope_check.py` 會印 `~ WARN MERGER`，只提醒，不改判定；5.0.0 KI-139）。其他總監線（別的變體、別的平台）只交分支，由合併者逐行審查後合併，不自己合進主線。
- 合併者換人要記進 `DECISION_REGISTER.md`；兩條線同時要合時，由合併者排先後。
- 為什麼：兩條總監線各自把一批改動合進同一個主線，另一條線事後才發現，只好整批重審。

### 發版（2.2.2）

- 用 `tools/release.py`：先 dry run，乾淨再加 `--execute`。它從 HEAD 讀 VERSION 和 CHANGELOG，工作樹有沒 commit 的改動就停並印下一步；遠端主線比本機新就停（落後），分岔要 `--merge` 另開 `release/<版本>`；selftest 和公開掃描（金鑰、私人 email、使用者路徑、私人檔案）過了、有 `DIRECTOR/evidence/DELIVERY.json` 時要發的 commit 就是交付驗過的那個（3.0.0），才 push 那個 SHA（遠端在驗證後動了就停）、打 annotated tag、建 GitHub Release（Latest），每步用 ls-remote／`gh release view` 驗。細節見 `tools/README.md`。
- 有 PR 和 CI 時照順序：PR → CI 全綠 → merge → 在 merge 後的主線 commit（例如 `git switch --detach origin/main`）跑 `release.py`，這時 push 是 SKIP，只打 tag 和建 Release。CI 沒全綠不發版。
- 有 CI 收據時（`delivery.ci_receipt`，5.0.0 C1C 裁定 2）順序固定：先推分支 → 等 CI 綠 → `delivery.py ci` 取收據 → 打 tag 和建 Release。收據要的是 CI 跑過的 commit，所以 tag 一定在收據之後；不用關掉 `ci_receipt` 來先發（那是繞過）。
- push、tag、Release 都要 PO 核准（`docs/08`）；release.py 不代替核准。
- 發版前每個要送出的 commit 都要有 `Co-Authored-By:` 或 `AI-Tool:` 尾行，人自己寫的寫 `AI-Tool: none`；release.py 會量必讀鏈和規則檔大小，超過就停（5.0.0 KI-128）。release.py 也會跑 `manual_step_scan.py`（規則包裡把技術操作丟給使用者的句子，只列出來，發版的人要讀，KI-040），以及 `rule_change.py changelog --since <上一版 tag>`（DW 自己的規則檔改了，這版 CHANGELOG 段要寫到它和一行「對齊初衷」，沒寫就停，KI-161）。發版完成時印兩行 `CHECK_AT`（24 小時、7 天後複查），寫進 DIRECTOR_LOG。
- 發版節奏（4.0.0，R-07，PO 決定 DW4）：工單 G 節寫 `RELEASE: milestone | hotfix | none`，沒寫就是 `none`，修改累積到里程碑才一起發。`hotfix` 只給 P0／P1 缺陷。發版會觸發 CI，發太多次會讓 CI 的時間和失敗一起疊上去。同一天第三次發版要在 `DIRECTOR_LOG.md` 寫理由：`release.py` 數當天的版本 tag，到上限（預設 2，`director_work.json` 的 `"release_cadence": {"per_day_warn": 2}`）印 `~ WARN RELEASE_CADENCE`。只有 `--execute` 會擋第 3 次發版：沒給 `--reason "<理由>"` 就停；dry run 不改遠端，只印 `STEP cadence: PLAN`，不擋。
- 會影響結果的設定改動也算一次發版（L-400-08）：改前改後跑同一組基準，記進 CHANGELOG；上線後 24 小時和 7 天各再比對一次，記在 `DIRECTOR_LOG.md`，變差就退回。

### 重資源排程（有總管時）

- 用到共用重資源的工作，先送 `TEST REQUEST`（`templates/TEST_REQUEST.md`），等 `GO`，結束送 `DONE <內容> <實際分鐘>`；超時 10 分鐘以上要說明原因和新 ETA。
- **GO 寫在排程看板檔，不用訊息發。** 看板只有總管能寫，一行一筆：`GO <完整名稱> <內容> <開始> <上限分鐘>`、`QUIET <時段> <原因>`、`HOLD <名稱> <原因>`。
- Worker 送出申請的**同一輪**，就在背景等看板（不花額度；或用 Monitor 等 GO），看到自己的 GO 才開始，並寫一行 ACK。收尾框不能取代等 GO（L-029）。看板讀寫用固定的小工具，名稱一律寫完整名稱，短名稱由工具換成全名。
- GO 後 N 分鐘內沒有 ACK，排程員直接找 worker 並告警；派工工具成功不等於對方確認。N 建議 3–5 分鐘；不准空等整段獨佔時段。
- 文件、git、打包、輕量 CPU 工作不用申請。
- 和某個狀態有關的限制，寫成事件條件（「QUIET-END 後」），不寫固定時間。宣告 QUIET-END 的人，同時掃過所有寫成時間的限制，通知受影響的工作線（L-024）。
- 會用到 GPU 或引擎的執行腳本不能有預設設定檔，沒給參數就拒跑；清 HOLD 的指令裡不放任何執行腳本（L-025）。
- 停機（QUIET、叫停）的對象是整條程序樹：由上往下，先停批次腳本（父 shell），再停子程序。停完依 CPU 用量列出所有程序，量一段時間內的 CPU 增量，確認沒有殘留，並回報已停的 PID；不能只比對程序名。下令的一方也獨立確認一次。工具：`proc_tree.py snapshot` 先記下整棵樹，`pause_ctl.py stop --snapshot` 照快照由上往下結束。PID 已被別的程序重用的不殺，列為 `REUSED`（5.0.0 KI-237）。
- 暫停令依工作內容下，不依工作線名稱（5.0.0）：寫明要停的是哪一類工作（例如「所有用 GPU 的渲染」「所有付費生成」），收令的一方依手上實際在做的事判斷，不因自己的名稱不在清單上就不停。範圍預設包含背景子代理、計時器、wait 和排程；逐線確認實際狀態，確認前不說「已暫停」（`docs/10` 第 163 條）。
- 長批次腳本每一步開跑前檢查暫停旗標（看板的 QUIET）；有暫停就自己停下。
- 收尾範本（2.3.0）：`templates/run_closing.py`。`run` 模式第一行就寫 ACK，跑完不論成敗在 `finally` 自己寫 DONE（含 exit code），不靠人記得；`go` 模式寫 GO 後等 5 分鐘，沒 ACK 先看有沒有 DONE / RESULT 檔（已經跑完就不吵），沒有才補通知一次，再沒有就印 `NO_ACK`。接到專案只改 `signal()` 和 `seen()` 兩個函式（寫看板、送訊息的方式）。
- 豁免要有期限和觸發條件（2.3.0）：`tools/waiver.py`。`add` 寫 `--until`（解除它的事件）和 `--watch`（那個事件會改到的檔，記內容雜湊），存在 WAIVERS.json，重開也讀得回來；檔案內容變了或 snooze 時間到才 `WAKE`，沒變就不吵醒人。沒寫 until 印 WARN。`block` 記錄卡在整合的分支，超過 N 小時（預設 8）印 `INTEGRATION_BLOCKED`，建議改成「在預設關閉的開關後面先合進去」，不要一直等。閒置監看每次跑 `waiver.py check --wake-only`。
- 工具：`tools/pause_ctl.py on|off|status` 管暫停旗標，worker 的 `hook_guard.py --pause-flag` 在每個工具呼叫前檢查它；停完用 `pause_ctl.py procs` 依 CPU 增量確認沒有殘留（見 `tools/README.md`）。

- 一個修正要放進好幾個版本時（6.0.0，KI-345、KI-350）：先跑 `series_check.py callers --since <上一版 tag> --repo 名稱=資料夾`，看誰在讀回傳格式變了的函式；再跑 `series_check.py tests` 讓每個版本先過自己的測試，才開始合。
- 改到使用者會裝到的內容就要有自己的版號（KI-368）：已安裝的專案只比版號，同一個版號的補丁它們收不到。`series_check.py version` 會列出沒換版號的補丁；臨時補丁也給下一個 PATCH 號，不要沿用原版號。
- 動到必讀文件，推送前跑 `python -I -X utf8 tools/selftest.py --docs`（一分鐘內，含必讀大小的餘量；KI-350、KI-362）。量餘量只用這一個指令。

### 常駐服務（5.0.0）

- 常駐服務（本機伺服器、監看程式、橋接程式）只經看門狗或系統排程啟動，不從代理的 shell 直接帶起：代理的程序結束時，從它帶起的服務會一起被收掉。
- 重啟前先確認閒置：沒有進行中的工作（有就排到工作結束後），使用者也沒有正在輸入回覆；要延後時先告訴使用者大約幾分鐘後重啟。
- 部署清單逐一列出每個要重啟的服務和它的健康檢查；部署跑完逐一核對，漏了哪個就印 WARN，不算部署成功。健康檢查的輸出不截斷：截掉的逾時訊息會被看成成功。
- 這幾項目前寫在文件，由部署的人照做；程式化檢查排在之後的版本。

### 測試預算

- 每個 TEST REQUEST 寫三件事：**目的**（回答哪個決定）、**最小範圍**（為什麼不能更小）、**上限分鐘**。缺一項退回。
- 磁碟和時長也要填（`templates/TEST_REQUEST.md`）：build 資料夾、擷取 `組數 × 每組張數 × 單張大小`、Library 和暫存的餘量，總寫入量要涵蓋這三項（L-030）；單位一律 GiB，以排程員實測的餘量為準（L-031）；時長 = 組數 × 單組實測時間（含逾時），不用理想值（L-033）。排程員用 `tools/gate_check.py --test-request 申請檔` 檢查，沒過就退件、不發 GO。
- 第 0 級的做法寫在 `templates/CPU_REPRO.md`（2.3.0）：明列要編譯的檔、印出實際跑的組件路徑和雜湊（`hash_check.py show`）、用內容雜湊判斷 build 新不新（`hash_check.py fresh`，不看檔案時間）、雜湊比對少一個案例就是 FAIL（`hash_check.py compare`）、開關在第一個 frame 印 `flag X read = 值`（`flag_check.py`，缺行就停、不判定）、模擬和 patch 讀同一個設定且重現上次實測（`sim_check.py`）。
- 送 TR 之前跑 `tools/pre_tr.py --config pre_tr.json --git-diff <base>`（2.3.0，範例 `templates/pre_tr.json`）：依改到的檔案判斷缺陷類別，每個類別的 CPU 檢查都要過；改到的類別沒有檢查也擋下。
- 預設上限：功能測試 30 分鐘、效能量測 20 分鐘；超過 60 分鐘要總監核准。超過上限 10 分鐘就先停下回報。
- 分級：
  - **第 0 級，每次修改後必做，不佔重資源**：離線編譯、CPU 上的單元測試、雜湊、數值檢查、量測腳本。能在這級發現的錯，不准拖到下一級。
  - **第 1 級，批次功能測試，預設**：同一 gate 裡互相獨立的修改累積起來一次驗。每項修改做成**開關**（命令列參數或設定值），同一個 build 跑出每一項的開 / 關對照。
  - **第 2 級，單項測試，例外，要寫理由**：P0 阻擋、PO 正在等、下一步依賴這個結果、修改互相耦合分不開、驗證單一根因假設。
- 不准的測試：程式沒變就重跑已通過的測試；為了「看起來完整」跑整個矩陣；gate 收尾以外的全量回歸；在成品 gate 之前跑效能量測。
- 統計型測試先算樣本數：失敗率約 10–20% 時，用 0/N 證明修好，N≈25–40 就夠（0.88^25 ≈ 5%），同時段跑對照組證明當時確實會重現。
- 一批之中某項失敗，其他項結果照記，不因一項失敗重跑全部：修好後只重跑失敗的和受這次修改影響的；完整的一次留到整批做完（6.0.0，KI-370）。
- 輸出寫到 PO 指定的輸出位置，不寫進 repo；截圖預設 JPG，只有要做像素比對的近景才用 PNG。

## 為什麼

- 工單落檔，任何 session 中斷後都能重讀；訊息會被洗掉，也會讓每個收件者多一次完整上下文的成本。
- 四階段審查擋住最常見的問題：worker 偷偷縮小驗收範圍、把「跑過」說成「通過」。驗收條件只有總監能改，worker 改了就等於自己批准自己的交件。
- v0.10 以前，工單的驗收表同時放結果欄：worker 要填結果就得改工單，規格有沒有被動也就查不出來。所以規格留在工單，結果放報告，再用 `--match` 逐條對照。
- 原專案一段展示影片的工程數字全部正確，角色卻朝反方向動作：審查只看了被問到的部位，看的角度也由作者自己挑。所以要用眼睛看的條件，開工前就寫明誰看、怎麼看，實作者不能自己判過。
- 規格審查會花額度，但 2.2.5 起 Strict 和 Standard 都必做（Direct 不做，見上面「規格審查」一條）；每次記下花費和抓到的問題，要不要降回選用由 PO 看這些數字決定（2.4.0 更正：這裡原本寫「只在 Strict 必做」，和上面矛盾）。
- 狀態分開寫，是因為一個面向 PASS 常被拿來蓋過其他面向沒驗。
- 規則只寫在文件裡，靠模型自律就會漏；寫成小程式才每次都擋得住，也不花額度。報告裡的「沒超出範圍」「測試通過」是自述，要能重跑才算證據。
- GO 用檔案發：系統可能限制一個 session 在使用者兩次發言之間自動發出的跨 session 訊息數量（原專案約 10 則就被暫停），排程員最先撞到。看板檔沒有這個限制，背景等待也不花額度。原專案曾因看板寫短名、監看等全名，獨佔時段空轉近半小時。
- 改一個測一個太慢；全部批次又分不出是哪一項造成的。開關讓一次 build 同時得到效率和可歸因的對照。
- 測試本身花時間、花資源、花額度。每個測試都要回答一個問題，否則不跑。
