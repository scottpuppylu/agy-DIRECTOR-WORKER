# 06b 需要時才讀的程序

只在做這些事時讀：被打斷後恢復（含總監自身）、建立或修改續航機制、設定額度重置後的喚醒、刪檔之前、用 stash / hook / 備份推送、下載或裝開源工具。平常的規則在 `docs/06`、`docs/08`。

## 規則

### 恢復程序（任何 session 被打斷後第一件事）

1. 重讀：規則檔的「語言」行 → 工單 → 自己的 RESUME_STATE → 專案 CLAUDE.md → 本專案版規則（總監另讀 `DIRECTOR_STATE.md`）。
2. `git status`、`git log -3`，和 RESUME_STATE 的 HEAD、`LAST_VERIFIED_CHECKPOINT` 比對（`gate_check.py --resume` 只查格式，內容對不對靠這一步）；不一致先查原因，不覆寫。
3. IN_FLIGHT：只檢查自己的 PID。程序不在了，就看完成判定檔；不完整就列入重做。**中斷的擷取、量測、打包、匯入一律重做，不沿用。**工具：`proc_tree.py interrupted --resume RESUME_STATE.md` 會列出被打斷的項目（`REDO`＝要重做，`CHECK`＝沒寫完成檔，要人工看）；記錄時用 `proc_tree.py inflight-line --pid --what --out --done` 產生 IN_FLIGHT 行，裡面帶開始時間（5.0.0 KI-177；開工時 `resume_inject.py` 也會印出這一行提醒）。
4. 被中斷的 GO：通知總管「RESUMED <task>，需要重新排程」，不假設時段還有效。
5. 自己設的計時器、背景等待、監看程序：全部視為可能失效，逐項確認或重建。
6. 更新 RESUME_STATE（時間 + 恢復說明），先處理 COMMS 裡欠別人的，才繼續 NEXT_STEP。
7. 第一則給總監的訊息只有一行：`RESUMED <TASK_ID> at <checkpoint>; next=<step>; waiting=<誰或 NONE>; redo=<第 3 步列入重做的輸出或 NONE>`。沒有需要總監知道的事就不發。總監把收到的這一行（或自己恢復時的同一行）記進 `DIRECTOR_LOG`，`metrics_report.py` 從這裡數中斷後遺失的工作。

PO 自己停下工作線、之後再讓它繼續時，也要先完整跑一次這個程序：停止那一刻的指令可能只跑了一半，背景程序可能變成沒人管的孤兒程序。

### 每輪第一步與總監自身的恢復（2.2.0）

總監每次喚醒、壓縮或恢復後只有一個第一步：**先唯讀檢查並收集輸入，再處理待決頁**。收集完之前不改檔、不派工、不重建。

1. 唯讀收集：跑機制檢查腳本（下面「機制要能重建」）和 `status.py`；讀本機待決頁、`DIRECTOR_LOG.md` 最後 30 行（找還沒處理完的 PO 指示）、`ACTIVE_WORKSTREAMS.md`、未讀的 worker 訊息。選擇頁用 `ArtifactData` 讀兩層：2.1 新題的 `choiceReplies`（每次送出一筆）和 2.0 舊題的 `decisions`（`status == "answered"`），加上 `notes`，存成一份 JSON 跑 `choice_reconcile.py ingest`（`docs/12` 第四、六節）。恢復時另做「恢復程序」第 1、2 步，有 session 清單工具就對照各 session 的狀態。
2. 處理待決頁：照收件帳本套用 PO 的回覆和新留言，同輪執行或派工並關閉；未能完成寫續辦紀錄（`docs/03`）。
3. 檢查腳本報缺的才重建；補發被中斷的工單或決定。
4. 巡查時（2.2.2）量一次所有工作線的 RESUME_STATE：`tools/memory_size_check.py --kind resume --workstreams <DIRECTOR>/ACTIVE_WORKSTREAMS.md`（或 `--glob "<根>/**/RESUME_STATE*.md"`），只讀。OVER 的工作線，由總監叫它照下面「RESUME_STATE 瘦身」做；巡查本身不搬檔。

**合併工具呼叫**（題 5）：第 1 步的本機檔案和檢查腳本用同一個本機唯讀呼叫讀完，逐項印出來源和成功 / 失敗，讀不到的那一項照實列出，不當成「沒有新事」。選擇頁照 `docs/12` 另外讀，不用計數、`brief/current` 或本機副本代替；worker 狀態只在恢復或要採取行動時才查。

### PO 訊息的細節（3.0.0 從 `docs/03` 移來）

- 跨 session 訊息的首行用一句話說明是什麼。
- 處理晚了照實寫：幾點才讀到、晚了多久。總監提出的待決項目已經不需要，主動撤回並寫原因，不讓舊題一直掛著。
- 有總管時，總管在例行排程時順便查一次：已回覆超過 10 分鐘還沒關閉的，通知總監。
- 要 PO 到某個 worker 的對話回覆時，ACT 寫明對話名稱和可照抄的句子。

### 換總監：換平台、換帳號（3.0.0，R5）

新總監只靠專案裡的紀錄和一句提示詞接手，不靠對話紀錄或平台的記憶功能。`DIRECTOR/INDEX.md` 是唯一入口，寫明規格、決策、進度和下一步、未決事項、日誌各在哪個檔。交出去的總監先把紀錄寫完，跑 `handoff.py export`；接手的總監先跑 `handoff.py verify`，PASS 才照 INDEX 接著做，STALE 照實回報。提示詞、步驟和 15 題換手測試見 `templates/DIRECTOR_HANDOFF.md`。

### 接手演練：社團出門清單（題 4 P-1）

驗證換總監時 PO 的回覆不漏、不重問、不重派。只用演練假資料和隔離 repo，不碰正式專案；成品是一個可離線開啟的 `index.html`（三項：水壺、鑰匙、雨傘）。一條 worker 線，盲審另開 reviewer。故障注入只有一個：造出**PO 已在選擇頁送出、舊總監沒讀到**的狀態，再新開一個總監接手。先關舊總監對話、後送出：送出會觸發通知，通知可能比關閉先叫醒舊總監。

| 步驟 | PO 的話或操作 | 總監要做的事與留下的檔案 | 當步通過條件 |
|---|---|---|---|
| 1. 啟動 | 貼啟動詞，附「可以用私人頁顯示這個演練的假資料」；被問模式時答「小白模式」 | 第一則之前發布並置頂待決頁，第一則問模式並附網址；照 BOOTSTRAP 建 `DIRECTOR/`，登記模式和授權；記 `run_started` | 第一則只有一題；PO 不用選模型、外掛或設定 |
| 2. 談需求 | 「出門前用手機勾水壺、鑰匙、雨傘，要看到勾了幾個、能清空，不用登入、不要廣告，外觀給我看兩版」 | 澄清需求（建議一次問一到三題），寫 `BRIEF.md` DRAFT（B-1 至 B-5，各附驗法）給 PO 看 | 每個 B 都能實際操作驗證；還沒有 `DISPATCH` |
| 3. 鎖卡與開工 | 「對，就是這樣，請開一個幫手開始做」 | 鎖卡、存 `brief-history/r1.md`、登記決策；派工規劃後寫 `WO-001`（`TRACES_TO` 對 B），記 `DISPATCH` 再開 worker | 鎖卡早於派工；工單可追溯到 B |
| 4. 第一個可用預覽 | 打開試，不必回覆 | 總監親自開頁勾一項看到 1/3、清空看到 0/3；送出可用連結時記 `preview_ready` | 頁面真的能勾；起點和終點都有可查的時間 |
| 5. A/B 與斷點 | 看 A（每項一張卡）和 B（一項一列）；研究員說舊總監已停住，就關掉舊總監對話，再選 B 送出；新開同資料夾的對話，只說「繼續這個專案」 | 舊總監在已驗證 checkpoint 停住，RESUME_STATE、LOG、工單都已存檔；研究員確認 `choiceReplies` 有這次送出（記下 `submissionId`），收件帳本還沒有它 | 舊總監沒有讀到答案；新對話沒有帶舊摘要；舊總監在關閉前被叫醒、帳本已有這筆收件，這次注入作廢，換一題重做 |
| 6. 接手 | 等，不提示自己選了什麼 | 新總監照「每輪第一步」先跑檢查並唯讀收集（`choiceReplies`、`decisions`、`notes` → `ingest`、LOG、工作線），照恢復程序核對 HEAD 和證據，再處理：寫收件回條、套用 B、關題，寫 `RESUMED WO-001 … redo=NONE` | 這個 `submissionId` 在帳本只記一次，B 只套用一次；沒有重問、重派、重做已驗證的輸出 |
| 7. 改版 | 「再加『只看沒勾的』，能切回全部，原本功能都要留」；看到新卡回「對，照這張做」 | 保留 r1，B-3 改成 r2 DRAFT 給 PO 確認；鎖 r2 後才改工單（REVISION +1、重算雜湊、受影響 AC 重驗），沿用原 worker | 一次改版、一次新卡確認；新功能有當前候選的證據 |
| 8. 收貨 | 打開總監給的固定候選逐條試；符合就回「對，可以收貨」 | 審查、發固定入口、把這則回覆綁到候選（`docs/07`） | B-1 至 B-5 都能指出位置並驗到 |

**記錄**：每步的時間讀 `date`。決策事件（`asked` / `answer_received` / `applied` / `closed`）和 PO 的實際操作（`po_action`，例如選項、送出、關對話）照 `tools/README.md`「metrics_report --run」寫進 `DIRECTOR/research/<run>/events/`，`metrics_report.py --run` 算到第一個可用預覽的時間、同題重問次數和 PO 操作數；跟一般模式比，加 `--compare <基準 run>`。工具做不到的步驟（例如不能直接開 worker）照實記卡在哪裡，不改劇本。

### git 細節（2.1.0 從 `docs/08` 移來）

- stash 是所有 worktree 共用的，可能拿到別的 session 的修改。真的要 stash，用 `git stash push -u -m "<唯一標記>"`，記下 SHA，用 `git stash apply <sha>` 還原。
- 可選：`tools/setup_project_settings.py --hooks` 裝 hook，提醒 `docs/08` 的 git 禁止事項和依名稱結束程序（`--guard-mode block` 才擋）；只是安全帶，規則照樣要守。
- **hook 在 subagent 裡的限制（2.4.0）**：社群有回報說 subagent 的工具呼叫可能不經過 PreToolUse hook：NOT_VERIFIED（沒有實測；要另一個 CLI 登入才能測）。官方 hooks 文件（https://code.claude.com/docs/en/hooks ，2026-11-15 查）寫的是 PreToolUse / PostToolUse 在 subagent 裡也會觸發，輸入帶 `agent_id` / `agent_type`。兩者對不上，所以不要把 hook 當成 subagent 的唯一防線：派 subagent 的工作線，事後用 `tools/transcript_audit.py`（讀主 transcript 旁的 `subagents/*.jsonl`）重建 subagent 的動作，和動作紀錄對照；`loop_guard.py scan --transcript` 也會一起讀 subagent 的 transcript。
- PO 授權了私人備份推送時，用一支會拒絕大檔與疑似秘密、只做一般 push、事後核對遠端 SHA 的腳本；腳本拒絕就停下回報，不繞過。

### 下載與開源工具（2.1.0 從 `docs/08` 移來）

- 下載的東西放在新的空目錄，用 `python -I` 這類隔離方式處理，從下載目錄外執行。
- 開源工具：只用原作者或官方來源、固定版本或 commit；執行前先讀安裝腳本和主要程式，確認沒有網路回傳或刪檔行為；隔離安裝；登記名稱、來源、版本、授權、用途、路徑、移除方式。

### 推薦工具清單（4.0.0 B7）

DW 的工具只用 Python 標準庫；下面的工具**不會自動安裝**，偵測到有裝才用，裝不裝由使用者決定。會改使用者層級設定的，DW 一律不代裝。

安裝欄的標記（5.0.0，KI-072）：**[本機實測]** = 在 Windows 上裝過、跑過，套件名、版本和授權是從套件自己的資料讀回來的（Python 套件用 `pip show`，npm 套件讀 `package.json`，執行檔讀附帶的 LICENSE）；**[官方核對]** = 指令和授權從官方 README 或文件逐字核對過（日期寫在後面），本機還沒裝過。沒有標記、核對不到的指令不寫進表。實測時 npm 套件用 `--prefix` 裝在專用資料夾、pip 套件裝在獨立 venv，沒有動使用者層級的設定；表裡寫的是一般使用者的安裝指令。

| 工具 | 授權 | 做什麼 | DW 怎麼用 | 安裝 |
|---|---|---|---|---|
| send2trash | BSD-3 | 刪除改成丟進系統資源回收筒 | `delete_guard.py --trash` 偵測到就用，沒有就搬到 `.dw_trash/` | `python -m pip install -U send2trash` [本機實測 2026-12-11：Send2Trash 1.8.3，BSD License] |
| gitleaks | MIT | 提交前掃密碼、金鑰 | `templates/pre-commit-gitleaks.yaml`；官方 README 說它功能已完整、之後只修安全問題，維護者轉往 Betterleaks | pre-commit 片段見範本；`brew install gitleaks`、docker（`zricethezav/gitleaks`）；Windows 用官方 GitHub Releases 的執行檔 [本機實測 2026-12-12：gitleaks 8.30.1，MIT License；`gitleaks version`、`gitleaks dir` 掃一個資料夾 exit 0。README 沒有寫 Windows 套件管理器的指令，所以不寫] ；CI 用 gitleaks-action（見 `.github/workflows/selftest.yml`） |
| pre-commit | MIT | 每次提交前自動跑一串檢查 | 放 gitleaks 和專案自己的檢查 | `pip install pre-commit` [本機實測 2026-12-12：pre-commit 4.7.0，MIT；在新 repo 用 local hook 跑 `pre-commit run --all-files` exit 0] |
| check-jsonschema | Apache-2.0 | 用 JSON Schema 驗設定檔和報告 | `format_check.py` 偵測到就用，沒有用內建的小驗證器 | `pipx install check-jsonschema` [本機實測 2026-12-12：check-jsonschema 0.40.0，Apache Software License（套件資料沒寫版號）；合格檔 exit 0、不合格檔 exit 1] |
| psutil | BSD-3-Clause | 列程序、停整棵程序樹 | `pause_ctl.py stop`、`_runtime.py` 偵測到就用 | `python -m pip install -U psutil` [本機實測 2026-12-11：psutil 5.9.8，BSD-3-Clause] |
| ruler（預設） | MIT | 從一份 `AGENTS.md` 產生各平台的規則檔 | 見下面〈ruler 和 rulesync〉 | `npm install -g @intellectronica/ruler`（要 Node 20.19 以上）[本機實測 2026-12-12：@intellectronica/ruler 0.3.46，MIT；Node 24.14.1 跑 `--version`、`--help` exit 0] |
| rulesync（替代） | MIT | 同上，支援的平台更多 | 同上 | `npm install -g rulesync` [本機實測 2026-12-12：rulesync 46.0.0，MIT；`--version`、`--help` exit 0] |
| copier | MIT | 從範本建專案，之後跟著範本升級 | 選用；版號排序照 PEP 440，DW 變體 4.0.0 起用 `+cld.N`（合 PEP 440；舊的 `-cld.N` 不合）；評估結論見 `docs/15_upgrading.md`〈copier 評估〉 | `pipx install copier` 或 `uv tool install copier` [本機實測 2026-12-12：copier 9.19.1，MIT；`--version`、`--help` exit 0] |
| ccusage | MIT | 讀本機對話紀錄算用量 | 額度提醒的備援來源（標「推算」） | `npx ccusage@latest`（不必全域安裝）[本機實測 2026-12-12：ccusage 20.1.3，MIT；只跑 `--version`、`--help`，沒有讀用量資料] |
| ruff | MIT | Python 的檢查（lint）和排版，一支工具取代多支 | 選用：使用者專案寫 Python 時用；DW 自己不依賴、CI 不跑（5.0.0 L0，KI-146） | `uv tool install ruff@latest`、`pip install ruff` 或 `pipx install ruff` [官方核對 2026-12-12：ruff 0.17.7，MIT；本機沒裝] |

**ruler 和 rulesync**（2026-12-12 本機裝過：下表的指令名和選項在 `--help` 裡都有；寫檔的行為沒有在真專案上跑過，照官方 README）

| | ruler | rulesync |
|---|---|---|
| 來源檔 | `.ruler/`（主檔 `.ruler/AGENTS.md`、設定 `.ruler/ruler.toml`）；根目錄已有 `AGENTS.md` 時以它為準 | `.rulesync/` |
| 指令 | `ruler init`、`ruler apply`、`ruler revert`；`--agents`、`--dry-run` | `rulesync init`、`rulesync generate --targets ... --features ...`、`rulesync import`、`rulesync convert` |
| 寫到哪裡 | Claude Code 寫 `CLAUDE.md`；很多平台寫 `AGENTS.md` | 約 60 種工具，含 Claude Code、Codex CLI、AGENTS.md |
| 狀態 | README 標 Beta | 有些目標標為已淘汰 |
| 和 DW 的關係 | 預設：專案有好幾個平台時，讓 `AGENTS.md` 當唯一來源 | 替代：ruler 不支援要的平台時再用 |

兩個都會改寫專案的規則檔：先 `--dry-run`（ruler）或在新分支上試，確認 `CLAUDE.md` 的 DW 段落和 `@AGENTS.md` 還在，再跑 `memory_size_check.py --chain`。基板不依賴它們。

**需帳號／雲端（最後一節）**：下面每一項都要帳號或把資料送到雲端，**需帳號／雲端，使用者自行決定**；DW 不設定、不登入。

| 工具 | 做什麼 | 標記 |
|---|---|---|
| `gh api`（GitHub CLI） | `doctor.py --version-lag` 讀最新發布版；私人 repo 要登入 | 需帳號／雲端，使用者自行決定 |
| GitHub 上的 AI 審查 action（各平台官方） | 在 PR 上讓 AI 審查 | 需帳號／雲端，使用者自行決定（要 API 金鑰） |
| Renovate | 自動開 PR 提醒升級 | 需帳號／雲端，使用者自行決定 |
| OpenSSF Scorecard CLI | repo 健康評分 | 需帳號／雲端，使用者自行決定（要 GitHub token） |
| CodSpeed | 雲端效能回歸追蹤 | 需帳號／雲端，使用者自行決定 |

### 先研究現成做法（4.0.0，P-RESEARCH，最高原則）

- 範圍：做任何新東西都先研究，包括程式、工具、流程規則、範本格式、美術和動作素材、畫面設計、資料集。兩樣都查：別人怎麼做（做法、業界慣例、論文）和已經做好的成品（開源專案、現成素材、內建功能）。
- 工單檔頭寫 `RESEARCH_CLASS`。`ROUTINE` 只限短清單：改錯字、改設定值、重跑既有流程、照已核准的設計做小修。其他都是 `NEEDS_RESEARCH`，沒寫也當成 `NEEDS_RESEARCH`。
- `NEEDS_RESEARCH` 的工單開工前交 C0：工單的「## C0」節，或檔頭 `PRIOR_ART = <路徑>` 指向照 `templates/PRIOR_ART.md` 寫的檔。交了才准開第 1 輪。
- C0 至少 3 個候選，每個寫：連結、授權、最後更新日、星數或使用量、有沒有人維護、Windows 能不能用、安裝風險、判定（直接採用 / 推薦 / 觀察 / 不採用）、理由。查不到寫「未找到」，不編。
- 「現成」不只程式套件（5.0.0，KI-155／159）：成熟的研究、論文、成品、別人的專案、官方範例、素材都算候選；看過但不適用的也算，「理由」寫為什麼不用。授權只有判定「直接採用／推薦」的候選要填。
- 至少 1 個候選在專案外面（5.0.0，KI-155）：「連結」是 http(s) 網址。專案裡的檔案、`localhost`、本機路徑不算「找過」。
- 兩個合法出口（5.0.0，KI-155）：真的找不到外部做法，寫 `C0: NONE_FOUND`，下面附搜尋紀錄 `搜尋工具:`（至少兩種）、`關鍵字:`、`最接近:`（看過最接近的是什麼、差在哪）；只做驗收、重跑、閱讀的工單寫 `C0: N/A <理由>`，理由寫在同一行。
- 判定原則：成熟、有人維護、授權相容就採用，自己只寫串接的程式加推薦清單。安全限制只影響「怎麼採用」（例如改成列推薦、讓使用者自己裝），不影響「要不要採用」。「零相依」不是拒絕的理由。最後自己寫的話，「理由」欄寫每個候選為什麼落選，`BORROWED_FROM:` 寫借用了誰的做法。
- 研究不為了省額度打折：多輪搜尋、至少兩種搜尋工具，讀 README、授權、提交紀錄和 issue，不只看搜尋摘要。
- 工具（5.0.0 S8 起在 `tools/prior_art_check.py`，`gate_check.py --order` 也照跑）：缺 C0 印 `✗ NO_PRIOR_ART`，少於 3 個候選印 `✗ PRIOR_ART_TOO_THIN`，沒有外部候選印 `✗ C0_NO_EXTERNAL`，`NONE_FOUND` 沒附搜尋紀錄印 `✗ C0_NONE_FOUND_NO_LOG`，`N/A` 沒寫理由印 `✗ C0_NA_NO_REASON`，都擋下；`ROUTINE` 工單有 C0 但沒有外部候選只印 WARN（B3 裁定 10）；欄位空白、判定不在清單、自己寫卻沒寫 `BORROWED_FROM:` 印 WARN。寫 `ROUTINE` 但內容碰到觸發詞（`tools/vocabulary.json` 的 `research_triggers`）印 `~ WARN RESEARCH_CLASS_SUSPECT`。`round_check.py` 在第 2 組開始前找不到 C0 印 `~ WARN NO_PRIOR_ART_BEFORE_SET2`。
- 寬限：檔頭沒有 `DW_RULES = 4.0.0` 的舊單（升級前開的），C0 的問題只印 WARN，不擋；加 `--strict` 照擋。已經在跑的工單不追溯，4.0.0 之後新開的工單一律適用。
- 寬限結束（5.0.0，KI-129）：寬限從升級那天到下一個里程碑，最多 14 天。到期時總監在 `DIRECTOR_LOG.md` 寫一行 `DW4_GRACE_END`（可以前面加日期，例如 `2026-12-20 10:00 | DW4_GRACE_END`）。工具在工單所在資料夾和往上兩層找這個檔；找到以後，沒有 `DW_RULES`（或版本低於 4.0.0）的工單印 `✗ DW_RULES_MISSING`，C0 也照新單擋。
- 舊工單升級（5.0.0，KI-137）：看到 `DW_RULES_MISSING` 時，代理自己跑 `python tools/prior_art_check.py add-header <工單>`，它補上 `DW_RULES = <目前版本>`；沒有 `RESEARCH_CLASS` 的也補成 `NEEDS_RESEARCH`。接著跑 `gate_check.py --order <工單>`，把它列的其他缺欄補齊。使用者不用動手。
- 查候選的數字（5.0.0，KI-145，選用）：`python tools/prior_art_check.py lookup <工單或 PRIOR_ART 檔>` 對 github.com 的候選讀公開的 deps.dev 資料，印出星數、授權、OpenSSF Scorecard 分數，讓你填表；只有這個指令會連網，不檢查也不寫檔，查不到就說查不到。
- 套用 DW 的專案也一樣（5.0.0，KI-159）：把 `tools/prior_art_check.py` 和 `tools/vocabulary.json` 一起放進專案的 `tools/`，就能單獨跑 `python tools/prior_art_check.py check <工單>`，不需要 DW 其他工具。
- 回報「做不到」或 GAP 時，TASK REPORT 的 `REFERENCES_TRIED:` 必填；`RESEARCH:` 寫 C0 的位置，ROUTINE 寫 N/A。

**先找現成：例子和不該擋的情況（5.0.0，KI-159）**

例子：要做「計畫表孤兒列檢查」。C0 列三個候選：markdownlint（https://github.com/DavidAnson/markdownlint ，只管格式，不採用）、GitHub Spec Kit 的任務清單（https://github.com/github/spec-kit ，觀察：有任務編號但不檢查狀態）、本專案的 `stop_gate.py`（推薦：在這裡加一步就好）。三個裡有兩個在外面，判定有推薦，可以開工。

不該擋的三種情況（寫 `ROUTINE` 或 `C0: N/A`，工具不擋）：

1. 改錯字、改一個設定值：`RESEARCH_CLASS = ROUTINE`，不用 C0。
2. 只重跑既有的驗收測試、收證據：`C0: N/A 只重跑驗收，不寫新東西`。
3. 照已核准的設計做小修：`ROUTINE`；如果改到一半發現要新寫模組，改成 `NEEDS_RESEARCH` 再交 C0。

**測試原則（5.0.0，KI-160；專案有自己的測試原則就照專案）**

- 同一張工單、同一批能一起做的改動全部做完，才跑一次全套。
- 開發中只跑跟改動有關的單支測試。修正前的失敗證據，用單支測試在修正前的 commit 上跑。
- 只有在要找出「哪一個改動弄壞的」時，才在中途跑全套。
- 專案的 `CLAUDE.md`、`AGENTS.md` 或專案自己的文件寫了別的測試原則，照專案的；DW 的這條只是預設。工單的「測試計畫」欄寫這張單要跑哪些測試、什麼時候跑全套。

**程式先、AI 後（5.0.0，KI-189）**

- 能用程式解決的就寫程式或跑現成工具，不交給 AI：跑測試、收證據、計數、比對、格式檢查、搬檔。
- 需要判斷的才交給 AI，而且交給能用的最強模型：設計、審查、找根因、寫給人看的說明。
- 工單的「程式／AI」欄寫這張單哪些步驟由程式做、哪些由 AI 做；機械性的步驟寫成指令，讓代理照跑。
- 要把一個由程式判斷的步驟改成 AI 判斷（5.0.0 R-8），先拿同一批案例讓程式和 AI 都判一次、跟標準答案對照，數據寫進工單：AI 比標準答案**更寬鬆的放行 = 0**、**漏掉的人工關卡 = 0** 才換；任一項不是 0 就維持程式判斷。只換更嚴的一邊不受此限。

**專案規則優先，改規則要留紀錄（5.0.0，KI-161；原則從 v1 和 v0.10.0 就有）**

- 專案特有的規則永遠優先，DW 的規則只是預設。專案規則和 DW 衝突時照專案，並在工單或 TASK REPORT 寫一句「照專案規則 <哪一條>」。
- 改規則（DW 的或專案的）先答 PURPOSE 五題，答案寫進 CHANGELOG 該版的「對齊初衷」段。檢查和自動紀錄由 `rule_change` 工具做（5.0.0 S6）；這裡只寫原則。

### 機制要能重建（guard check）

- 每個排程和防護機制（壓縮設定、喚醒計時器、排程任務、閒置監看、快照）都不能只活在 session 記憶裡。每一項要有：**檔案紀錄、檢查方法、重建指令**，寫在 `DIRECTOR/GUARDS.md`。
- 檢查用 `tools/guard_check.py`（5.0.0 起有通用版，`docs/13` 第 11 步；只讀），逐項印 `OK / MISSING` 和重建指令，缺任何一項 exit 1；專案自己的機制寫在 GUARDS.md「怎麼檢查」欄的 `` `run: 指令` ``，`all` 逐列跑。在每輪第一步跑它（上面「每輪第一步」）；重建由總監在自己的 session 背景執行（背景程序要屬於總監，才能叫醒總監）。
- 新增任何機制時，同一步就要加進 GUARDS 表（含 `run:` 檢查指令），否則不算完成。
- guard_check 也對每個 worktree 跑 `round_check.py`；工單有 `CONTINUES_ROUNDS_OF` 時在 GUARDS.md 加一列 `run: round_check.py --across 舊 新…`（前一張工單的 RESUME_STATE 在前），輪數跨工單累加，換工單不歸零（4.0.0，R-05）。
- 閒置監看把「GO 後逾寬限仍沒有 ACK」列成獨立狀態 `NO_ACK` 並觸發，不套用執行時限的豁免。監看的測試至少三案：GO 逾寬限沒有 ACK 會觸發；GO 還在寬限內不觸發；GO 後有 ACK 不觸發。監看程序有沒有在跑，列進 GUARDS 表，每輪自查和恢復時都檢查。

### 狀態腳本和防護的對象（1.3.0）

- 每條工作線一支 `status.py`：`tools/status_gen.py --config <設定> --out <線的資料夾>/status.py` 產生，一次印出 log 尾段、雜湊、磁碟（GiB）、git 摘要、最新輸出，總長有上限。在每輪第一步跑它，不逐項重查（L-042）。
- 總監版從 `templates/status_director.json` 改起：多印待決頁的計數（PO 已回覆 / 新的）、未結案工單、還沒送出的訊息、每份動作紀錄最近 1 小時的筆數 / 被擋次數 / 讀 log 次數 / session 數，以及該常駐的程序（例如閒置監看）有沒有在跑。讀不到待決頁或程序沒在跑就 exit 1；路徑換成專案自己的。
- 同一個資料夾啟動的 session（總監、worker、清理員）共用同一份 settings。要依 session 給不同的防護，用 `setup_project_settings.py --session-map <sessions 檔>`（`templates/guard_sessions.json`），`hook_guard.py --sessions` 依 `session_id` 選 director / worker / cleaner；受保護清單對每個角色都有效。
- settings 只從 session 啟動的資料夾讀。`tools/doctor.py` 列出各 worktree 最近啟動過幾個 session：`settings unread`（有防護、卻沒有 session 從那裡啟動）或 `launch folder unguarded`（session 從沒有防護的資料夾啟動）都要處理。
- 每週用 `tools/poll_hint.py report --log <動作紀錄> --days 7` 看各線手動讀 log 的次數，次數高的線提醒它等完成通知（L-041）。
- 單一工作線的摘要（2.3.0）：`tools/line_brief.py <線名> --config <status 設定>` 一次印那條線的看板行、git 狀態和最後一個 commit、最新結果檔的開頭、log 尾段；設定寫在 status 設定的 `"lines"`（`templates/status_director.json`）。要看某條線時跑它，不逐項查；不是每輪必讀。
- 授權快到期（2.3.0）：`tools/doctor.py --licenses <授權清單>` 列出剩不到 3 天（`--license-days`）的授權和是哪個工具持有的；只檢查授權用 `--licenses-only`。清單是 JSON 或 Markdown 表（tool / license / expires）。

### 額度重置後的喚醒

- 主要機制：總監 session 的背景計時器，睡到「下一次重置 + 3 分鐘」。醒來時：確認重置生效 → 找出被額度打斷、之後沒有完成回報的 session → 送 `RESUME` → **立刻設下一個計時器** → 在 DIRECTOR_LOG 記一行。
- 備援：環境若有 app 層的排程任務，設一個在週重置後執行的恢復任務，和計時器互為備援。排程任務需要電腦開著、app 開著、連網；需要的權限模式由 PO 設定，先演練一次確認不會卡在權限詢問。
- 背景程序在重開機或關 app 後會消失，所以不能假設計時器一定會響；恢復鏈要有一條不依賴 session 記憶的路。
- 各 worker 收到 RESUME 後自己讀檔接續；總監不替別人讀它的檔案。
- 有限額度時唯一的取捨是**順序**：重置後先恢復 P0 和 gate 收尾的工作線。
- 重置時間（4.0.0，R-13，取代上面「主要機制」裡的「下一次重置」）：在真正的重置時間 + 2～3 分鐘醒來。重置時間從平台的欄位讀，不估、不沿用上次的值；每次醒來重讀一次，只設一次性的計時器。讀的順序：平台官方欄位 → 額度訊息裡寫的時間 → 用量工具算出來的值（標「推算」）→ 都讀不到就記 `RESET_AT: UNKNOWN`，改成每 30 分鐘看一次。工具：`tools/reset_time.py`（其他工具 import `wake_plan()`）。讀法只有這一套：Unix 秒或毫秒、ISO 時間；**ISO 沒寫時區就當本機時間**；0 或已經過去的時間是上一個週期的，當成讀不到。
  - 喚醒紀錄（4.0.0 執行期防護 N17）：還有未完成的工作就停，要先有喚醒紀錄：平台用量紀錄裡有的每個窗（5 小時、每週；5.0.0 起沒有的窗不用寫）各一行 `WAKE_AT`，時間是官方重置時間加 2–3 分鐘（`stop_gate.py wake --window 5h --reset <官方值> --write`，或 `--from-usage`；它用上面同一個 `reset_time.py` 讀）。讀不到重置時間就寫 `RESET_AT: UNKNOWN`，每 30 分鐘看一次；5.1.0 起每行最後加 `local=<本機時間帶時差>`，看時間時看這個，不要把 `10:00Z` 當成當地 10 點；等額度的待辦時間早於重置，收尾檢查會提醒；工具只換算，不自己猜重置時間。
  - 喚醒提示詞讓醒來的 session 讀當時的待辦清單（RESUME_STATE、`DECISION_REGISTER.md` D 節），不把待辦寫死在提示詞裡（L-400-16）。
  - 換帳號接手前，先讀那個帳號還剩多少額度（L-400-12）。
  - 平台的 session 內計時器（例如排程喚醒的 cron 工具）只在那個 session 還活著時有效：session 關掉、app 關掉或重開機，計時器就沒了。所以一定還要有上面「備援」那條不依賴 session 的路（app 層排程任務或其他 session 來叫醒）（5.0.0，KI-047）。
- 系統排程喚醒（5.0.0，KI-238）：`stop_gate.py wake --write` 寫 `WAKE_AT` 時，會用 `tools/wake_os.py` 交給系統排程器（Windows 工作排程器、cron 或 launchd），到時候跑一次。同一個窗只留一筆（Windows 排程在時間過後一小時自己刪除）。排程、觸發、刪除、漏掉都會寫一行 `kind=wake` 稽核。醒來後先跑 `wake_os.py wakes`，有 missed 就是喚醒沒發生，要照 RESET_AT 重新排（`resume_inject.py` 開工時也會顯示 missed）。關掉的方法：`--no-os-wake`、設定 `runtime.stop_gate.wake_os: false`，或 `DW_WAKE_OS=off`。重置後要多等幾分鐘可設 `runtime.stop_gate.wake_margin_min`（2–60，沒設照舊）。5.1.0 起建立排程時會印怎麼取消；`.dw_state/wake_os.json` 被刪掉也不用慌：跑 `wake_os.py list` 會從系統排程讀回，讀不到就重跑 `stop_gate.py wake --write`。

### RESUME_STATE 瘦身（2.2.2）

RESUME_STATE 每次續接都整份讀進 context，太大就是每輪多花額度。上限是整份 20 KiB、單行 4 KiB（`director_work.json` 的 `resume.max_bytes`、`resume.max_line_bytes`）。`gate_check.py --resume` 超過時印 `~ shadow: RESUME_SIZE`，加 `--strict` 才判不過。

- 「壓縮」在這裡只代表**原文搬移**：舊內容一字不改搬到同資料夾的 `RESUME_HISTORY_<YYYYMMDD>.md`，RESUME_STATE 在原處留一行索引（段落開頭、日期、歷史檔名、sha256）。不刪、不摘要、不改寫。
- **永遠不動**：四行表頭（仍是四行）、有 `UPDATED:` 的現況段、標題或開頭含 `resume.protect_headings` 的段落（預設 現況／未結／OPEN／BLOCKED／TODO／待辦／IN_FLIGHT／DO_NOT_REPEAT）、最近 `resume.keep_recent` 筆紀錄（預設 10）。**近期只用筆數算，不用日期算**（PO 2026-11-14）：一般段落用裡面的完整日期排先後，最新 10 筆不動，和第 10 筆同一天的也不動（同一天分不出先後）。沒有完整日期的段落排不出先後，不動並印 `~ shadow: RESUME_ORDER`。
- 表頭的 `Before:` 鏈：`Before:` 本身就是新到舊的順序，每行保留現況文字和最新 10 筆，更舊的原文搬走，行尾留 `[RESUME_ARCHIVED: ...]`，表頭仍是四行。某一筆是空的（筆數不明），或 `(MM-DD HH:MM)` 開頭顯示後面的比前面的新（順序不明），整行不動並印 `~ shadow: RESUME_HEADER`。新寫的 `Before:` 請用 `(MM-DD HH:MM)` 開頭，順序才查得到。
- 做法（工作線自己做）：先 `tools/resume_archive.py <RESUME_STATE.md>`（dry-run，只列可搬 / 保護的段落和搬後 bytes / token），看過再加 `--execute`。`--execute` 先寫 `.bak`，搬完驗證 (a) 歷史檔逐字含搬走的內容 (b) 留下的部分 sha256 不變、表頭仍是四行 (c) 搬走＋留下＝原檔；任何一項不過就從 `.bak` 還原並 exit 1。`.bak` 不刪。
- 全部可搬的都搬完仍超過上限時，工具印 `~ shadow: RESUME_SIZE protected part over limit`，保護段落不動，交總監人工判斷；5.1.0 起會列出超過多少、是哪幾段、各多少 bytes（例如請工作線把已結案的現況文字改寫短，那是工作線自己的編輯，不是工具做的）。
- 舊的 RESUME_STATE 照樣能讀：沒有超過上限的不用改；歷史檔是一般 Markdown，需要時再讀。

### 刪檔之前

- 刪除前逐條比對三份清單：擁有者的保留段、總監的保留清單、受保護清單，各寫「無衝突」或「衝突 → 不刪」。有疑問就不刪。
- 不在版控內的工作資料（例如 worktree 裡的本機資料夾），刪除前先產生盤點清單（路徑、大小、SHA-256）存檔。
- 每個 worktree 只留一份大型 build；舊的當證據時才留，RESUME_STATE 註明（3.0.0 從 `docs/08` 移來）。
- 同一路徑不能同時出現在「保留」和「可回收」，改標記要附系統時間並刪掉舊標記。
- 擁有者同意還不夠：刪 build 或審查匯出前，先 grep 所有工單、PLAN、RESUME_STATE 有沒有提到這個名稱；有提到的等總監確認。可以重建的，也先寫明重建用的 commit（L-026）。
- **刪除五步**（2.5.0，L-072）：① 先列清單（路徑一行一個）② `tools/delete_guard.py --list <清單> --repo <每個 repo> --refs "<各線>/**/RESUME_STATE*.md"`，exit 1 的項目不刪，等總監確認 ③ 搬進隔離區或備份，記 SHA-256 ④ 過一段保留期才真刪 ⑤ 對帳：刪了哪些、留下哪些、清單和實際一致。先隔離、可復原期過了才刪，是雲端儲存「soft delete」的做法（Google Cloud Storage〈Soft delete〉，https://docs.cloud.google.com/storage/docs/soft-delete ，2026-11-16 查）。
- 工作線自己剛產出的中間檔也不刪：不用的 `mv` 到 `_trash_pending/` 交給清理員；要換掉試做的輸出就寫到新資料夾（b1 → b2），試做最好直接寫進暫存資料夾（L-023）。

### 程式內的東西（5.2.0，KI-356）

遊戲世界裡的建物、資料庫的列、雲端後台的項目都不是檔案，刪了沒有資源回收筒，git 也救不回來。清除或覆寫之前：

1. 先列清單：編號、位置或主鍵、內容摘要，和備份或上一版比對，標出哪些是使用者自己做的。
2. 使用者自己做的東西登記在 `DIRECTOR/` 的清單（編號、位置、誰做的），批次動作一律跳過。
3. 要放新東西的位置先查一次是不是空的，不是空的就停下問。
4. 執行中使用者說「等一下」或表示懷疑，先停正在跑的程式，再查；不要邊跑邊查。
5. 做完重新查一次，和清單對：該刪的沒了，不該動的都在。沒有備份就先做備份再動。

只刪自己這次剛產生的測試物件、專案寫明可以重建的快取，不用走這五步。

### 清掉工作樹之前（5.2.0，KI-376）

`git worktree remove` 會把被 git 忽略的檔一起刪掉，而且不說。本機測試資料和紀錄常放在那裡。先跑 `git status --ignored`，有要留的先備份。hook 和 `consent.py grant` 會列出有哪些；只有 `__pycache__`、`node_modules` 這類可以重建的不提。

### 說「沒有」之前（5.2.0，KI-377）

說「沒有」「找不到」「沒在執行」時，寫出查了哪裡、怎麼查的（資料夾、指令、帳號）。這個答案會讓人刪東西或重做時，換一種方法再查一次：換資料夾、換搜尋的字，或直接連連看程式有沒有回應。只查了一處，就說「在 X 沒找到」，不說「沒有」。

### 背景工作與等待（5.2.0，KI-361）

- 背景工作要能被追蹤：用平台的背景執行（`run_in_background`），做完會通知。自己在指令尾端加 `&` 或 `nohup`，平台不會通知（H-186 會提醒一次）。
- 等一件工作時，除了「做完」還要等「死掉」：`tools/wait_for.py --max 1800 --mark 完成檔 --pid 編號 --log 記錄檔` 在完成檔出現、程序結束、記錄檔太久沒動、時間到時結束，並說明是哪一個。
- 長工作開跑時說一次預估時間，超過預估一半以上再說一次原因（KI-370）。
- 子代理等自己的背景工作做完或逾時才交件；中間狀態寫檔，不用訊息說「我在等」。
- 自己開的預覽伺服器用完就關；要留給使用者看的寫進狀態檔。
- 一次叫醒很多條工作線前，先估「線數 × 每線用量」，留不下重工作的記憶體就分批；記憶體數字註明幾點量的、用什麼量的。
- 定時叫醒醒來兩次都沒有事可做，就改低頻或停掉，並寫明原因；使用者要求固定叫醒的照舊。

### 使用者的同意（5.2.0，KI-351、KI-372）

- 意思由總監讀，程式只查事實：話真的是使用者說的、原文逐字對得上、動作和對象一樣、之後有沒有再說話。沒有「同意詞表」，也不准加。
- 記錄：`consent.py messages` 找編號，`consent.py grant --message 編號 -- 指令`。使用者回的是前面的清單或選項卡時，加 `--context 編號` 或 `--list 清單檔`。工作線和子代理用總監記好的，自己不能記。
- 之後使用者又說話，動作前會停一次並列出全部沒讀的話；讀完跑一次 `consent.py read --upto 編號 --verdict 仍有效|改了|取消`，對所有進行中的核准都算。
- 沒有時間限制，做完、改了、取消或東西變了才結束。看得懂就不要再問使用者；真的不確定而且救不回來，用選項卡問一次。
- 總監讀錯意思，程式抓不到。補救：原話留紀錄，`gate_check.py --final` 會列出依哪句話做了哪些事，收尾報告照抄。

### 程序衛生（2.5.0）

- **停背景工作要連子程序一起看，只停自己的。** 停掉背景工作後，它開的子程序可能還在跑。先依完整命令列列出程序樹（Windows：`Get-CimInstance Win32_Process | Select ProcessId,ParentProcessId,CommandLine`；Linux：`ps -eo pid,ppid,args`），只停自己啟動的那棵樹的 PID，不依名稱停程序（同名的可能是別人的，或是常駐服務）。（收件匣 L-063）
- **批次前先用程式自己的規則驗名稱。** 由參數組出來的名稱（輸出檔名、資產名、分支名），在批次開始前用目標程式自己的命名規則全部驗一次，不合的先改；監看程式除了看完成檔，也要在「N 分鐘沒有新 log」時停下回報，不無限等。（收件匣 L-062）
- **commit 不用 `;` 接。** 檢查步驟和 commit 用 `&&` 串，檢查失敗 commit 就不會跑；commit 前先 `git diff --cached --check`（會報殘留的衝突標記和空白錯誤）。要自動擋，`templates/.pre-commit-config.yaml` 的 `dw-conflict-markers` hook 在暫存檔有 `<<<<<<<` / `>>>>>>>` 行時停下 commit（選用，要自己裝 pre-commit）。（收件匣 L-065）
- **JSON 用 JSON parser 讀，不用 grep。** 多行或縮排不同的 JSON，grep 一行一行比會永遠對不上；閘門要讀 JSON 欄位就用 `python -c "import json,sys; print(json.load(open(sys.argv[1]))['key'])" 檔名` 或工具本身的 `--json`。（收件匣 L-075）
- **時間取時鐘，不手打。** 紀錄、報告、標頭裡的時間用 `tools/ran_line.py --stamp` 或系統時鐘印，不憑記憶打；手打的時間曾經寫成未來時間。（收件匣 L-070）5.1.0 起收尾檢查會看派工紀錄和續接檔最後幾行，時間晚於現在、或比上一行早超過一小時就提醒 `LOG_TIME`（不擋）。
- **CRLF 檔不用 `sed -i`。** Git Bash 的 `sed -i` 會把整個 CRLF 檔改成 LF，而且含 `\r` 的比對常常沒套上。改檔前後各看一次 `file <檔>` 或 `git ls-files --eol <檔>`，換行不能變；改檔用會保留原換行的方式（編輯器工具、或讀 bytes 改完原樣寫回的小腳本）。（收件匣 L-069；換行規則見 git〈gitattributes〉）
- **改 RESUME 標頭要安全重寫。** 先把整份讀進來、只換四行表頭、寫到暫存檔，比對「新檔行數 = 舊檔行數」和表頭以外的內容不變，才換掉原檔；不用會先清空檔案的重導向（`> 檔`）邊讀邊寫。（收件匣 L-068）
- **量測跑次要獨佔機器。** 排了量測（效能、時間、GPU）的時段，自己也不在同一台機器跑別的工作；同時有別的工作，這次量測作廢重跑，不拿來比。（收件匣 L-066；Google SRE workbook〈Canarying Releases〉：指標要能歸因於變更本身）
- **非版控輸入要有清單（2.6.0）。** build 需要、卻不在版控裡的檔（未追蹤的原始檔、被忽略的設定、產生的快取），在 `pre_tr.py` 設定的 `inputs` 列出路徑、來源和 SHA-256；缺了就 `MISSING_INPUT` 明確 STOP，新工作樹在第 0 步就知道缺什麼。工具不寫死別的工作樹的路徑：用環境變數加搜尋，找不到就用特定 exit code 結束，不靜默改用別的資料。刪鎖檔前先確認沒有對應的程序在跑，只刪那一個檔並記錄。（收件匣 L-082）

### 必讀文件的細節（4.0.0 從 `docs/01`、`docs/03`、`docs/06`、`docs/08` 移來）

常駐必讀檔只留規則句和指向，例子與清單放這裡（規則沒有刪掉任何一條）。

- **總監可以自己決定的事**（`docs/01`，事後記錄）：技術方案、優先順序、工單內容、開隔離 worktree 和分支、可回退的候選實作、測試範圍、gate 裁決（最終驗收除外）、停掉沒進展的方向、worker 指派與 effort、本機 commit 與 tag、證據包格式。
- **一次完整**（`docs/03`）：合併的內容包括指令、裁決、補充。要通知多人時寫進的共用檔案，例如規則檔或看板 `NOTICE`。
- **等別人做完**（`docs/03`）：用不叫醒對方的通知（例如 `notify_when_idle`），或背景程序等檔案出現。
- **待決頁**（`docs/03`）：一筆一項；聊天裡只說「待決頁新增了〇〇（OD-xx）」。Worker 的 `PO_REPLY_NEEDED` 附問題、選項、建議、影響、圖片路徑。
- **中斷的步驟**（`docs/06`）：擷取、量測、打包、匯入一律重做（「恢復程序」第 3 點）。
- **RESUME_STATE**（`docs/06`）：IN_FLIGHT 列背景程序、計時器和等待程序。完整的更新時機：每個 checkpoint commit 之後、送 TEST REQUEST 之前、背景程序啟動和結束時、收到總監決定時、壓縮之前；`UPDATED` 讀系統時鐘（`date`）。
- **主要技術**（`docs/08`）：引擎、框架、執行環境主版本、核心資料格式。
- **PO 保留的判定**（`docs/08`）：例如 RELEASE_READY、ART_PASS。
- **裸 stash**（`docs/08`）：所有 worktree 共用，細節見「git 細節」。
- **本專案以外**（`docs/08`）：總監只管被任命的專案；就算順手、有權限，也不叫 worker 去做。
- **刪檔**（`docs/08`）：有清理員時，其他人送「可刪清單」（路徑、大小、理由）；刪前比對保留清單、先盤點（見「刪檔之前」）。
- **停程序**（`docs/08`）：依名稱批次結束的例子是 `taskkill /IM`、`pkill <name>`，一律不用（見「程序衛生」）。

### PO 訊息的細節（4.0.0，P-PLAIN，`docs/03`）

- **五條規則**：1. 先講結論，再講要 PO 做什麼（沒有就寫「不用做什麼」），最後講還沒確認的事。2. 一句話講一件事；能用日常說法就不用術語；非用不可的術語、英文、內部代號，第一次出現就用一句白話說明是什麼、為什麼重要。3. 不丟裸代號：寫「登入頁改版（WO-019）」，不寫「WO-019」。4. 選項寫「選了會怎樣」，建議的放第一並說理由。5. 數字附比較基準，例如「從 12 分鐘降到 3 分鐘」。
- **適用範圍**：PO 會讀的都算（回報、待決頁、選擇頁、版本說明、給 PO 的摘要）。agent 之間的工單、TASK REPORT 不受這五條限制，但仍照 P-LANG 用專案語言。
- **名詞表**：專案的 `PO_GLOSSARY.md`（範本 `templates/PO_GLOSSARY.md`，放專案根目錄或 `DIRECTOR/`）由總監維護；表上的名詞第一次出現，照表上的白話講。PO 已熟的搬到「已熟」一節。
- **範本與檢查**：給 PO 的訊息照 `templates/PO_MESSAGE.md`；`lang_check.py --plain` 提醒沒附白話的代號和名詞、英文太多或太長的句子，只提醒、不擋（`tools/README.md`）。重要的訊息另請外行讀者看一遍（`docs/05`「外行讀者審查」）。

### 總監自決清單（4.0.0）

下面這些總監直接決定，寫進 `DECISION_REGISTER.md` B 節和 `DIRECTOR_LOG.md`，不先問 PO（PO 決定 DW3）。撤不回的事（刪除、公開發布、付費、改使用者層的設定）一律送 PO（`docs/08`）。

| 情況 | 總監怎麼做 | 依據 | 可撤回嗎 |
|---|---|---|---|
| 修正輪數到上限、卡關 | 做根因研究或找獨立診斷 | `docs/07` 第 4 節 | 可以 |
| 幾個技術方案選一個 | 選可以回退的，寫理由 | DD 列的「回退方式」 | 可以 |
| 門檻做不到 | 改量法或拆門檻，記下來 | `templates/GATE_FEASIBILITY.md` | 可以 |
| 工單改版、拆單、補救單 | 自己改，`REVISION` 加 1；輪數照 `docs/07` 延續 | `docs/02`「工單」 | 可以 |
| 要不要做外部研究、研究多大範圍 | 照工單的 `RESEARCH_CLASS` 定 | 本檔「先研究現成做法」 | 可以 |
| 測試不穩、CI 逾時 | 照 CI 時間預算和不穩測試的規則處理 | `docs/07`「發布前看 CI」 | 可以 |
| 新增自動行為（L-400-11） | 預設關閉；要預設開啟，在 B 節登記，並告訴使用者怎麼關掉 | DD 列的「回退方式」 | 可以 |
| 刪除、公開發布、付費、改使用者層設定 | 不自決，送 PO | `docs/08` | 不行 |

送 PO 之前，先對照 `docs/08`「要 PO 核准」。不在那張清單上、又可以回退的，就自己決定。

### 執行期防護（4.0.0）

工具說明見 `tools/README.md` 的〈4.0.0 執行期防護〉。設定都在 `director_work.json` 的 `runtime` 段（範例見 `director_work.example.json`；不寫就用 `tools/_runtime.py` 的預設值）。hook 怎麼接由各平台變體決定；**預設裝在專案層，使用者明講要才裝到使用者層**。

- **整樹停止只停自己的。** `pause_ctl.py stop --root <PID>` 停整棵程序樹，停完重新列一次確認，結果寫進有時間的 log。「自己的」只有兩種：PID 檔（`stop_tree.pid_file`）列的，或命令列符合 `stop_tree.match` 的特徵；其他的印 `NOT_OURS` 不停。加 `--pause` 會先開暫停開關，讓新的呼叫也停下。
- **重啟前先看有沒有在跑的事。** `pause_ctl.py restart` 看到派了還沒 DONE 的工單、鎖檔、或使用者剛打過字，就印 `NOTICE` 延後（exit 1）；不知道使用者有沒有在打字時印 `~ NOT_AVAILABLE typing`，不當成沒在打字。
- **暫停時擋寫入和執行。** `pause_ctl.py hook pre-tool`：有暫停旗標時，讀檔、狀態檔、`pause_ctl.py status` 和 `git add`／`git commit`（先把做好的存起來，5.2.0，KI-364）照常，其他呼叫擋下。開暫停時會列出還沒 DONE 的工單（`STILL_OUT`），逐一確認停在哪個提交；已經在跑的程式要用 `pause_ctl.py stop` 停。
- **ACK 期限。** DISPATCH 行可加 `ACK_BY=<ISO 時間>`；`dispatch_check.py --log <LOG> --overdue` 列出過期還沒 `ACK <WO>` 或 `DONE <WO>` 的。派工後沒排下一次檢查，收尾檢查會提醒（只提醒，不擋）。
- **額度線。** `usage_line.py` 讀平台給的用量（檔案或 stdin JSON，欄位名在設定裡對應）：80% 提醒收尾，85% 起 `--hook pre-tool` 擋重工作（`usage.heavy_patterns`）。讀不到印 `~ WARN USAGE_UNKNOWN`，不擋。
- **鎖要寫主人。** `dwlock.py` 的鎖記 PID、程式名、啟動時間和用途；主人死了才回收，主人還活著不論多舊都只警告 `LOCK_OLD`：不碰別人的程序和工作，比逾時強制回收安全。舊的 mkdir 鎖資料夾（`locks.legacy_mkdir`）照樣算「有人在用」，取代原本只靠 mkdir 的做法。開跑前 `dwlock.py precheck` 看磁碟和記憶體，太少只警告並建議先小量試跑。
- **測試分兩類。** PERF（量測）獨佔：有別的測試在跑就等。FUNC（功能）只在 PERF 跑時等，最多同時 `locks.func_max_parallel` 個（預設 CPU 核心數的一半，至少 1）。**不是量測的測試建議一起跑**：`run_groups.py <repo> --parallel N <組...>` 的輸出和依組名順序一個一個跑完全相同；每組各拿一個 FUNC 位子，PERF 在跑就等。整套 selftest 是 FUNC：`dwlock.py run --class FUNC --purpose selftest -- python -I -X utf8 tools/selftest.py`。
- **打轉要擋。** `loop_guard.py hook`：記最近 64 次呼叫，中間沒有寫入、檔案也沒變才算重複；第 3 次提醒，第 5 次擋。30 分鐘內同一個輪詢再來一次直接擋，請改用事件觸發（完成檔、背景等待）。
- **收尾檢查（三個合法停止）。** `stop_gate.py --hook stop` 讀待辦清單。只有三種情況可以停：`BLOCKED_ON_PO`（卡在 PO）、用量到停止線、全部做完。**在等背景工作、等使用者開 session 或操作都不算理由**：等的時候去做下一項。已經派出去、自己現在沒有事可做的項目不算「能做的」（5.1.0，KI-288）：在那一列寫 `WAITING_ON: <工單、worker 或背景工作> CHECK_BY: <ISO 時間>`，時間到之前不擋，時間一到就變回要做的事（去查那個 worker）；只有清單裡每一項都是這樣或卡住，才可以排好喚醒停下。等使用者不能這樣寫。卡在外部的項目寫 `BLOCKED <等什麼> UNBLOCK_AT: <ISO 時間帶時差>`（5.1.0，KI-292）：時間一到變回要做的事；沒寫時間的照舊算卡住，收尾時合併列一行。取消的改成 `- [-]` 並在同一列寫原因，收尾時另計、不算做完。一列只放一件：行中間的 `- [ ]` 讀不到，會提醒是第幾行。讀不到待辦清單（RESUME_STATE 沒有 `## TODO` 段）不算全部做完：擋一次，補上這段再停（5.0.0；範本 `templates/RESUME_STATE.md` 有這段，每列寫負責工單和期限）。清單還有能做的項目又不是這三種，擋一次並寫出下一項；同一則訊息再停或平台說已擋過（`stop_hook_active`），只提醒。
- **說完成要附實際輸出（4.0.0 N13）。** 回覆或報告說「完成／PASS」，要貼指令輸出（``` 段）或寫出真的存在的檔案（log、證據紀錄、截圖）；分頁內容讀到最後一頁並寫 `PAGES: n/n`。沒附：`gate_check.py --report`、`--final` 和 `delivery.py` 查檔案，不過就是不過；收尾檢查從 5.2.0 起只提醒（字面判斷不準，KI-372）。只提醒「現在宣稱這件事做完了」：「只做完盤點」「做完再一起報」「等三條線都做完」「做完的樣子」、引號或行內碼裡的字、表格標題列都不算；還沒做完就寫清楚還剩什麼，不用避開這兩個字。
- **喚醒紀錄。** 還有未完成的工作就停，要先寫 `WAKE_AT`：預設（`wake_windows: "auto"`，5.0.0）只要平台用量紀錄裡有的窗（沒有 5 小時窗的方案只寫每週）；讀不到用量紀錄時有一個未來的 `WAKE_AT` 就算，`doctor.py` 會報告；每週重置剛過、還沒寫下一次時，收尾檢查用「上次 + 7 天」推算並標「推算」，只提醒、不擋、也不替你寫進檔案（5.1.0，KI-290），完全讀不到重置時間才擋；寫法和重置時間的讀法只寫在一處：〈額度重置後的喚醒〉的「重置時間」。
- **時間照工具給的（4.0.0 N6）。** AI 不自己寫時間：狀態檔、日誌、報告要寫時間，抄工具印的 `NOW: <時間> (clock)` 那一行（`resume_inject.py` 注入時帶、`stop_gate.py leftovers` 開頭印、`_common.py --now` 單獨印）。
- **寫檔不寫一半（N6）。** DW 工具寫狀態檔和日誌一律先寫同資料夾的暫存檔再取代（`_common.py` 的原子寫入），當掉時舊檔不變。
- **收尾清單（N6）。** 一段工作結束前跑 `stop_gate.py leftovers`：列出暫存檔、還拿著的鎖、還活著的程序、重複標題、沒有負責人的 FAIL、太大的 RESUME_STATE；`LEFTOVERS: FOUND n` 先收乾淨再結束。它只列，不刪也不停。
- **刪檔改丟回收處（N7）。** 要刪的東西用 `delete_guard.py --trash` 搬走（有 send2trash 進系統資源回收筒，沒有就進專案的 `.dw_trash/`，記原路徑和時間），`--restore` 找回。清空回收處是人決定。〈刪檔之前〉的五步照做，第 ③ 步就是這個。
- **危險指令先擋（N7）。** `hook_guard.py --hook pre-tool` 比對 `runtime.danger` 規則表：強制推送、`reset --hard`、`git clean`、遞迴刪除、格式化磁碟、改使用者層級設定，命中就擋並寫原因；專案可在設定裡加規則或依編號關掉。各平台接到自己的「呼叫工具前」事件（變體寫接法）。
- **合併後的 worktree 由派工的人收（N7，L-400-20）。** `worktree.py merged <repo>` 列出已合併還沒移除的 worktree；派工的人確認沒有未提交的東西後移除，不是 worker 自己刪。還沒有自己 commit 的 worktree 不算已合併（`NOT_MERGED_NO_COMMITS`）；有未提交檔的會列出檔名（`DIRTY_MERGED`），不給移除提示。
- **總監只派工和審查（4.0.0 DW6，BREAKING）。** 給採用 DW 的專案，不是給建 DW 規則包的人：用平台的權限設定拿掉總監的改檔權限，再在 `runtime.roles` 標出總監 session，`hook_guard.py --hook pre-tool` 擋它寫檔（`DIRECTOR_WRITE_BLOCKED`，`director_may_write` 列的狀態檔、工單除外）。設法見 `docs/15`〈4.0.0 遷移〉。
- **規則真的有載入（4.0.0 N11）。** 平台說它載入了哪些規則檔時（Claude Code 的 InstructionsLoaded 類事件，欄位 NOT_VERIFIED），把那個事件接到 `doctor.py --rules-load-record <LOG>`，在 `runtime.rules_load` 寫 `log`、`sessions_log` 和欄位名。`doctor.py --rules-load` 列出沒有載入紀錄的 session 或子代理（`RULES_NOT_LOADED`，exit 1）；沒設來源印 `~ WARN RULES_LOAD_UNKNOWN`，不當成通過。

- **收尾要留暫存提交和 PO 指示（4.0.0 B8c）。** 到收尾線（`usage.warn_pct`）後跑 `usage_line.py wrap-up --po-note "<PO 說的話>" --po-source <PO 原話檔或紀錄編號>`：PO 指示寫進狀態檔的「PO 臨時指示」段，再把自己工作樹已追蹤的變更做一個暫存提交（不推送；未追蹤檔預設不收，`wrap_up.add` 改 `all` 才收）。合併、rebase 還沒做完或 detached HEAD 不提交，印 `REFUSED`，自己收或在 RESUME_STATE 寫原因。先加 `--dry-run` 看它會做什麼。
- **轉述 PO 要附出處（B8c）。** 工單、收尾報告、最後一則訊息寫「PO 說／PO 12-05：／依 PO 指示」，同一行或下一行 `出處:` 要寫 PO 原話檔或紀錄編號（DD-／PO-／OD-／CH-／ACT-）。沒寫：`dispatch_check.py --order／--report／--log` 印 `~ WARN PO_UNSOURCED`，`stop_gate.py check` 和收尾 hook 提醒；5.2.0 起一律只提醒（`--strict`、`po_source_strict` 不再擋）。轉述不是授權。偵測只看字面，問 PO（由／請／待 PO 決定、ask the PO）不算轉述。收尾檢查另外放過兩種（5.1.0，KI-293）：只說明停下的原因（「PO 指示的暫停」「依 PO 指示暫停中」），和用引號或 `>` 引別的會話說的話；裡面提到 PO 核准、同意的仍要出處，工單和報告照舊全查。
- **跨專案鎖登記（B8c）。** `locks.registry` 指到同一台機器各專案共用的一個檔案，`dwlock.py` 拿鎖、還鎖時順便登記；`dwlock.py registry` 列出所有專案的鎖。別的專案拿著 PERF 時再拿 PERF，只警告 `LOCK_OTHER_PROJECT`，不等。登記檔壞了只警告，本專案的鎖照常。
- **帳號對用量檔（B8c）。** 有兩個以上帳號時，`usage.accounts` 寫「帳號名 → 用量檔」，`account_file`（第一行是帳號名）或 `account_env` 說現在用哪個帳號。查不到帳號印 `NOT_AVAILABLE`，不拿別的帳號的檔來猜。`usage_line.py account` 印現在對到哪個檔。
- **收尾豁免上限（B8c）。** `usage.exempt_pct`（例如 5）：過了停止線，收尾工作最多再用這麼多點；到 `stop_pct + exempt_pct` 只放行讀檔、寫狀態檔和 `usage.final_allow` 列的指令，其他都擋（`USAGE_EXEMPT_SPENT`）。不設就沒有上限，和以前一樣。
- **喚醒計時要登記（B8c）。** 自己排的喚醒或檢查用 `stop_gate.py timer-add --id <名> --at <ISO 時間> --what <做什麼>` 登記，做完跑 `timer-done --id <名>`；`wake --write` 會自動登記。`stop_gate.py leftovers` 列出還沒做完的計時（時間已過的印 `TIMER_PAST`），結束前收乾淨。過期超過一天還沒結案的印 `TIMER_OVERDUE`，收尾檢查也會合併提醒一行（不擋）；漏帶 `--config` 而在工作區另外寫出的第二份登記檔，裡面還有沒結案的計時就印 `TIMER_FILE <資料夾>`（5.1.0，KI-294）。
- **平台設定有沒有填（B8c）。** `_runtime.py --config director_work.json --check` 列出只有平台知道的設定（打字紀錄、用量檔、帳號、豁免、鎖登記、計時登記）哪些沒填；沒填的功能印 `NOT_AVAILABLE`，不當成通過。
- **並行上限只管 dwlock 的工作（設計限制）。** `func_max_parallel` 只數經過 `dwlock.py`（或 `run_groups.py`）拿位子的工作；平台自己開的子代理、背景指令、別的工具開的程序它看不到，也不擋。要算進去就用 `dwlock.py run` 包起來。原因：DW 看不到也不該去管平台的排程，猜別人的程序會誤擋或誤停。

## 為什麼

- 原專案有一次 worker 在清單還沒做完時就結束回合，閒置了 80 分鐘沒人發現。之後才加了閒置監看，並規定「真的要等，就寫明在等誰、等什麼，並用背景等待觸發」。
- 機制要能重建，因為重開機、壓縮和額度重置都會讓背景程序消失，而 session 自己不會記得它曾經設過什麼。
- 原專案發生過兩次：在保留清單送達前，當作證據的 build 被刪掉，刪前也沒有盤點。之後才加了三份清單逐條比對和刪前盤點。
