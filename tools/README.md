# tools

Python 3.9 以上，只用標準函式庫。一律用 `python -I -X utf8 <tool> ...` 執行（`-I` 不從目前資料夾載入模組）。
每支都有 `--help`。沒有任何寫死的本機路徑：路徑都從參數、目前資料夾或 git 推導。

| 工具 | 做什麼 | 會寫檔嗎 | 花額度嗎 |
|---|---|---|---|
| `dw.py`（6.0.0） | **一個入口**：開工、派工、看清單、交件、健康檢查、用量、測試前，各一個指令，幫你叫該跑的工具；先說到期的事，最後說哪些沒查（見下面「dw.py」） | 自己不寫；叫到的工具照原樣（例如派工檢查會把查到的附進工單） | 不花 |
| `setup_project_settings.py` | 在一個 git repo 的每個 worktree 寫入壓縮門檻（`autoCompactWindow` + 環境變數）、要關掉的使用者 plugin，以及可選的 `hook_guard` hook；`--runtime-guard` 一次寫入整組執行期防護；`--guard-only G54 --guard-mode block` 是小白安裝，只擋刪對話紀錄（5.0.0） | 只有加 `--apply` 才寫，只寫 `<worktree>/.claude/settings.local.json` | 不花 |
| `bootstrap_repo.py`（3.0.0） | 5.0.0：寫 `/DIRECTOR/`（有 `/` 字首，更深的 `DIRECTOR/` 不受影響），DIRECTOR/ 資料夾存在、沒有自己的 `.gitignore` 時寫一個內容 `*` 的；把只在本機用的檔（預設 `.claude/settings.local.json` 和總監資料夾 `DIRECTOR/`（R3），`--add` 加別的，例如 `CLAUDE.local.md`）寫進 git 真正讀的 exclude 檔（`git rev-parse --git-path info/exclude`，所有 worktree 共用；在 linked worktree 裡 `.git` 是檔案，`.git/info/exclude` 不存在）；寫完用 `git check-ignore` 確認才算 DONE；已被追蹤的檔 FAIL（要 PO）；`--check` 只回報。3.0.0 B13：`--add` 開頭的 `/` 是錨定專案根目錄（寫進 exclude 照原樣保留），問 git 時用專案相對路徑；Windows 的 `\` 和專案內的絕對路徑也可以，專案外的路徑是用法錯誤（exit 2，提示 Git Bash 會把開頭的 `/` 換成 Git 安裝資料夾） | 只有沒加 `--check` 才寫，只寫那份 exclude 檔（附加，不刪原有行）；不 commit、不改 `.gitignore` | 不花 |
| `context_probe.py` | 免費探測每輪固定成本：類別 token、`autoCompactThreshold`、記憶檔、skill | 不寫（`--json-out` 除外） | **不花**：只送 control request，不呼叫模型 |
| `usage_report.py` | 從本機對話紀錄只彙總 usage 數字：呼叫數、上下文分佈、模型、快取重建、工具輸出量、圖片數；6.0.0 起接續或分岔的對話不重複算，和 `usage_mix.py` 同一種算法（KI-389） | 不寫（`--json-out` 除外） | 不花 |
| `usage_mix.py`（1.3.0） | 額度花在哪：每次呼叫依它選的動作歸成五大類（讀和查、協調、看圖與審查、實際動手、等待），對照門檻，各 session 的比例，以及開新 session 划不划算（RESTART 行）；2.4.0 在 RESULT 前加一行 LOOPS（loop_guard 各類次數，`--no-loops` 省掉，大量 transcript 約多 30 秒）；2.5.0 LOOPS 照 `--until` 算、樣本不足印 NOT_ENOUGH_DATA、`--reads` 列最常重讀的路徑 | 不寫 | 不花；只印比例，不印訊息內容 |
| `memory_size_check.py` | 檢查記憶索引大小，超過門檻 exit 1；2.2.2 起 `--kind resume` 一次量多份 RESUME_STATE（`--file` 多次、`--glob`、`--workstreams`），每檔一行並印可搬 bytes；3.0.0 起 `--chain` 量整條必讀鏈（合計 ≤ 24 KB、列出跨檔重複段落） | 不寫 | 不花 |
| `resume_archive.py`（2.2.2） | RESUME_STATE 瘦身：把很多輪以前的段落和表頭 `Before:` 舊紀錄原文搬到同資料夾 `RESUME_HISTORY_<YYYYMMDD>.md`；近期、現況、未結不動；預設 dry-run；5.1.0 搬完仍超過時列出超過多少、是哪幾段 | 只有 `--execute` 才寫：先寫 `.bak`，再改 RESUME_STATE 和歷史檔；驗證不過就還原 | 不花 |
| `gate_check.py` | 檢查 RESUME_STATE（2.2.2 起含大小，shadow）、工單（2.2.2 起含 BASE_REF 新鮮度，會 `git fetch`）、TASK REPORT、裁決的欄位和用詞；`--match` 逐條對照報告和工單的驗收條件，加 `--evidence-dir` 再核對證據紀錄；`--hash` 印工單雜湊（3.0.0：工單的初衷卡沒過 `spec_gate` 就不印 DISPATCH 行，使用者關閉了規格閘門則照印並加一行 `SPEC_GATE: OFF`，KI-313）；2.2.4 `--after-verdict` 列出最後一份裁決之後動到 SCOPE 外程式碼的 commit（shadow）；4.0.0 `--order` 查 C0 既有做法調查（`NO_PRIOR_ART`、`PRIOR_ART_TOO_THIN`，舊單只 WARN） | 不寫 | 不花 |
| `release.py`（2.2.2） | 發版一次到位：fetch → 工作樹乾淨 → 比對遠端主線（落後停、分岔停或 `--merge`）→ HEAD 的 VERSION 與 CHANGELOG 最上段一致、tag 排序高於遠端所有 tag → README 各節（3.0.0）→ selftest → 公開掃描 → 全樹隱私掃描（3.0.0）→ 交付紀錄比對（3.0.0，`DELIVERY.json`）→ push 驗過的那個 SHA（遠端在驗證後動了就停）→ annotated tag → `gh release create --latest` → repo 說明換成新版號（3.0.0，沒有 gh 印 SKIP），每步用 ls-remote／`gh release view` 驗。預設 dry run | 只有 `--execute` 動遠端；`--merge --execute` 開本機分支 | 不花 |
| `privacy_scan.py`（3.0.0） | 整棵樹的隱私掃描：磁碟代號路徑、使用者資料夾、email、token 格式、擁有者其他專案代號和帳號名（公開 repo 網址除外）、`privacy_banned.local.txt` 的詞；允許清單 `tools/privacy_allow.txt` 每條都要理由。`release.py` 發版前跑，有 HIT 就停；release 的公開掃描也直接用這裡的規則（3.0.0 B9） | 不寫 | 不花 |
| `base_sync_check.py`（3.0.0） | 5.0.0：`--base-commit REV`（或登記檔的 `base_commit`）從那個 commit 讀基板，基板資料夾多出或沒 commit 的檔不算；沒釘時基板有未 commit 的變更印 `~ WARN BASE_UNPINNED_DIRTY`；變體是不是「基板原樣＋轉接」：基板的每個檔（`install.py manifest` 同一份清單）在變體裡 bytes 相同（CRLF 當 LF），除非登記檔 `adapters/<平台>/BASE_SYNC.json` 列成覆寫（要理由和審過的基板 sha256）或拿掉；另查 VERSION／BASE_VERSION／CHANGELOG-upstream。原本在 cld 的 `adapters/claude/`，B6 升到基板；4.0.0 `--sync` 查變體的版本同步表（`VARIANT_SYNC.md`）落後基板幾版 | 不寫 | 不花 |
| `readme_check.py`（3.0.0） | DW 系列 README 的必要節：標題和開頭說明、「所屬系列」（每個 repo 一列，含網址和版號）、跨變體借用／換手提示詞／版號規則／CHANGELOG／致謝；變體另要基板版號、凍結 SHA 和新增／沿用上游／拿掉／安裝。6.1.0 起看新的形式：中英兩份 README、`START.md`、維護用的節在 `VARIANT_SYNC.md`／`docs/15`。缺節、空節都 FAIL（沒內容寫「無」）。`release.py` 的 readme 步驟用 `--rev HEAD` 跑 | 不寫 | 不花 |
| `readme_build.py`（6.1.0） | 用 `templates/readme/` 的一份樣板產生 `README.md`、`README.en.md` 和 `assets/readme/` 的圖（中英 × 亮暗 × 寬窄）。平常只比對，不一樣就 exit 1；加 `--write` 才寫。`readme_check.py` 會一起比 | `--write` 才寫 README 和圖 | 不花 |
| `ci_timeout.py`（5.0.0） | 把專案自己的 CI job 時限（`director_work.json` 的 `ci.timeout_minutes`：一個數字，或分 `windows`／`linux`／`macos`／`default`，`jobs` 指定個別 job 優先）寫進 `.github/workflows` 每個 job；沒設時只替沒有時限的 job 補 DW 預設 90 分鐘，並印一行「可依實測調整」；`setup_project_settings.py` 只列出它會改什麼，不寫（6.1.0，KI-504：workflow 是專案自己的檔）。報告模式 `MISSING`／`DIFFERENT` exit 1 | 只有加 `--apply` 才寫，只寫 `--repo` 那個 worktree 的 workflow 檔 | 不花 |
| `setup_check.py`（2.2.0） | 建置完成的檢查：`DIRECTOR_STATE.md` 的 `PO_PAGE_URL` 和 `PO_PAGE_PINNED` 兩行是不是三種合法寫法之一；2.2.1 起另查旁邊的 `PO_PENDING.md`、`RESUME_STATE.md` 表頭（2.2.2 加大小）、`director_work.json`（shadow，`--strict` 才失敗） | 不寫 | 不花 |
| `dispatch_check.py`（2.5.0） | 派工紀錄：DISPATCH 行沒寫難度類別和 effort、或 effort 不在 `docs/05` 的表裡，印 WARN；`--dup` 派工前比對各線 NEXT_STEP 和最近 commit，重疊高就 WARN；3.0.0 起 log 有 DISPATCH 行而初衷卡沒過 `spec_gate` 是 FAIL（5.1.0 起使用者關閉了規格閘門就印一行 `SPEC_GATE: OFF`、不算 FAIL，KI-313）；6.0.0（KI-477）：同一張工單連派三次沒有回應印 `DISPATCH_SILENT`，只提醒。`gate_check.py --hash` 印 `AC_LOOSER`：比上次派出的版本少了或放鬆的驗收條件（舊版原文留在 `.dw_state/orders_sent`） | 不寫 | 不花 |
| `delete_guard.py`（2.5.0） | 刪除前：候選路徑還有沒有被追蹤檔（`git grep -F`）或 RESUME_STATE／計畫檔（`--refs`）提到；有就 exit 1。從不刪檔 | 不寫 | 不花 |
| `round_check.py`（1.3.0） | 修正輪數：RESUME_STATE 的 `FIX_ROUNDS:` 到第 4 輪（之後每組）沒有根因研究就 FAIL；2.3.0 研究沒有「測試條件 vs 參考條件」表印 WARN；4.0.0 第 2 組開始前找不到 C0 印 `NO_PRIOR_ART_BEFORE_SET2` WARN | 不寫 | 不花 |
| `report_vs_audit.py`（1.3.0） | 用動作紀錄核對 TASK REPORT：報告說跑過的指令（`RAN:` 和 TESTS / EVIDENCE / DONE 裡的 selftest、Unity、Blender、雜湊檢查）紀錄裡有沒有、exit 和時間對不對；2.2.1 修截斷的長指令（引號、反斜線）比不到；2.2.3 比對多行腳本、省略寫法、多個 AC 編號，印 scope_check 時序 WARN；2.2.4 展開變數、`git -C`、字中 `...`、短 hex、HH:MM:SS、截斷覆蓋 | 不寫 | 不花 |
| `transcript_audit.py`（2.2.1） | 沒裝 hook 時，從本機 Claude Code transcript（含 subagents）重建一份 hook 格式的動作紀錄，第 1 行標明是重建的；`sources` 記每個檔的名稱、SHA-256、行數和位元組數（3.0.0）；5.0.0 `blind --pack 包 --transcript 審查者.jsonl`：盲審後稽核，審查者只能用 Read／Glob／Grep 且只碰包內，印 `BLIND_AUDIT: PASS|FAIL` | 只寫 `--out`（已存在要 `--force`） | 不花 |
| `ran_line.py`（2.2.5） | 從時鐘和指令本身的 exit code 產生 RAN 行（代跑或補記）和 `YYYY-MM-DD HH:MM` 時間戳，不手打；2.3.0 指令行照作業系統引號（POSIX 用單引號） | 只寫 `--to` 指定的檔 | 不花 |
| `completion.py`（2.3.0） | 完成度表：每項只給 0/25/50/75/100，100 沒有實際行為的證據路徑算 75；加權總分、關鍵路徑、和上次快照比的變化；玩家看得到的項目延後要有決定；2.4.0 可加 `depends_on` 欄，印 READY_NOW（現在能開工的項目）；5.1.0 錯誤訊息直接寫出可用的值和找檔案的資料夾 | 只寫 `--save` | 不花 |
| `sim_check.py`（2.3.0） | 送 TR 前：patch 和 CPU 模擬讀的設定（時間點、常數、目標）一致，且模擬重現上次實測（容差內） | 不寫 | 不花 |
| `waiver.py`（2.3.0） | 豁免和延後：`--until` 寫解除的事件、`--watch` 盯的檔內容變了（或 snooze 時間到）才叫醒；存在 JSON 檔，重開讀得回來；整合卡住超過 N 小時建議改成預設關閉的開關先合 | 只寫 `--file` 那份 JSON（原子寫入） | 不花 |
| `line_brief.py`（2.3.0） | 一條工作線的摘要一次印完：看板行、git 狀態和最後 commit、最新結果檔開頭、log 尾段 | 不寫 | 不花 |
| `pre_tr.py`（2.3.0） | 送 TR 前依改到的檔判斷缺陷類別，跑每個類別的 CPU 檢查；有一個失敗或類別沒有檢查就擋 | 不寫（跑的檢查自己寫的除外） | 不花 |
| `pack_check.py`（2.3.0） | 審查包送出前：抽格（漏掉短階段、和週期同步）、主體在畫面內、近景真的拍到部位、檔名洩漏版本或結論、渲染設定會做出假缺陷、README 和實際檔案一致；盲審包文字不准有分數、PASS，其他的字總監讀過才放行，單檔 50 MB 以內（`--max-file-mb`）；`readme` 從實際檔案產生 README；`pairs` 打匿名對照包 | `readme`、`pairs` 才寫檔 | 不花 |
| `rule_copies.py`（5.0.0） | PO 放寬規則時：列出規則 ID／字句在程式、文件、記憶裡的所有副本（`COPY 檔:行`）；`--register` 的舊列沒標 `SUPERSEDED_BY <新 ID>` 就 exit 1；副本說法不一致（去掉格式後比雜湊）時加印 `WARN COPIES_DIFFER` 和每份的 `VERSION`，只提醒、不改 exit code（C1A 裁定 29） | 不寫 | 不花 |
| `ruler_check.py`（2.6.0） | 量尺自己看得到嗎：對到 0 筆、少於預期、對不上實際輸出的一行、trace 被截斷都是 INVALID，不是 FAIL；列出找過的副檔名 | 不寫 | 不花 |
| `run_plan_check.py`（2.6.0） | 測試計畫的開關和輸出項都有程式位置、在要跑的 commit 裡；跑完比對 log 的啟動參數 | 不寫 | 不花 |
| `handoff.py`（3.0.0） | 換總監（換平台、換帳號）：`export` 先查 `DIRECTOR/INDEX.md` 有沒有指到規格、決策、進度、待決、日誌五個檔，再把派工紀錄、還沒派出的草稿、沒 commit 的工作、候選分支、stash 和外部狀態（待決頁網址、GUARDS、工作線）寫成 `DIRECTOR/HANDOFF_MANIFEST.md`（路徑都是相對的）；`verify` 重新收集比對，export 之後有變動是 STALE；`quiz` 從紀錄抽 15 題、答案寫到總監資料夾外的 key；`score` 計分，15 題對 14 題才過。缺檔、壞 JSON、不是 UTF-8 是 INVALID（exit 2） | `export` 寫清單，`quiz` 寫 key | 不花 |
| `delivery.py`（3.0.0） | 交付合約（C2 硬底線、C4）：`record` 只在候選 commit 就是要交付的 HEAD、也是工單最新裁決（檔名有 VERDICT 和工單 ID）的 `CANDIDATE_HEAD` 時寫 `DIRECTOR/evidence/DELIVERY.json`（`--order` 必填，Direct 工單是唯一不用裁決的例外），記每個交付檔的大小和 SHA-256（commit 裡的檔取 commit 的版本，有沒 commit 的改動是 DIRTY；建置產物取磁碟上的）；`judge` 每個驗收條件、每個環境、每種判定（auto 自動跑／manual 手動 E2E／review／po）各記一筆，附證據檔雜湊；`check` 重新核對，也比目前的 HEAD（或 `--delivered SHA`）：`HEAD_MOVED`、`VERDICT_MISMATCH`、`NO_ORDER`、`UNKNOWN_KIND`、`NO_CONDITIONS`、`AMBIGUOUS_ORDER`、`E2E_NO_CANDIDATE` 都 FAIL；`check --skip-old-e2e`（3.0.0 B12，預設關）把 `CANDIDATE:` 是別的 commit 的 E2E 舊紀錄改成 `E2E_SKIPPED` 提示，不算 `E2E_OTHER_CANDIDATE`；`gate_check.py --final` 也跑它；`ci`（4.0.0 B8b，C5）用 `gh run list`／`gh workflow list` 的 JSON（或 `--runs-json`、`--workflows-json` 存好的檔）把交付 commit 的 CI 結果記成收據（run id、attempt、結論、workflow 檔雜湊），沒有 CI 是 `NOT_AVAILABLE`、gh 不能用是 `INVALID`；有收據或 `director_work.json` 開了 `delivery.ci_receipt` 時 `check` 才核對（`CI_NOT_PASSED`、`CI_OTHER_COMMIT`、`CI_WORKFLOW_CHANGED`、`CI_RECEIPT_MISSING`） | `record`、`judge`、`ci` 寫紀錄 | 不花 |
| `worktree.py`（3.0.0） | 每個 worker 一個 git worktree（D3）：`open` 在專案旁邊（5.0.0 起預設 `<REPO>/../<repo 名>-wt/<工單>`，同一層兩個專案不撞名；`<REPO>/../wt` 已有本 repo 的 worktree 時沿用舊位置，並每個舊 worktree 印一行可直接執行的 `MOVE: git -C … worktree move …`，要不要搬自己決定，舊位置照常可用；相對的 `--root` 從專案資料夾算）開分支 `wt/<工單>`，開在專案資料夾裡面或資料夾已存在都拒絕；`status` 印報告要抄的 `WORKTREE:` 行；`cwd` 開工第一步確認目前資料夾就是工作區，不是就 BLOCKED；`temp` 把 TEMP / TMP / TMPDIR 指到 `<工作資料夾>/tmp`；`same` 判斷兩個資料夾是不是同一個 repo（G6，看 git common dir）；`try`（6.0.0 KI-401）合併前先試：各工作區還沒合併的分支依序試合到主線，說誰和誰撞在哪些檔，不動任何分支和檔案，`dw.py done` 會跑 | `open` 開 worktree，`temp` 建資料夾 | 不花 |
| `install.py`（3.0.0） | 5.0.0：第一次安裝時資料夾裡已有、清單沒有的檔印 `~ PREEXISTING`；第 2 批起 `--execute` 自己判斷：只有 DW 的檔就直接裝，有專案的檔就整個備份後收編（之後是 `~ LOCAL`），並印出備份位置；`--clean-stale` 讓它們不放進新資料夾（備份留著），`--adopt` 仍可用（現在是預設），兩個同時給會 FAIL、不改任何東西；安裝或升級 `DIRECTOR/tools/`（C7）：`manifest` 列出版號和每個檔的大小、SHA-256；`install` 預設只列 ADD / UPDATE / REMOVE，`--execute` 才裝：先拿鎖、在暫存資料夾組好並驗雜湊、舊資料夾整個改名成備份並驗過、再換上新的，失敗就放回舊的；專案自己加的檔保留；`check` 照安裝紀錄核對。3.0.0 B11：只有 Claude 用的 `transcript_audit.py`、`context_probe.py`、`browser_check.py` 在清單標 `optional`（`hook_guard.py` 從 4.0.0 B7 起是各平台共用的檢查器，B8g 起不再是選用）（`MANIFEST:` 行多 `optional=N`），`install --skip-optional` 不裝它們（以前裝過的會 REMOVE，備份留著），紀錄寫在 `skipped_optional`。5.1.0（KI-303）：上次安裝後被改過的檔，`~ EDITED` 多印和新版差幾行，`--execute` 後印 `~ EDITED_KEPT <檔>: <備份裡的位置>; compare: git diff --no-index ...`；`local_checks/` 不在清單裡，任何安裝（含 `--clean-stale`）都不碰。6.0.0（KI-422）：斷掉的安裝再跑一次就接著做（`~ RECOVERED`）；`rollback --to … [--version 5.1.0]` 一個指令退回前一版，預設只列出要改什麼；升級時補空的問題總表和防重犯索引、把要使用者決定的事列成一份（`ASK_USER`），做法在 `docs/15` | `--execute` 寫 `DIRECTOR/tools/` 和備份 | 不花 5.1.0（KI-308）起 install 和 check 另列 `~ OLD_VERSION <檔>:<行>`：專案規則檔（`DIRECTOR_OPERATING_RULES.md`、`INDEX.md`、`DIRECTOR_STATE.md`、`CLAUDE.md` 等）裡還寫著別的規則包版號的行；只列事實，不影響結果 |
| `hash_check.py`（2.3.0） | 雜湊比對少一個案例就 FAIL；build 新不新用內容雜湊判斷（不看檔案時間）；印實際跑的組件路徑和雜湊 | 只有 `stamp` 寫 `--out` | 不花 |
| `flag_check.py`（2.3.0） | 開關有沒有真的被讀到：log 第一個 frame 前每個開關一行 `flag X read = 值`，型別和值都對；缺行就停、不判定 | 不寫 | 不花 |
| `loop_guard.py`（2.4.0） | 找出在原地打轉的呼叫：同一呼叫重複、同一錯誤重試、兩個呼叫輪流、輪詢結果不變、參數一直被拒、subagent 失敗沒人處理；設定的 `wait_tools`（等 subagent 的工具）不算打轉（3.0.0）；`scan` 讀動作紀錄或 transcript，事後列出；`hook_guard.py --loop-guard` 在呼叫前提醒（不擋；`--loop-mode ask` 改成詢問，問句用 `Allowed:` 寫出何時可以答應，5.0.0 KI-213）；只印工具名、雜湊和次數；`scan --out FILE` 另把 JSON 寫成 UTF-8 檔，給 `status_gen.py` 的 LOOPS 段讀（3.0.0 B10）；`--transcript` 要選用工具 `transcript_audit.py`，沒裝就是輸入錯誤，請改用 `--audit`（3.0.0 B11）；3.0.0 B17（取自 dshdw ds.7）：兩個呼叫輪流但其中一個的結果有變（建好再檢查）算有進展，不報 ping_pong；讀 transcript 時，同一錯誤重試只算中間 agent 沒寫任何文字的那幾次（寫了字＝看到錯誤並說明了），動作紀錄沒有文字，照舊每次都算 | 只寫 `--out` 那一個檔 | 不花 |
| `resume_inject.py`（2.4.0） | SessionStart hook（resume / compact）：把 RESUME_STATE 的表頭四行、未結事項、`DO_NOT_REPEAT` 和 `TODO` 放進上下文，最多 3 KB（6.0.0，KI-476；用 `--max-bytes` 調到最多 10000）。表頭照名字找，各段平分位置，少放了什麼、在第幾行寫在前面；四個表頭鍵都沒有的舊檔照舊（前四行、2 KB）。同一支也當 PreCompact hook：壓縮前印出摘要要留什麼，永遠不擋。`setup_project_settings.py --resume-inject FILE` 才裝 | 不寫 | 不花 |
| `inject_scan.py`（2.4.0） | PostToolUse hook：工具帶回的文字裡有像在下指令的內容（忽略先前指示、改寫角色、隱藏字元、可讀的 base64、要你把金鑰送出去）時，在結果旁附警告，不擋、不改輸出；`scan` 掃檔案；預設安裝（`--no-inject-scan` 不裝）；5.1.0 起警告寫欄位名和命中處前後各約 20 字（見下面說明）；6.0.0（KI-460）：零星散著的零寬字元不報，連在一起、數量多、混用或拆開命令句的照報 | 不寫 | 不花 |
| `lang_check.py`（4.0.0） | 語言設定（P-LANG）和一行提醒：整段或後半換成別種文字（例如中文換成英文）印 `~ WARN LANG_DRIFT`（含行號）。6.0.1（KI-514）起沒有字表、不看字詞、什麼都不擋：用什麼語言回、是不是台灣用語由模型照前後文判斷。也當 Stop／UserPromptSubmit hook（`setup_project_settings.py --lang-hook`）。4.0.0 `--plain`（P-PLAIN）提醒給 PO 的文字裡沒附白話的代號和名詞、英文太多或太長的句子，只提醒。5.1.0 `language.terms_ok`：專案詞彙表裡的詞不提醒 | 不寫 | 不花 |
| `trace_report.py` | 從工單、報告、裁決產生追溯表：需求 → 工單 → AC → 證據 → 裁決 | 不寫 | 不花 |
| `metrics_report.py` | 從總監的檔案數出 `PURPOSE.md` 的成效數字：返工、中斷後重做、PO 介入、導入卡住，以及規格審查的花費；`--run` 另數接手演練的決策、重問、PO 操作和第一個可用預覽的時間；`--arms` 印對照結論 | 不寫 | 不花 |
| `vocabulary.json` | 判定、下一步、RESULT、治理模式、證據等級等固定用詞的唯一來源；`gate_check.py` 讀它 | — | — |
| `scope_check.py` | 比對實際改動和工單的 SCOPE / FORBIDDEN；6.0.0（KI-477）：改動讓檢查變鬆（刪或跳過測試、放寬門檻、斷言變寬、叫檢查工具不要管）印 `~ WARN CHECK_LOOSER k…`，不改結果；總監寫 `看過 k… 原因` 後不再列 | 不寫 | 不花 |
| `spec_gate.py`（3.0.0） | 規格閘門：初衷卡要 LOCKED、有使用者確認時間和原話、未決事項清掉、現成方案調查有寫；`approve` 寫快照並印 `BRIEF_LOCKED` 行，`check` 核對卡沒在確認後改過。5.0.0（KI-031）：`approve --from-chat [--transcript <宿主對話紀錄>]` 由代理在使用者說對之後執行：紀錄裡使用者訊息要有卡上的確認原話（工具輸出、`<system-reminder>`、子代理提示、代理自己的話都不算：`NO_USER_WORDS`／`SELF_APPROVAL`，什麼都不寫）；原話只在代理最後一次寫規格（一句話、B 表、限制）之前、或在上一版核准之前說過報 `STALE_WORDS`，都不寫（KI-209／KI-210）；改過又改回和他點頭時一字不差的，那次同意仍算數，不同就列出哪幾列（6.1.0，KI-512）；加 `--words "<原話>"` 由程式寫鎖卡三欄，沒核准就放回；卡第一次寫入就是 LOCKED（卡貼在對話裡、使用者說對才寫）時只免「規格之後」這條，原話要在使用者寫卡前最近一則訊息裡（工具輸出、`<task-notification>` 這類宿主插入的不算），更早的也報 `STALE_WORDS`（KI-223）；通過就在快照旁寫 `<版次>-<sha256>.approval.json`（原話雜湊、確認時間、來源、紀錄雜湊）。沒給紀錄記成 `UNVERIFIED`（`source=brief verified=false`；approve、check 印 `~ UNVERIFIED` 警告，gate_check 印 WARN，不擋；C1A 裁定 11）；給了紀錄卻讀不到也一樣記成 `UNVERIFIED`，多印 `~ NO_TRANSCRIPT`、紀錄寫 `why=NO_TRANSCRIPT`（和 agy hook 同一個鍵），不擋（KI-223）；`check` 發現紀錄被改過報 `APPROVAL_MISMATCH`。5.0.0（KI-219）：`approve` 和 `gate_check --snapshot` 把寫進 brief-history 的檔的雜湊記在 `HASHES/<檔>.sha256`（一檔一個，合併不衝突；舊 HASHES.json 照讀），`check` 比對，被動過（改、刪、多出沒記的檔）報 `APPROVAL_BROKEN`。5.0.0（KI-214）：說「怎麼核准、怎麼補驗」的訊息（NOT_APPROVED、CHANGED、REAPPROVE_WITHOUT_CONFIRM、APPROVAL_BROKEN、APPROVAL_MISMATCH、UNVERIFIED）都寫這個安裝自己的核准方法，不寫死某個平台的指令：基板的方法是代理跑 `approve --from-chat`；代理不能自己核准的變體（agy 由 PreInvocation hook 核准）在 `adapters/<名稱>/VARIANT.json` 寫 `approval_how`（怎麼核准）和 `approval_verify`（怎麼補驗，沒寫就用 approval_how），或由載入 spec_gate 的變體程式設定 `APPROVAL_HOW`（優先）。值不是非空字串、檔讀不了、兩個檔不一致、重裝備份資料夾：用基板的方法。`gate_check --hash`、`dispatch_check --log` 用路徑載入它。5.1.0（KI-313）：使用者在對話裡關閉規格閘門時，平台 hook 把紀錄寫在 `DIRECTOR/adapters/<名稱>/SPEC_GATE_SWITCH.json`（`kind` 以 `-spec-gate-switch` 結尾、`want` 是 off、`verified` 是 true、有原話才算；最新一份為準）；這兩支工具對「還沒談定、還沒核准」的卡改印 `SPEC_GATE: OFF 使用者已關閉規格閘門（原話：…，日期）`，不算 FAIL。紀錄壞掉、未驗證，或核准紀錄被動過：照舊 FAIL。6.0.0：`approve --from-chat` 自己找這個對話的紀錄，不用給 `--transcript`；原話在這個專案更早的對話裡說的，會找出來，並先列他之後在這裡說的話，讀過加 `--read` 才算；有紀錄卻找不到，印 `NO_USER_WORDS`、不算同意（KI-352）；關閉紀錄可寫 `only_session`，只對那個對話有效（KI-354）；`tools_not_used` 寫明不用規格閘門、並附使用者原話時（只寫原因不算）印 `SPEC_GATE: NOT_USED`（KI-365）；`approve --director --quote "他說的那句"`（KI-406）：他要加或改，總監更新卡（版次加 1、改版紀錄抄原話）後自己存檔，不用他再回一句，印 `TELL_THE_USER` 列出要告訴他的；第一版、拿掉「一定要有／絕對不要」（`MUST_HAVE_GONE`）、對話裡找不到那句話（`NO_USER_WORDS`）都不行，要他確認 | `approve` 寫一份快照（和 `HASHES/`）。同一資料夾一次只有一個核准在寫（HISTORY_BUSY）；第一次記雜湊先核對舊核准紀錄；在 git 裡另記稽核紀錄，雜湊不見時警告 AUDIT_GAP、不擋（KI-232–235） | 不花 |
| `migrate_check.py`（5.1.0） | 舊專案升級檢查（KI-332）：列出總監檔、工單、設定裡還用舊寫法的地方和每一項怎麼改（沒有斜線的範圍、舊版號、狀態檔缺的段落、待辦格式）；`--write` 才改，先備份，重跑不會再改。6.0.0：`ASK_USER` 列出要使用者決定的事（壓縮門檻、關掉的檢查、要不要接「停下前先檢查」），`--answer` 記他的回答；只有欄位裡的舊版號（`DW_RULES = x`、`規則包：DIRECTOR-WORK x`）會自動改 | `--write`、`--answer` 寫 | 不花 |
| `manual_step_scan.py`（5.0.0） | 發版用的手動步驟掃描（KI-040）：規則包的 Markdown 裡把技術操作丟給使用者的句子（ASK_USER、MANUAL、TERMINAL、HOOKS_UI、YOU_DO，5.0.0 KI-043 加 GUARD_OFF：建議停用 hook 或手改規則表；`guard_rules.json` 的 reason／allowed／purpose／why_not_remind 都掃，C1A 裁定 15）一行一個 `MANUAL_STEP`，exit 1；決定類句子（要你決定、請選、請確認…；「點頭」要寫明是在對話裡，因為點頭只算使用者在對話裡的訊息，C1A 裁定 12；GUARD_OFF 照樣查）、前面有否定詞的、程式碼區塊和行內 code 不算；非寫不可的行加 `<!-- manual-step: ok <理由> -->`，理由由寫的人以外的人讀過再寫，叫人關掉防護的句子不能用這個放行，除非附使用者原話（6.0.0，總監檢查）。沒有命中時什麼都不印、exit 0（`--summary` 印 `MANUAL_SCAN: OK`）。`lang_check --plain` 用同一份規則提醒 `PLAIN_MANUAL`。四個變體的 CI 在第 2 批接上。5.0.0 KI-258：儲值、付款、pay、top up 也算（付款方式之類的名詞不算）；基板 CI 的 selftest job 會跑它（KI-257）；release.py 的 `manual` 步驟跑它，命中就停（KI-040） | 只讀 | 不花 |
| `safety_gate.py`（3.0.0） | 安全閘門的規則（強度 light / standard / strict、鎖住的測試、不准自己放鬆），`gate_check --order` / `--match` 用路徑載入它；自己可印 `TESTS_LOCKED` 清單、`PLAN_APPROVED` 行、目前的強度 | 不寫 | 不花 |
| `evidence_record.py` | 跑驗收指令，留下 exit code、輸出結尾、產物 SHA-256；之後可重新比對。6.0.0 `run --reuse`（KI-393）：同一個提交、同樣的內容、同樣的指令和環境已經通過過，就指到那份紀錄，不再跑；`--uses 檔`、`--uses-env 名稱` 寫 git 看不到但會用到的，`--fresh` 強制跑。失敗過、別張工單的、產物不見的、每第 10 次，都照跑；量速度和找偶發問題的不要用。6.0.0（KI-477）：測試跑了 0 個印 `~ WARN ZERO_TESTS`，本來就不該有測試用 `--zero-ok 原因`；嚴格工單可加 `verify --rerun … --break [檔:行]`，在複本裡故意弄壞一處，沒有測試變紅印 `CHECK_PROVES_NOTHING` | `run` 寫一份小 JSON，不覆蓋舊的 | 不花 |
| `safe_hook_guard.py`（6.0.0） | `hook_guard.py` 的起始器：`setup_project_settings.py` 裝的掛鉤是它，選項全部照傳。hook_guard 好好的時候答案一字不改；壞掉時只放行讀檔、存進度、修復，其他先停。從程序開始算 40 秒還沒有答案時由它先回答（6.1.0，KI-556：平台等 90 秒，一半以內就答；已經判斷完、只差其他提醒的，照判斷的結果；還沒判斷完的回 `[HOOK_BUSY]`：只放行讀檔、存進度、修復，其他停下、請照原樣再做一次），平台等太久會直接放行，所以要比平台的時限早，檢查卡在很長的文字裡也準時（6.1.0，KI-528）；`--answer-by 秒` 可改。`--restore` 換回上一個好的版本 | 只有 `--restore` 會寫：換回守門的檔，壞的另外留一份 | 不花 |
| `fast_start.py`（6.1.0） | 函式庫，給 `safe_hook_guard.py` 用（KI-517）：守門的比對規則用到才準備，每個動作少等一點，判斷不變。同一個 Python 曾經把那個檔的規則全部準備好、檔案之後沒動過，才會延後；新的或改過的檔照舊一開始就全部準備，寫壞的規則一開始就報。規則檔 `guard_rules.json` 內容一字沒變才不重複檢查。記錄壞掉、過期、換了 Python，就當沒有記錄，照原路跑；沒有這支檔，守門也照原路跑。其他 hook 由它啟動：`fast_start.py 工具.py [那支工具的選項]` 和直接跑那支工具一樣，只是用 Python 編譯過留下的那一份，不用每次重編；工具改過就重編。工具跑完後的紀錄（`audit_log.py`）和掃描（`inject_scan.py`）用 `+` 接在同一次啟動，各看各的輸入，一支壞了另一支照跑，兩支說的話合成一份 | 只寫工具旁的 `__pycache__/dw_ready.<python>.json` | 不花 |
| `hook_guard.py` | PreToolUse hook：先問的事（六件，加上刪資料庫／雲端／容器的資料、一次丟掉多個檔案沒提交的修改、鏡像複製刪目的地的檔）動手那一刻停，有同意紀錄才過（每個模式都一樣，6.0.0，`asks_first`）；讀不懂的動作同一個對話先停一次、之後只提醒（`[HOOK_UNREAD]`）；沒看過的程式、子命令是刪除類（`工具 rm x`）只提醒模型先看會刪什麼，不停，同一程式同一對話一次（`[NEW_PROGRAM]`，6.1.0）；其他標出的呼叫預設只提醒（`--mode remind`，照跑），`--mode ask` 交給使用者，`--mode block` 才擋；對象是 push、`reset --hard`、`git clean`、裸 stash、刪 worktree / 分支 / tag、依名稱結束程序；加 `--protect` 時另擋 Write / Edit 改工單和 `DIRECTOR_LOG.md`；加 `--rules` 時依 `guard_rules.json` 對每個工具呼叫回 deny / ask / 不出聲；加 `--review` 時先把部分 ask 交給第二個模型看；加 `--sessions` 時依 `session_id` 選 director / worker / cleaner | 不寫 | 不花；放行時不輸出。`--review` 每次審查用一次 `claude -p`（不花錢，但吃訂閱額度） |
| `doctor.py` | 2.3.0 `--licenses` 列出快到期的授權和持有的工具。報告一個 worktree 實際生效的防護：claude 版本（生效的那個和 PATH 上每一個）、平台有自己的掛鉤檔時照 `VARIANT.json` 的 `hook_files` 看 hook_guard 和 audit_log（6.0.0，KI-444）、各設定層合併後的 hook、動作紀錄、權限規則、`CLAUDE_CODE_SUBPROCESS_ENV_SCRUB`、隔離、worktree、各 worktree 最近有沒有 session 從那裡啟動（專案資料夾是連結時，連結位置和實際位置都認，只算一次，5.1.0 KI-329）；每項標 ENFORCED / CONFIGURED_NOT_VERIFIED / NOT_ENFORCED / MISSING | 不寫 | 不花：`claude --version` 只在本機印版本 |
| `status_gen.py`（1.3.0） | 產生一支工作線的 `status.py`：log 尾段、雜湊、磁碟 GiB、git、最新輸出；總監版再加待決頁計數、未結案工單、未送出訊息、最近 1 小時的動作紀錄、常駐程序、LOOPS（`loop_guard.py scan --out` 的結果，3.0.0 B10） | 只寫 `--out` 那一支（已存在要 `--force`）；產生的 `status.py` 不寫 | 不花 |
| `poll_hint.py`（1.3.0） | PostToolUse hook：同一個對話 10 分鐘內第 3 次看同一份紀錄時，提示「等完成通知」，不擋；6.0.0（KI-426）：做完會通知的背景工作第 2 次看就提示，停在前面乾等 20 秒以上第 2 次也提示。`report` 從動作紀錄算各對話看紀錄的次數、重看和乾等各占多少前景跑完的指令寫出的檔，讀它不提示（KI-482）。 | hook 只寫暫存資料夾的小狀態檔；`report` 不寫 | 不花 |
| `secret_mask.py` | 把文字裡的私鑰、token、API key、JWT、`password=` 這類值換成 `[MASKED:種類]`；`--check` 只列出找到的種類（2.4.0 起 `--check` 可給多個檔，給 pre-commit 用） | 不寫 | 不花 |
| `pause_ctl.py` | 暫停開關：`on` / `off` 寫入或移除 `<DIRECTOR>/PAUSE` 並記進 `DIRECTOR_LOG.md`，`status` 印目前狀態；`procs` 依 CPU 增量列出停機後程序樹還剩哪些 | `on` / `off` 只寫旗標檔和 LOG 一行；`procs` 不寫、不結束任何程序 | 不花 |
| `audit_log.py` | 動作紀錄：PostToolUse / PostToolUseFailure hook 把每個工具呼叫寫成一行有雜湊鏈的 JSONL；`verify` 檢查鏈和總監的錨點，`head` 印錨點，`cite` 印 TASK REPORT 引用的區段；`recover`（2.2.0）留複本後接著寫 | `append` 只寫紀錄檔和它的 `.lock`；其他不寫 | 不花 |
| `guard_rules.json` | `hook_guard.py --rules` 的規則檔：每條規則的類別、worker / director 的結論、比對方式、正反例子和要寫進 settings 的權限規則 | — | — |
| `_common.py`（3.0.0） | 共用函式庫，不單獨執行：原子寫入（先寫暫存檔再取代，寫到一半當掉也不留壞檔）、只讀檔判斷 `.git` 和 worktree（用 git common dir 認出同一個 repo 的 worktree，沒裝 git 也能用）、一次讀完紀錄檔尾端、用量數字的共用規則（D7：不是非負數的值算 0 並標成 partial）。其他工具用路徑載入它（`-I` 不從工具資料夾載入模組） | 不寫（呼叫它的工具才寫） | 不花 |
| `selftest.py` | 用正反案例測 gate_check、trace_report、metrics_report、scope_check、evidence_record、hook_guard（含 `--review`，用假的 claude）、pause_ctl、audit_log、doctor（假的 claude 版本、暫存的設定層）和 `--hooks`、`--runtime-guard` 安裝；查用詞、必讀文件大小、`PURPOSE.md` 結構和 CHANGELOG 的「對齊初衷」。5.1.0 `--quick`、`--changed [基準]` 只跑一部分，不能當發版證據 | 只寫暫存資料夾，結束刪除 | 不花 |
| `reset_time.py`（4.0.0） | 額度重置後什麼時候醒：依序讀平台官方欄位、額度訊息裡的時間、用量工具算的值（標「推算」），印 `RESET_AT: <UTC 時間> wake_at=<重置 + 3 分鐘> local=<同一時間的本機時間>`（5.1.0 起兩種並列）；都讀不到印 `RESET_AT: UNKNOWN poll_every=1800s`。5.1.0（KI-323）：緩衝依序看 `--margin <秒>`、專案的 `runtime.stop_gate.wake_margin_min`（分鐘，`--config` 可指定設定檔）、預設 3 分鐘。其他工具 import `wake_plan()` | 不寫 | 不花 |
| `repeat_groups.py`（4.0.0） | 新測試連跑幾次（預設 3）：selftest 組名或 `-- <命令>`，每次是新的程序；結果不同印 `REPEAT: FLAKY`，都過印 PASS，都一樣失敗印 FAIL | 只寫暫存資料夾，結束刪除 | 不花 |
| `tool_use.py`（5.1.0） | 哪些工具真的有在用（KI-319）：hook 自動記下跑過的工具，`doctor.py`、setup、`install.py` 列出屬於派工／收尾／發版／接續步驟卻沒跑過或沒安裝的。時機表是 `tools/TOOL_WHEN.json`。6.0.0（KI-385、386）：直接跑時另列全部工具多久沒用（從對話紀錄算，hook 沒裝也看得到；別的工具內部呼叫的看不到，會說明），和到期的 `DUE_ACK`、`DUE_REVIEW`、`DUE_TIMER`；工作途中也會提醒到期的 | `<狀態資料夾>/tool_use/` 每支工具一個小檔 | 不花 |
| `request_ledger.py`（6.0.0，KI-347、342、343、348、458、465、466、469） | 使用者要求的事有沒有進到他真正拿到的版本：讀 `DIRECTOR/REQUESTS.md`（一條要求一列），對照交付版本的提交（看內容不看標題；撤回、不見、後來改過的會列；KI-445～447）、開關、檢查（`--run`；正式發版自動跑，只認交付版，並拿掉修改再跑一次）；寫不做的，查附的開關、檢查或「沒有 `字` 在 `資料夾`」。只提醒：列被刪掉、一直延期、沒人做、工單結案沒交代、更好的做法沒人回（有 k 編號的寫「看過 k… 原因」就不再問）。另查每個工作樹放著沒提交的檔（KI-373）、`requests.switch_patterns` 找到的程式碼開關（KI-374）、表更新後使用者說的話（KI-375，`seen --upto` 記已看過）。派工、收工、發版、接續自動跑；`init` 產生空表。另有：`left --order` 列指派給一張單的要求和決定；`waits` 把等同一個原因的合成一組（KI-396，`WAITS_SAME`）；狀態檔和正本不一致的列出來（KI-394，`COPY_DIFFERS`，只看待辦方框和狀態欄，`requests.copies` 可加檔）；`handover` 印交件三段草稿（KI-399），另列他沒寫下落的話（KI-511，`placed` 記） | exit 0（只提醒）；沒有任何可查的 3 | 不寫（`init` 只寫不存在的表） |
| `have_it.py`（6.0.0，KI-340、341） | 先查做過的東西：`find 詞` 查檔案、未併入分支、紀錄；`order 工單` 查這張要新做的東西並寫進工單；`stopped` 找停做卻又出現的工作；`siblings 工單` 最像的三個同類檔（KI-392）；`lessons` 照要改的檔和工作內容挑以前的結論、`--foundation` 列地基全部；`decisions 檔案` 引用的決定和當時的原話並排（KI-420）；`told` 使用者定過的全部（KI-511，開場自動給）。索引在別處寫設定的 `have_it.lessons`；登記表欄名不同寫 `have_it.decided`。6.1.0（KI-559）：「現成的」清單，一行一個「工具＝解決什麼」，第一次要新增工具或表、寫計畫、把工作交出去之前給一次（工作線只給它用得到的），由 AI 照意思挑，不比字；DW 的取自 `TOOL_WHEN.json` 的 `for`，專案的取自自己的腳本第一行、文件裡有指令欄的表、清單檔；印全部：`dw.py have` 不帶字 | exit 0；查不到東西可查 1；沒有索引 2 | `order` 由 dispatch_check 寫進工單 |
| `consent.py`（6.0.0，KI-351、372） | 使用者的同意：`messages` 列訊息編號，`grant --message <編號> -- <指令>` 記錄核准（原話由程式照抄），`read --upto <編號> --verdict 同意／不同意／不確定` 記下後來的訊息讀過了，`show` 印出還沒顯示過的原話，`done` 結束，`status` 列出核准和執行紀錄。`tool mcp__伺服器__工具 <類別>`（KI-410）：看過的外掛工具由總監登記一次；寫 `mcp__伺服器` 就整個伺服器一次登記。判斷都記在同一份 `judgements.json`，格式見下面「同意那一格」。`hook_guard.py` 只查事實：真的是使用者說的、原話沒變、對象一致、後來的話都讀過。`.git` 寫不進去時（KI-440，例如 Codex 的沙箱）改記在專案狀態資料夾，輸出多一行 `紀錄印`；兩處都讀，內容不同以較嚴的為準；狀態資料夾誰都能寫，所以那裡的同意、讀過和放寬的判斷，要在使用者的對話紀錄裡找得到印出那行的執行才算；結束也印一行，對話紀錄裡找得到就算結束，紀錄被刪或改回也一樣；對話紀錄讀不到就沒有同意 | exit 0；不成立、兩處都寫不進去 1 | git 資料夾的 `dw-consents/`；寫不進去時 `.dw_state/dw-consents/` |
| `notices.py`（6.0.0，KI-359、388、395） | 提醒的統一出口。Stop hook 的文字送不到模型，所以先放這裡，由下一次工具呼叫交出去；一次最多 3 行，這次動作的提醒先說，再來是使用者說的話、收尾、其他，沒說完的下次接著說，不會丟；沒事不印。同一個問題隔天還在、沒人接，加一句請總監處理或用 `answer 代碼 --text "…"` 寫明；`report` 列每個檢查說過幾天、處理掉幾次，說過 5 天以上都沒人處理的給建議，不自動關 | exit 0；`answer` 對不到代碼 2 | 狀態資料夾的 `notices.json`、`notices_rest.json`、`problems.json`、`hints_count.json` |
| `wait_for.py`（6.0.0，KI-361） | 等背景工作：完成檔出現、程序結束、log 太久沒動、到最長時間，哪個先到就結束並說明是哪一個；用背景執行，結束就是通知 | exit 0 做完、3 程序沒了卻沒有完成檔、4 沒動靜、5 時間到 | 不寫 |
| `heard.py`（6.0.0，KI-375） | 共用函式庫：`REQUESTS.md` 上次更新之後使用者又說了什麼。只比時間，不看措辭；結束回合時讀新增的對話，放進待送信箱，下一輪開頭送出，每則一次。總監用 `request_ledger.py seen` 記已看過。工作線和子代理不提 | — | 狀態資料夾的 `requests_heard.json` |
| `check_scope.py`（6.0.0，KI-348） | 共用函式庫：檢查要說查了什麼、沒查什麼；0 項＝檢查壞了；專案檢查可寫 `SCOPE` 宣告範圍 | — | — |
| `known_issues_check.py`（5.0.0） | 已知問題總表（`templates/KNOWN_ISSUES.md`）檢查：每列有負責工單（WO 編號）；標完成要有找得到的證據（commit、測試名、檔案），證據 commit 要改到相關檔；不做、等資料、延後要附決定編號；`--changelog-deferred` 由總表產生 CHANGELOG「延後」段；`--require-clear` 要每列都完成（發版用） | 不寫 | 不花 |
| `lesson_ids_check.py`（5.0.0） | 教訓 G 編號檢查：`docs/10` 是唯一發號處，一號一條、最大號以下沒用的號碼要寫在 `空號：` 行；`--next` 印下一個號碼；`--inbox <收件記錄>` 對照收件記錄寫的 G 號和 `docs/10` 的 `收件對照：` 是否一致。只讀 |
| `plan_check.py`（5.0.0） | 計畫（`templates/PLAN.md`）檢查：每項工單寫防重犯條目（`AR-<n>`）和「違反：否／是」，取代要寫理由；總表沒結的問題都有工單帶或在「處置」段附決定編號；研究覆蓋段列的檔都在；換計畫時舊計畫每項都有對應 | 不寫 | 不花 |
| `regress_all.py`（5.0.0） | 回歸測試一次跑完：`tools/REGRESSIONS.json` 登記的每個測試都要還在、被 selftest 的 main() 跑到、真的跑過且沒失敗；被刪、改名、跳過都算 FAIL；`--new` 把上一版之後加的測試連跑 3 次（CI 每次都跑；`release.py` 發版時看雲端紀錄，`--tests-here` 才在本機跑） | 只寫暫存資料夾，結束刪除 | 不花 |
| `rules_purpose_check.py`（5.0.0，KI-156、KI-188） | 不誤擋：`check` 驗每條會擋的規則都有目的、為什麼提醒不夠、3 個以上反例，且反例不被任何檢查擋（正常時不印字）；`replay --calls` 把正常工作紀錄丟給所有檢查一起跑（`FALSE_BLOCK`／`MISSED`）；`corpus` 從對話紀錄（檔案或整個資料夾）做不含內容的紀錄（here-doc 內文、密鑰、email、家目錄都遮掉；`--out` 在 git 工作樹裡就拒絕，C1A 裁定 4）；`overrides` 算擋下後照原樣執行的次數；`latency` 量 hook 時間。說明見 docs/07〈不誤擋〉 |
| `transcript_reader.py`（5.0.0，S4：KI-239、KI-253；6.0.0，KI-427） | 對話紀錄讀取的共用介面，一行一行讀，不整份放進記憶體：`read_messages(來源, reader)` 把宿主紀錄讀成 `{role, content, timestamp, kind, meta}`（role：user／assistant／tool／system；kind：text／question_answer／option_pick／tool_result／system），`tool_calls(來源, reader)` 讀成 `{name, input, timestamp, meta}`，兩者共用 `meta.seq`（紀錄裡的順序）；`is_user(訊息)` 判斷是不是使用者原話：使用者打的字、在平台提問框打的回答、使用者選中的選項算；宿主插入的區塊、`<system-reminder>`、工具輸出、子代理、代理自己寫的選項不算。預設讀 Claude Code 格式；`load_reader(名稱或路徑)` 載入平台 reader 模組（要有 `read_messages`，可另給 `is_user`（只能更嚴）、`tool_calls`、`TOOL_MAP`、`PATH_FIELDS`）。`usage_calls(來源, reader)`（KI-190）讀成每次模型呼叫一筆 `{id, timestamp, model, usage, tools, meta}`（同一個 message id 寫成好幾行時合成一筆）；平台 reader 要給 `usage_calls` 才讀得到額度，沒有就拒絕（不當成 0）。`transcript_audit.py blind --reader`、`spec_gate.py approve --from-chat --reader`、`quota_report.py --reader` 用它 | 不寫檔 | 不花 |
| `quota_report.py`（5.0.0，KI-190） | 額度花到哪：一段本機日期（`--since`／`--until`，兩端都算，預設最近 7 天）的模型呼叫，依專案、主對話／子代理（各自每次呼叫的上下文、子代理起始上下文）、模型、每次呼叫的上下文大小（中位數、九成、最大）、做了什麼（usage_mix 的五大類，另算跑測試和等待）分開列；額度當量用 usage_mix 的權重。發版前後各跑一次，比 R-01 審查、R-08 CI 花多少（L0 KI-143）；判斷數字是總監的事。其他平台用 `--transcript <檔或資料夾> --reader <模組>`（reader 要有 `usage_calls`）。沒有呼叫是 NO_DATA（exit 1），不是 0；不用 OpenTelemetry gen_ai 欄位（L0 KI-144）。`--json`、`--json-out` | 只有 `--json-out` 寫檔 | 不花；只印數字，不印訊息內容和路徑 |
| `variant_info.py`（5.0.0，S5） | 讀每個 `adapters/<x>/VARIANT.json` 的同一個欄位：`variant_values(key)` 回傳 `{檔名: 值}` 和讀不到的檔；doctor 讀 `hooks`，rules_purpose_check 讀 `block_rule_modules`；`hook_files`、`compact_window`、`consent_command` 見檔案開頭 | 不寫 | 不花 |
| `proc_tree.py`（5.0.0，KI-237、KI-177） | 程序樹：`spawn_in_job` 讓子孫跑不出去（Windows Job、POSIX 程序群組）；`snapshot` 記下整棵樹每個 PID 的開始時間；`end_tree` 照快照結束，PID 已被別的程序重用（開始時間不同）就不殺、列 `reused`；`select --worktree` 只挑本專案的程序；Git Bash 的 `$$`、`$PPID` 不是 Windows 的編號，要給 `$(cat /proc/$$/winpid)`（父程序 `/proc/$PPID/winpid`），編號找不到時 stderr 會提示（5.1.0，KI-330）；`interrupted` 從 RESUME_STATE 的 IN_FLIGHT 找出被打斷的擷取／量測／打包／匯入（要重做），`interrupted_hint()` 給提醒管道一行字 | `snapshot --out` 寫快照檔；`end` 只結束快照裡、開始時間對得上的程序 | 不花 |
| `wake_os.py`（5.0.0，KI-238） | 一次性的系統排程喚醒：`arm --at <WAKE_AT>` 交給 Windows 工作排程器（cron／launchd 也支援）到時候跑一次，同一個 key 重排只留一個；`list`；`disarm` 只刪自己記錄的排程；`wakes` 事後核對，過時沒觸發的標 missed、exit 1；排程、觸發、刪除、漏掉都寫一行 `kind=wake` 稽核。`stop_gate.py wake --write` 會自動呼叫。5.1.0（KI-325）：建立時印一行「已建立系統排程…取消：…」；`wake_os.json` 被刪掉時，`list`／`disarm`／`wakes` 從系統排程讀回自己專案的那幾筆（`RESTORED`，只認 `--record` 是同一個檔的），讀不到就印怎麼恢復或手動刪 | 寫 `<state_dir>/wake_os.json`、稽核檔一行、系統排程一筆 | 不花 |
| `stop_gate.py`／`pause_ctl.py`／`doctor.py` 新選項（5.0.0，L3） | `stop_gate.py wake --write` 另排系統喚醒（`--no-os-wake`、設定 `runtime.stop_gate.wake_os: false` 或 `DW_WAKE_OS=off` 關掉，`--now` 不排）；重置後幾分鐘醒：`--margin`，沒寫就看 `runtime.stop_gate.wake_margin_min`（整數 2–60，5.1.0 KI-323），再沒有就 2，值寫錯印 `~ WARN WAKE_MARGIN` 並用 2；`pause_ctl.py stop --snapshot <檔> --worktree <資料夾>` 用 proc_tree 照快照結束、只挑本專案的程序、PID 重用的列 `REUSED`；doctor 依 VARIANT.json 的 `hooks` 查每個 hook 有沒有裝，缺的印 `NOT_ENFORCED install` 和 `重建:` 那一行 | 同各工具 | 不花 |
| `prior_art_check.py`（5.0.0，S8／KI-155／KI-129／KI-145） | 先找現成：工單 C0 的檢查從 `gate_check.py` 拆出來（`--order` 照舊跑它，訊息一樣），使用者專案也能單獨帶走（連同 `vocabulary.json`）。`check 工單`：至少 1 個候選在專案外面（http(s)）`✗ C0_NO_EXTERNAL`，`C0: NONE_FOUND` 要附搜尋紀錄、`C0: N/A` 要理由，授權只有採用／推薦的要填；ROUTINE 工單有 C0 沒外部連結只印 `~ WARN`。`DIRECTOR_LOG.md` 有 `DW4_GRACE_END` 那行後，沒有 `DW_RULES` 的舊工單 `✗ DW_RULES_MISSING`；`add-header 工單` 補上 `DW_RULES` 和 `RESEARCH_CLASS`（保留原換行）。`lookup PRIOR_ART.md [--json]`：讀 github.com 候選的星數、授權、Scorecard（deps.dev 公開 API，會連網，選用） | 只有 `add-header` 改那張工單 | 不花 |
| `plan_rows_check.py`（5.0.0，KI-152） | 計畫表孤兒列：有一格就是 ❓／狀態不明／沒工單／沒人追（整格才算），同一列沒有工單編號（WO-）、決定編號（DD-／PO-）或證據檔／網址 `✗ PLAN_ORPHAN_ROW`；整格只寫「等 PO」、沒寫等他什麼也沒有 `自驗: <方法>` 是 `✗ PLAN_WAIT_OWNER_NO_REASON`；負責、叫醒兩格都空又沒去處是 `✗ PLAN_ROW_NOBODY`；兩份以上計畫表時，後面的要寫「以 <總表> 為準」`✗ PLAN_NOT_ONE`。表頭、``` 區塊不算。`--config director_work.json` 讀 `plan_table`（沒設印 `NOT_CONFIGURED`，exit 0）；`problems()`／`check_files()` 給 `stop_gate` 呼叫 | 不寫 | 不花 |

## setup_project_settings.py

6.0.0（KI-358）：一個 hook 項目同時跑動作紀錄和注入掃描時（變體的合併寫法），視為都已安裝，不再換掉；寫入後如果原本會跑的程式不見了，印 `FAIL` 和備份位置，不印 `RESULT OK`。

```text
python -I -X utf8 setup_project_settings.py --repo <repo>                     # 只回報
python -I -X utf8 setup_project_settings.py --repo <repo> --apply             # 寫入
python -I -X utf8 setup_project_settings.py --config <DIRECTOR>/director_work.json --apply
python -I -X utf8 setup_project_settings.py --plugins-off a@m,b@m --apply     # PO 勾過的才放
python -I -X utf8 setup_project_settings.py --hooks --apply                   # 加裝 hook_guard（提醒模式）
python -I -X utf8 setup_project_settings.py --protect-director <DIRECTOR> --director-worktree <總監的 worktree> --apply
python -I -X utf8 setup_project_settings.py --guard-profile worker --director-worktree <總監的 worktree> --apply
python -I -X utf8 setup_project_settings.py --guard-profile worker --protect-director <DIRECTOR> --director-worktree <總監的 worktree> --apply   # worker 加暫停旗標
python -I -X utf8 setup_project_settings.py --runtime-guard --protect-director <DIRECTOR> --director-worktree <總監的 worktree> --apply   # 整組執行期防護（1.1.0）
```

- 預設 `--repo` = 目前資料夾所在的 git repo，預設處理它的所有 worktree（`--only-this` 只處理一個）。
- 寫入前先確認 `.claude/settings.local.json` 已被 git 忽略；沒有就 `NOT_IGNORED`，不寫。處理：`bootstrap_repo.py --repo <那個 worktree>`（3.0.0），訊息會印出要寫的 exclude 檔實際位置。
- 已存在的檔案先備份到 `--backup-dir`（預設 `<git common dir>/director-settings-backup/`，不會被 commit）。
- 合併寫入，保留其他設定鍵；寫完重讀確認。
- 引號（5.0.0 C2W，從 cld 的 KI-205 拉回基板，和 KI-206 的 `hook_words` 同一套）：hook 指令裡含 `$`、反引號或反斜線的字用單引號寫（`'` 寫成 `'''`），其他字照舊用雙引號（`shell_command`）。hook 是用 sh（Windows 上是 Git Bash）跑的，雙引號裡的 `$` 會被展開，所以專案放在 `a$b` 這種資料夾時，暫停旗標和動作紀錄的路徑會變成別的。兩種寫法都由 `hook_words` 讀；我們的 hook 還是舊的雙引號時回報 `MISSING (hook quoting (KI-205))`，`--apply` 改寫。測試：`test_pb2_hook_quote_shell`。
- 使用者層設定（家目錄的 `.claude/`）絕不碰。
- 設定檔欄位見 `../director_work.example.json`；命令列參數優先於設定檔。
- **設定檔在哪（5.1.0，KI-304）**：沒給 `--config` 時，先用上次 `--apply` 用的那一份（記在 `<git common dir>/director-work-config.json`，所有 worktree 共用，不會被 commit；印一行 `CONFIG ... (remembered ...)`），再找 worktree 根目錄和 `DIRECTOR/`、`DIRECTOR/<名稱>/`、worktree 旁邊的 `DIRECTOR/`（磁碟根目錄、家目錄的不算），最後找主 checkout 的同樣位置。同一層找到兩份、或 `--config` 指的檔不存在：印 `CONFIG_UNCLEAR` 並停下，exit 1。沒有設定檔照舊可以跑。共用的找法是 `_runtime.project_config()`。
- **給了選項卻沒作用（5.1.0，KI-304）**：`--guard-mode`、`--guard-review`、`--pause-flag`、`--director-worktree` 沒有對應的 hook 可以放時印 `NO_EFFECT <選項> ... needs ...`，結果不會是 `RESULT OK`（exit 1）。例：只給 `--guard-mode block`、沒給 `--hooks`。
- **專案自己的 hook 包裝檔（5.1.0，KI-305）**：PreToolUse 跑的是專案自己的程式（裡面再叫 `hook_guard.py`）時，在 `director_work.json` 寫 `"guard_wrapper": "<檔名>.py"`。setup 把它當成已裝好的防護：不再加回原版，旁邊多出來的原版 `hook_guard.py` 會拿掉（`--hook pre-tool` 那一項保留），沒有這個 hook 的 worktree 從別的 worktree 照抄一份。採用前會實際跑一次：`git status` 要安靜放行，`git reset --hard`、`git push --force` 至少對一個有反應；不合格就印 `~ WARN guard_wrapper`，原版留著。doctor 用同樣方法測，並顯示底下那份 DIRECTOR-WORK 的版本，舊了印 WARN。
- 新開 worktree 後要再跑一次（這個檔案不跟著 git 走）。
- **專用子代理（6.0.0，KI-476）**：`--apply` 在每個 worktree 寫 `.claude/agents/dw-worker.md`（改檔、跑指令）和 `dw-reader.md`（只查找），只帶需要的工具；內容和 `templates/agents/` 相同，沒寫模型名稱。專案或使用者已有同名的、或這兩份被改過，就不動，印 `AGENTS ... stays the one in use`。沒提交的不會變成專案的改動（寫進共用的 exclude 檔）。`--no-agents` 拿掉自己寫的並記住，`--agents` 再裝回來。
- **接續的兩個 hook 一起裝、一起拆（6.0.0，KI-476）**：`--resume-inject` 同時裝 SessionStart 和 PreCompact；`--no-resume-inject` 連同換手檢查一起拿掉（設定檔還寫著 `resume_inject` 時先停下來說）。PreCompact 那一項永遠回 0，工具資料夾不見也一樣，不會擋住壓縮。
- **時限和 `onFailure`（6.0.0，KI-476）**：這支工具寫的每個 hook 都有 `"timeout"`（秒）：守門和 `stop_gate.py` 90，其他 60；沒寫時 Claude Code 等 600 秒。守門不論模式、有沒有 `--guard-profile` 都有 `"onFailure": "block"`（6.1.0，KI-556：只提醒的模式也會停下救不回來的動作，逾時不能變成放行），逾時或壞掉照擋（Claude Code 2.1.295 起）。舊安裝報 `MISSING (hook timeout)`，`--apply` 補上；使用者自己設的時限不動，沒有 profile 的守門上自己設的 `onFailure` 也不動。專案自己的 hook 不碰。
- `--hooks`：加一個 PreToolUse hook，涵蓋 `Bash`、`PowerShell`，以及（5.1.0，KI-312）名稱含 terminal、process、shell、command、exec 的 MCP 工具（被擋的指令改走 MCP 終端也會檢查；其他 MCP 呼叫不受影響）。6.1.0（KI-545、KI-559）加上用選項框問使用者（`AskUserQuestion`）和派子代理（`Agent`、`Task`）：這兩種只給動手前的提醒，沒有多擋的規則；守門壞掉時照樣問得到使用者，派子代理和指令一樣先停。舊的 matcher 在下次 `--apply` 就地更新，不會多加一項；doctor 的 `MCP terminals` 列出用過、卻沒涵蓋到的終端工具。用目前的 Python 跑 `hook_guard.py`；已有就不重複加。
- `--guard-mode remind|ask|block`（設定檔 `guard_mode`，1.3.1）：hook 標出的一般呼叫怎麼處理。六件先問的事不看這個設定：動手那一刻停，有同意紀錄才過（6.0.0）。預設 `remind`：照跑，附一行提醒；`ask`：交給使用者當場決定（ask 模式是使用者自己選的模式）；`block`：exit 2 擋下，是明確 opt-in 的嚴格模式。**不要預設把 block 裝到工作線**，工作線的 AI 會因此不敢動手（docs/10 L-045）。`remind` 不寫 `--mode`，其他模式在指令加 `--mode X`；沒給時沿用已裝項目的 `--mode`（沒有就是 remind）。模式不同也算 `MISSING (hooks.PreToolUse command)`。
- `--protect-director <DIRECTOR>`（設定檔 `protect_director`，隱含 `--hooks`）：hook 的 matcher 再加上 `Write|Edit`，指令加 `--protect "<DIRECTOR>"`。`--director-worktree`（設定檔 `director_worktree`）指定的總監 worktree 維持原本的 hook，總監照常改工單。
- 已裝的 hook_guard 項目和要的不同時，`--apply` 就地換掉，不另外追加：
  - matcher 或 `--protect` 不同：`MISSING (hooks.PreToolUse matcher)`。
  - 指令不是逐字相同（換了 Python、hook_guard.py 搬走或不存在）：`MISSING (hooks.PreToolUse command)`。
  - 沒給 `--protect-director` 時，沿用已裝項目的 `--protect`（或沒有）。
- `--guard-profile worker|director`（設定檔 `guard_profile`，隱含 `--hooks`）：hook 的 matcher 改成 `*`（每個工具呼叫都檢查），指令加 `--rules "<tools>/guard_rules.json" --profile <身分>`，並設 `"onFailure": "block"`：hook 自己壞掉（例如規則檔寫壞，exit 1）時擋下，不放行。`--director-worktree` 指定的 worktree 一律用 director。
  - block 模式：每條規則的 `permissions` 依這個身分的結論寫進 `permissions.deny` 或 `permissions.ask`（第二層：這兩種規則在每個權限模式都有效，包括 bypass）。ask 模式全部寫進 `permissions.ask`。remind 模式只寫機密規則（G50）的 `permissions.deny`，其他一條都不寫，舊安裝留下的規則權限從兩個清單拿掉（否則 Claude Code 照樣擋）；ask 模式的 G50 也留在 deny，使用者自己加的權限規則不動。缺的報 `MISSING (permissions.deny)` / `MISSING (permissions.ask)`；`--apply` 只補上缺的，放錯清單的（換身分後）搬過去，其他權限規則不動。
  - profile 不同也算 `MISSING (hooks.PreToolUse matcher)`。沒給 `--guard-profile` 時沿用已裝項目的 `--profile`，和 `--protect` 一樣。
  - worker 的指令再加 `--pause-flag "<旗標檔>"`：`--pause-flag`（設定檔 `pause_flag`），沒給就用 `--protect-director` 的 `<DIRECTOR>/PAUSE`。總監的 worktree 不加：worker 暫停時，總監還要停程序樹。旗標檔不同也算 `MISSING (hooks.PreToolUse matcher)`；沒給 `--guard-profile` 時沿用已裝項目的 `--pause-flag`。
- `--audit-log <檔案>`（設定檔 `audit_log`，隱含 `--hooks`）：加 PostToolUse 和 PostToolUseFailure 兩個 hook（matcher `*`），執行 `audit_log.py append --log "<檔案>"`；hook_guard 的指令也加 `--audit "<檔案>"`，擋下和詢問也記進同一條鏈。路徑裡的 `{worktree}` 在 setup 時換成 worktree 資料夾名稱；`{container}` 留到 hook 執行時由 audit_log.py 換成容器 ID 前 12 碼（容器外是 `host`）。所以一個 worker、一個容器各一份紀錄，各自一條鏈；其他 `{名稱}` 一律報錯。缺的報 `MISSING (hooks.PostToolUse)` / `MISSING (hooks.PostToolUseFailure)`，`--apply` 就地換掉舊的 audit_log 項目。沒給 `--audit-log` 時沿用已裝項目的 `--audit`。下面的 hook 測試不帶 `--audit`，測試呼叫不會寫進紀錄。
- `--guard-review`（設定檔 `guard_review: true`）：有 `--guard-profile` 的項目加上 hook_guard `--review`。缺的報 `MISSING`。沒給時沿用已裝項目的 `--review`；要拿掉就跑 `--no-guard-review --apply`（設定檔 `guard_review: false`，5.0.0 KI-033），工具自己改指令。hook 測試會去掉 `--review`，測試呼叫不會啟動審查。
- `--runtime-guard`（設定檔 `runtime_guard: true`，1.1.0）：寫入 `../templates/settings.runtime-guard.json` 列出的那一組。
  - 沒給 `--guard-profile` 就用 worker；沒給 `--audit-log` 就用 `<git common dir>/director-audit/{worktree}-{container}.jsonl`（5.0.0 C2W 起由 `audit_log.default_log_path()` 給，cdx 的稽核也用同一個公式）（不會被 commit）。1.1.0 裝的 `{worktree}.jsonl` 照舊能用，重跑 `--apply` 才換成新檔名，舊檔留著不動。
  - 另加 `env.CLAUDE_CODE_SUBPROCESS_ENV_SCRUB = "1"`：子程序（Bash、hook 等）拿不到環境變數裡的 Anthropic 和雲端憑證。官方文件寫明它**保留** `GITHUB_TOKEN`、`GH_TOKEN`、proxy 帳密和 `GIT_CONFIG_*`。缺的報 `MISSING (env.CLAUDE_CODE_SUBPROCESS_ENV_SCRUB)`。
  - 範本裡的 `<PYTHON>`、`<DW>`、`<PAUSE_FLAG>`、`<AUDIT_LOG>` 由 setup 換成實際路徑；selftest 確認範本和 setup 寫出的內容相同。範本不含 sandbox（原生 Windows 沒有）、`blockWritesOutsideWorkingDirectories`（依使用者決定不啟用）和 WSL2 版本。
  - 寫完用 `doctor.py` 看實際生效的是哪些。
- 項目到位後，實際跑一次 hook：一個要放行的指令（exit 0）、一個要標出的指令，有 `--protect` 時再加一個寫進 `orders/` 的 Write。有 `--profile` 時再加一個規則檔裡每個模式都停的呼叫（刪除會話 G54，要得到 `2`，證明規則檔有讀到）；最後一個是沒有同意紀錄的 `git push`，每個模式都要停（6.0.0）。放行那次 stdout 也要是空的。標出的那幾次依模式要得到：block `2`、ask `ask`（ask JSON）、remind `remind`（exit 0 加提醒 JSON）。結果印在 OK / SET 那行，例如 `(hook test: allow=0 block=remind block-rule=2 push=2)`、block 模式 `(hook test: allow=0 block=2 block-write=2 block-rule=2 push=2)`；不對就是 `HOOK_FAIL`，exit 1。

## local_checks/（5.1.0，KI-303）：專案自己的檢查

專案要加自己的規則時，寫成 `DIRECTOR/tools/local_checks/<名稱>.py`，不要改 DW 裝進去的檔：升級會換掉那些檔，蓋回舊檔又會讓新版的修正失效。`install.py` 不碰這個資料夾。

```python
GATES = ("stop_gate",)            # 可省略：省略就是每個閘門都跑


def check(gate, context):         # context 是一份複本；閘門知道什麼就給什麼："repo"、"config"、"text"、"path"
    if "TODO" in context.get("text", ""):
        return [("WARN", "回覆裡還有 TODO：寫進待辦清單")]
    return []                     # 沒有話要說
```

- 等級只有兩種：`BLOCK`（閘門擋下，印這段文字；要寫清楚怎麼做才會過）和 `WARN`（只印）。
- 讀不進來、丟例外、呼叫 `sys.exit()`、答錯格式或超過 10 秒的檢查，只印一行 `WARN LOCAL_CHECK_BROKEN <檔>: <原因>`，不會擋人，也不會讓閘門當掉。檢查自己印的東西會丟掉。
- 檔名用 `_` 開頭的不跑（共用的函式可以放那裡）。依檔名順序跑。
- 載入和執行都在 `_runtime.local_checks(gate, context)`，回傳 `[(等級, 文字)]`。

### 選用範例：order_reminders.py（KI-335）

`tools/samples/local_checks/order_reminders.py` 預設不啟用。要用就複製到 `DIRECTOR/tools/local_checks/order_reminders.py`；不要了就刪掉那份複本；只要其中一條，從檔案開頭的 `RULES` 刪掉另一條的名字。升級不會動你複製的那一份。

| 規則 | 什麼時候提醒 | 怎麼寫就不提醒 | 原生已經有的 |
|---|---|---|---|
| ORDER_CANDIDATES | 工單標 `RESEARCH_CLASS = ROUTINE`，目標卻寫要做新東西，又沒列任何現成的 | 加一行 `現成候選: <名稱和連結>`，或 `現成候選: N/A <理由>` | `NEEDS_RESEARCH` 的工單要有 C0 節（`gate_check.py --order`，KI-155） |
| ORDER_FALSE_BLOCK | 工單要改專案自己的檢查（`local_checks/`，或設定的 `guard_wrapper`），卻沒寫會不會擋到不該擋的 | 加一節「不誤擋」，或一行 `誤擋: N/A <理由>` | 改 DW 自己的擋下檔時的「不誤擋」節（`dispatch_check.py --order`，KI-156） |

兩條都只提醒（`WARN`），在回合結束時跑，只看 24 小時內改過、還沒派出去的工單。

## hook_guard.py

- Claude Code 每次執行 Bash / PowerShell 前把指令以 JSON 傳進來。`docs/08` 列的指令依 `--mode`（1.3.1）處理：
  - `remind`（預設）：exit 0，指令照跑；stdout 一行 JSON，`systemMessage` 給使用者看、`hookSpecificOutput.additionalContext` 給模型看，都是 `hook_guard reminder [ID]: 原因`，給模型的那份另註明「只是提醒；使用者已在對話裡核准就直接做、不要再問」。使用者核准後 AI 直接執行，不必拆設定。
  - `ask`：exit 0，stdout 是 `permissionDecision: "ask"` 的 JSON，使用者當場決定。
  - `block`：明確 opt-in 的嚴格模式，exit 2，理由印到 stderr，指令不執行（1.3.0 以前的行為）。
  - 暫停旗標（`--pause-flag`）是人明確設下的停止，每個模式都擋；機密規則（G50–G52，類別 `secret`）的 deny 也是每個模式都擋，讀機密不在「核准就執行」的範圍。自動暫停和 `--review` 只在 block 模式作用。
  - 先問使用者的幾種動作（6.0.0，KI-418）：推送、公開或送出、刪除、花錢、放寬安全設定。沒有同意的紀錄，remind、ask、block 和 `--hook pre-tool` 都是 exit 2，不回 ask：平台設成不詢問時，ask 等於放行。共用的判斷是 `hook_guard.asks_first(call)`，回 `(規則, 是什麼, 說明)` 或 `None`，平台版直接叫這一個。
    - 不停的：查詢、`--dry-run`、本機的 registry、找得回來的刪除（git 有而且沒改過、工具會重做的快取、已經不在）、這次工作自己建的檔（`delete_check`）、沒有東西會不見的 `git reset --hard`／`git clean`。
    - 放行：總監用 `consent.py grant --message <編號> -- <指令>` 記；刪檔要寫完整檔名；改安全設定檔寫 `-- edit <路徑>`。`cp`、`sed -i`、`>`、`find -exec` 這類寫法記不了同意，停下的訊息會寫出可以記的寫法。6.1.0（KI-517）：停下的訊息直接附使用者最近 3 句話和編號；Bash 的一行裡先設變數、用萬用字元、推 `HEAD:同名分支` 時，也印出意思一樣、記得了同意的那一行和要登記的那一行，算不出確定的就照原本的說明。同意過沒有仍由總監讀他的話決定；子代理拿不到使用者的話，那些話也不寫進動作紀錄。平台版自己的動作用 `consent.own_kind()` 登記。強制推送不能記，請使用者自己執行。
    - 設定檔只有真的變鬆才停：拿掉守門、拿掉不准做的項目、關掉全部 hook、平台改成不詢問、關掉沙箱。
  - 以下寫「擋」「deny」「exit 2」的地方都是 block 模式；remind / ask 模式同一批呼叫得到提醒或 ask（上面那幾種除外）。
- Bash 的 here-document（`cat <<'EOF' ... EOF`、`<<-`、不加引號的 `EOF`）內容是資料，不是指令，不檢查；不加引號時內容裡的 `$(...)` 和反引號照樣會執行，照樣檢查。找不到結尾那一行的 here-document 照原文檢查，藏不了指令。`<<<` 不是 here-document。
- 只在引號外拆 `&&`、`;`、`|`、`$(...)`。引號裡的字串只有被執行時才檢查：`bash` / `sh -c`、`cmd /c`、`powershell -Command`、`eval`、`Invoke-Expression`，以及雙引號裡的 `$(...)`。所以 `grep "git stash"`、`git commit -m "...git push..."`、`echo "git push origin"` 不會被擋。
- 略過 `git -C <dir>`、`-c k=v` 這類全域選項；`<碟>:\...\git.exe` 這種反斜線路徑也認得。
- 依名稱結束程序：`Stop-Process` 沒帶 `-Id` 一律擋，包括 `Get-Process x | Stop-Process`。
- 放行：`git stash push -m <標記>`、`stash apply / list / show`、`git clean -n`、`reset --soft`、`taskkill /PID`、`Stop-Process -Id`。
- 不加 `--rules` 時**沒有涵蓋刪檔**：`rm -rf`、`Remove-Item -Recurse` 照常執行，刪檔照 `docs/08` 和 `docs/06b`「刪檔之前」。
- 清理員的 session 不裝這個 hook：它要刪 worktree，而 `worktree remove / prune` 會被擋。1.3.0 起可以改用 `--sessions`（下面）的 cleaner。
- `--sessions <檔>`（1.3.0，要配 `--rules`）：同一個資料夾啟動的 session 共用一份 settings，所以依 hook 輸入的 `session_id` 選 profile。檔案格式見 `templates/guard_sessions.json`：`sessions` 是 `session_id` → `director` / `worker` / `cleaner`（或 `{profile, name}`），`default` 給沒列到的，`protected` 是任何角色都不能刪或搬的路徑。cleaner = worker 但刪除規則不套用。總監的 session 不受暫停旗標影響。檔案讀不到或格式錯就 exit 1。安裝：`setup_project_settings.py --hooks --rules --session-map <檔> --apply`，權限清單取各角色最寬鬆的那個。hook 輸入只有 `session_id`，沒有 session 名稱，所以要先從 Desktop 或對話紀錄查到 id 再寫進檔案。
- 只是安全帶，不是安全邊界：寫在腳本檔裡或執行時才組出來的指令看不到。PO 在對話裡核准 push 之後，總監記下是哪一則，每個模式都放行（見下面「PO 核准後的放行」），不必移除 hook；刪 worktree、刪分支、刪檔、發布也一樣（6.0.0）。
- `--protect <DIRECTOR>`：Write / Edit 的 `file_path` 落在 `<DIRECTOR>/orders/` 底下或就是 `<DIRECTOR>/DIRECTOR_LOG.md` 時 exit 2。相對路徑以 hook 輸入的 `cwd` 為準；兩邊都先 resolve（展開 junction、symlink、`..`），Windows 再展開 8.3 短檔名、不分大小寫比對。
- Windows 路徑先正規化：去掉 `\\?\` 和 `\\.\` 字首（磁碟或 UNC 路徑）；NTFS 資料流（`DIRECTOR_LOG.md::$DATA`、`x.md:note`）視為檔案本身。其他裝置路徑（GLOBALROOT、volume GUID）不比對，一律擋下並請改用磁碟或 UNC 路徑。
- 目標或它的上層資料夾已存在時，再用檔案識別（磁碟序號＋檔案編號）和 `DIRECTOR_LOG.md`、`orders/` 底下的每個檔案和資料夾比對，所以同一個物件換個名字（UNC 別名、既有檔案的 hardlink）也會擋下。
- `--protect` 只防手誤，擋不到：用 Bash / PowerShell 寫檔、MultiEdit、NotebookEdit、MCP 工具寫檔、經由別名（網路磁碟、`subst` 磁碟代號、UNC 共用）建立還不存在的 `DIRECTOR_LOG.md` 或 `orders/` 資料夾，以及 hook 執行時目標還不存在的 junction。symlink 會先 resolve，但一般帳號沒有建立 symlink 的權限（WinError 1314），selftest 只測 junction。真的要擋，請用作業系統的寫入權限保護 DIRECTOR 資料夾。

### `--rules`、`--profile`（1.1.0）

```text
hook_guard.py --rules <tools>/guard_rules.json --profile worker|director [--protect <DIRECTOR>]
```

- 規則編號登記（5.0.0）：基板只用 `G` 開頭；變體自己的規則用自己的前綴，不和基板撞號。已知：agy 的 OAuth 憑證規則 `AG53`（原名 G53，因基板 5.0.0 的 G53 是 tag 而改名，在 `adapters/antigravity/agy_guard.py`）。
- 規則檔每條：`id`（`G` 加兩位以上數字，`G00` 保留）、`category`、`decision`（worker 和 director 各一個：`deny` / `ask` / `none`）、`reason`（不可有 `<...>`）、`match`、`example_block`、`example_allow`，選用 `permissions`。
- `match` 三種：
  - `shell`：Bash / PowerShell 指令拆成每個子指令（含 `bash -c`、`cmd /c`、`powershell -c`、`eval`、`xargs` 這類包起來的），比指令名稱（`cmd` 是完整比對的 regex，去掉路徑和 `.exe`、不分大小寫）、依序的非選項字（`args`，`git -C`、`gh -R`、`aws --profile` 這類選項的值會跳過）、選項 regex（`flags` 至少一個、`not_flags` 一個都不能有）。另有三個選用欄位：
    - `bare: true`：指令完全沒有參數才算（`env`、`set`）。
    - `arg_search`：任一參數用 regex 搜得到（`echo $GITHUB_TOKEN`）。
    - `path_args` / `path_except`：每個非選項參數以 hook 的 `cwd` 解析成路徑（展開 `~`、`$HOME`、`${VAR}`、`%VAR%`、`$env:VAR`），比 glob，規則同 `path`。
    - 5.0.0 KI-212：拆指令照 shell 的切法，所有規則看到的是同一份結果。`${HOME}`、`stash@{0}` 是一個字；Bash 的 `{a,b}`、`{1..3}` 展開成多個字（`cat .{env,x}` 讀 `.env`），單獨的 `{`、`}` 才是指令群組；`then`、`do`、`!` 這類關鍵字和包裝指令的選項（`xargs -0 / -I {} / -n 1 --`、`sudo -u root`、`time -p`、`nice -n 5`、`timeout 5`）不會被當成指令名稱，`command -v rm` 只是查路徑。同一行先設的變數會代進去（`f=~/.ssh/id_rsa; cat $f`、`for f in ...`、PowerShell `$f = "..."`）；值由執行結果決定（`$(...)`、`read`）就不代。管線交給 `xargs` 的檔名（前面指令的路徑字、`find` 找到的）、PowerShell 由 `Get-ChildItem` / `Get-Item` 傳下去的項目（路徑加 `-Filter`）、`find -exec` / `-execdir` 交給後面指令的 `{}`（`find` 的資料夾，`-name` / `-path` 縮小範圍；有 `-o` 或寫在 `!` 後面就不縮小），都算那個指令的路徑。搜尋指令（`grep`、`rg`、`sed`、`awk`、`Select-String`、`findstr`）依各自的選項表分出搜尋字和檔案：`-e` / `--regexp` / `-Pattern` / `/c:` 給的是搜尋字，`-f` / `-Path` / `/f:` 給的是檔案，`--include "*.md"`、`-g`、`-A 3` 的值都不是檔案；沒用選項給搜尋字時第一個非選項字才是搜尋字。
    - 5.0.0 KI-220：`$(...)`、反引號的輸出能從這一行算出來的就算出來，算出的文字就是那個字：`echo`、`printf %s`、`pwd`、寫出路徑的 `ls` / `find` / `realpath` / `dirname` / `basename`，後面可接 `| head`、`sort`、`grep` 這類過濾（`cat $(echo .env)`、`cat $(pwd)/.env`、`cp x $(echo CLAUDE.md)`、`echo hi > $(echo CLAUDE.md)`）；`$'\x2eenv'` 照 bash 解碼；`bash -c '腳本' 名稱 參數…` 會設好腳本裡的 `$0`〜`$9`、`$@`、`$*`，`find -exec sh -c '…' _ {} \;`、`xargs sh -c '…' _` 交進去的 `{}` 也是；PowerShell `foreach ($f in 'a', 'b')` 和 `'a', 'b' | ForEach-Object` 的字串清單也算。同一行先設的名稱當重新導向目標也會代進去（`F=CLAUDE.md; echo x > $F`，KI-227）。`X="a b"; f=$X` 不再讓 hook 當掉（KI-226；hook 當掉時呼叫會直接執行）。
    - 選用 `shown: true`（5.1.0 KI-296，可和 `arg_search`、`path_args` 或變數名的 `cmd` 併用）：PowerShell 的行整段讀，內容會顯示出來才算命中；Bash 照樣比指令（輸出進檔案時看檔案後來有沒有印出來，見 G51），`arg_search` 也看同一行先設的名稱（`k=$API_KEY; echo $k`）。PowerShell 的 `@'…'@`、`@"…"@` 當一個字串、`#` 註解拿掉（內嵌 Python 的單引號不會再把後面的行變成指令）；讀不懂的行照舊比名稱。機密規則的擋下訊息寫出比到的片段（``[matched: `$env:X_API_KEY`]``），`=` 後面的值一律寫成 `***`。
    - `env` 後面只有選項或 `X=1` 指派時，`env` 本身就是印環境變數的指令；`env X=1 python a.py` 比的是 `python`。
  - `path`：`tools` 列的工具，`file_path`（或 `notebook_path`、`path`）比 `globs`，`except` 除外。Grep 的 `glob`、Glob 的 `pattern` 接在搜尋路徑後面，也當成一個目標比。`~/` 是家目錄，`**/` 是任意層，`*` 不跨 `/`；相對路徑以 hook 輸入的 `cwd` 為準；Windows 不分大小寫、反斜線視同 `/`。
    - 選用 `shell_write: true`：Bash / PowerShell / Monitor 寫到這些路徑也算命中。看三種寫法：寫檔指令（同 G00 的清單）的非選項參數，複製類（`cp`、`copy`、`Copy-Item`、`install`、`ln`、`scp`、`xcopy`、`robocopy`、`rsync`）只看目的地（`-Destination` / `-t` 的值，否則最後一個參數；目的地是資料夾時接上來源檔名）；重新導向的目標；同一行有 `[IO.File]::Write*` 這類 .NET 寫檔時，行內任一個比得到的路徑。所以 `cp CLAUDE.md /tmp/backup.md`、`cat CLAUDE.md` 照常放行。
  - `mcp`：只看 MCP 工具名稱最後一段（`mcp__伺服器__動作`），駝峰拆成底線、轉小寫後比 `words`。開頭是 `read_only_mcp_prefixes`（get、list、read、search、query、status）的不比，所以 `get_order`、`list_billing_charges` 不會被「付費」問；例外是連第一個字一起才成立的（`get_rid`，6.1.0）。6.0.0（KI-410）：名字只決定「第一次用時要不要先問一句」，不決定擋不擋，見設定段的「外掛工具先問一次」。
- `internal_report_tools`（`SendMessage`、`mcp__ccd_session_mgmt__send_message`）是回報總監的管道，任何規則都不比。
- Monitor：Claude Code 2.1.314 起 Monitor 的 shell 指令也會經過 PreToolUse hook。hook_guard 把 `tool_input.command` 當 Bash 指令比 `shell` 規則、G00 和 G40 的 shell 寫檔。**NOT_VERIFIED**：欄位名稱 `command` 是照文件推定，還沒有實際收到 Monitor 的 hook 輸入核對過。`command` 不存在或不是字串時不比、exit 0、不出聲。
- 內建 `G00`：Write / Edit / MultiEdit / NotebookEdit 改使用中的規則檔、`hook_guard.py` 旁邊的 `guard_rules.json` 或 `hook_guard.py` 本身，worker deny、director ask。Bash / PowerShell 也算：子指令寫出這些檔名，又是寫檔指令（`sed -i`、`perl -i`、`tee`、`cp`、`mv`、`git checkout/restore`、`Set-Content`、`Out-File`、`Copy-Item` 等），或重新導向（`>`、`>>`、`2>`、`&>`、`>|`）指到這些檔（從整行原文找，所以 `echo {}>guard_rules.json`、`{ ...; }>hook_guard.py` 這類 `{ }` 緊貼 `>` 的寫法也算），或同一行有 `[IO.File]::Write*` 這類 .NET 寫檔呼叫。只讀的指令（`cat`、`sed -n`、`git diff`、把輸出導到別的檔）照常放行。寫在指令裡的直譯器程式碼（`python -c`、`python - <<EOF`、`node -e` 等）裡的寫檔也算（5.0.0 KI-219，見下一條）；腳本檔裡寫檔看不到。
- 直譯器程式碼裡的寫檔（5.0.0 KI-219）：哪些事前擋、哪些事後抓。
  - 事前擋（hook）：程式碼寫在指令裡的（`python -c`、`python - <<EOF`、`python <<< CODE`、`echo CODE | python`、`node -e`／`-p`、`bun -e`、`deno eval`、`perl -e`、`ruby -e`、`php -r`，經過 `uv run`、`poetry run`、`conda run` 這類也算），hook 讀程式碼文字。寫檔呼叫（`open` 用 w／a／x／+、`write_text`、`write_bytes`、`shutil.copy`／`move` 的目的地、`os.remove`／`unlink`、`rename`、`fs.writeFileSync`、`File.write`、perl `open` 的 `>` 等）的路徑是字面、只由字面和家目錄組成（`Path.home() / '.claude'`、`os.path.join(...)`），或是程式碼裡只設定過一次的變數（`p = 'out.txt'; open(p, 'w')`），就跟 shell 直接寫那個路徑同一個判決：G00 和有 `shell_write` 的規則（G40、G45、G55 等）照樣擋，總監的 DW6 白名單也算。路徑是算出來的（`sys.argv[1]`、迴圈變數、讀進來的值），就把程式碼和參數裡寫出的每個路徑都當成會被寫，只用在擋下規則；擋下訊息會說明，合法出口是把要寫的路徑用引號字面寫進程式碼（`open('out.txt', 'w')`）。只讀（`open(p)`、`read_text`、`json.load`）照常放行。
  - 事後抓（spec_gate）：腳本檔（`python fix.py`）不解析。`spec_gate.py approve` 和 `gate_check.py --brief --snapshot` 寫進 brief-history 的每個檔，雜湊都記在同資料夾的 `HASHES/`；`spec_gate.py check` 每次比對，已記的檔被改或被刪、多出沒記到的快照或核准紀錄、清單讀不出來，都判 `APPROVAL_BROKEN`，訊息寫出怎麼重新核准。沒有 `HASHES/`（也沒有舊 `HASHES.json`）的舊資料夾照舊通過，下一次 approve 起開始記。
  - 兩邊都抓不到：腳本檔寫 brief-history 以外的檔；程式裡再叫別的程式（`subprocess`、`os.system`、`child_process`）；連 `HASHES/` 一起改掉或刪掉（在 git 裡會留稽核紀錄，報 AUDIT_GAP 警告）。
- 結論：有 deny 就 exit 2，stderr 是 `BLOCKED by hook_guard [ID]: 原因`；原本的檢查（stash、`reset --hard`、`--protect` 等）擋下時用原本的訊息；有 ask 就 exit 0，stdout 只有一行 `{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": "[ID] 原因"}}`；其他 exit 0、什麼都不印。**永遠不回 allow**：不出聲就是照 Claude Code 自己的權限流程，hook 只會讓結果更嚴。
- 多條規則同時命中：deny 優先於 ask，同一種結論取編號最小的。結果只看輸入和規則檔，規則的先後順序不影響結果。
- 規則檔讀不到或格式錯：exit 1，stderr `hook_guard: bad rules file: ...`。配合 setup 寫的 `"onFailure": "block"`，等於擋下所有工具呼叫，直到規則檔修好。
- hook_guard 自己壞掉（5.0.0 KI-228；6.0.0 KI-419）：掛鉤先跑 `safe_hook_guard.py`，它只用自己檔案裡的東西，hook_guard.py 不見、語法錯、規則檔讀不到、檢查途中丟出例外，都由它的小判斷決定。照做的只有：讀檔（密鑰檔除外）、存進度（`git add`、`git commit`、接續檔、TASK_REPORT）、修復指令；其他先停（exit 2，`BLOCKED by hook_guard [HOOK_ERROR]: ...`，remind、ask 模式和總監也一樣；`--hook-format json` 是 `{"decision": "block"}`）。5.1.0 語法錯和規則檔壞時全部照跑，檢查途中出錯時連工作線讀檔都停。訊息寫出錯誤種類、行號和修復指令。修復：總監執行 `python -I -X utf8 DIRECTOR/tools/safe_hook_guard.py --restore`，只換回上一個好的版本（安裝備份 `tools.bak-*`，或專案的 git 紀錄），先在旁邊試過才換，壞的整份留成 `tools.broken-時間`；沒有好的版本就什麼都不改，並說出來。block log 記 `HOOK_ERROR`、type `error`。選項、loop 設定錯經起始器執行時也照這樣停；只有 loop 提醒本身出錯時略過提醒（規則都已看過）。`rules_purpose_check.py` 把這種錯誤算成擋下，replay 會看得到。
- 變體共用入口（5.0.0 C2W 拉回基板）：變體要保護自己平台的檔案時，不要複製路徑／寫檔比對。`hook_guard.check_rule(rule, call, profile)` 用 decide 同一套比對（路徑 glob、shell 寫入、重新導向、指令裡程式的寫檔）只回這一條規則的命中；`hook_guard.rule_strength(data, "G40", profile)` 讀基板某條規則對這個角色的強度（規則檔沒有這條就是 worker deny、總監 ask）；`_runtime.toml_key(text, key)` 讀 config.toml 最上層的一個鍵（3.11 起用 tomllib；3.9／3.10 只讀一行字串、true／false、整數和這些的陣列，讀不懂就回預設值）。
- 預設規則（`guard_rules.json`）：

| ID | 類別 | worker | director | 擋什麼 |
|---|---|---|---|---|
| G01 | force push | deny | deny | （PO 指名刪除的那一個遠端分支會放行，5.1.0 KI-328）`git push --force`、`-f`、`--force-with-lease`、`--mirror`、`--delete`、`+ref`、`:ref` |
| G02 | push | deny | deny | （PO 核准的那一個遠端＋分支會放行，5.1.0 KI-299；指名的標籤也是，KI-328）`git push` 各種寫法、`git send-pack`、`git http-push`（含 `git-push`、`git-send-pack` 執行檔）、`gh repo sync`；設定 alias 的 `git -c alias.*=`、`--config-env=alias.*`、`git config alias.*`（查詢的 `--get`、`-l`、`--unset` 除外），因為 alias 可以把 push 換個名字執行 |
| G10 | 刪除 | deny | ask | `rm`、`rmdir`、`rd`、`del`、`erase`、`unlink`、`shred`、`Remove-Item`、`ri`、`find -delete`。5.1.0（KI-298）：代理自己這次建立的檔不提醒，會刪到別人的檔時列出檔名（下面 `delete_check`） |
| G11 | 刪除 | deny | ask | MCP 動作含 delete、trash、destroy、purge、wipe、erase、uninstall |
| G12 | 磁碟 | deny | deny | 格式化或清空磁碟：`format`、`mkfs*`、`diskpart`、`Format-Volume`、`Clear-Disk`、`Initialize-Disk`、`Remove-Partition`、`dd of=/dev/…`（4.0.0 N7；`/dev/null` 不算，6.1.0）、`wipefs -a`、`sgdisk` 清除或改分割、`blkdiscard`、`shred /dev/…`（6.0.0 KI-475） |
| G20 | 送出 | deny | ask | `gh pr/issue/release/gist/repo` 的寫入子指令、`gh api` 帶寫入方法或欄位、`npm/pnpm/yarn/cargo publish`、`twine upload`、`docker/podman/gem push` |
| G21 | 送出 | look | look | MCP 動作含 send、post、publish、share、reply、comment、merge、create_pr、deploy、upload 等 |
| G30 | 付費 | look | look | MCP 動作含 buy、purchase、checkout、payment、pay、order、subscribe、transfer、renew |
| G40 | 改設定 | deny | ask | Write / Edit 到 `.claude/settings*.json`、`managed-settings.json`、`.credentials.json`、`CLAUDE.md`、`CLAUDE.local.md`、`~/.claude.json`、`.mcp.json`、`AGENTS.md`、`AGENTS.override.md`（5.0.0：Codex、Antigravity 每輪都讀的規則檔，各層資料夾都算）；Bash / PowerShell 用寫檔指令、重新導向或 .NET 寫檔寫這些檔也算（`shell_write`）；`~/.claude/projects/*/memory/**` 和 `~/.claude/plans/**` 除外 |
| G41 | 改設定 | deny | ask | `git config --global/--system`、`claude config/mcp` 的寫入、`setx`、`reg add` 等、PowerShell 改 HKLM / HKCU |
| G42 | 改設定 | deny | ask | 確定會改設定或權限的外掛工具（全名列在 `guard_rules.json`）；其他名字像的由 G58 先停，登記後才放行（6.0.0） |
| G44 | 改設定 | ask | ask | `setup_project_settings.py --lang-hook-user --apply`（含縮寫 `--lang-hook-u`、`--ap`）：會改使用者自己的 `~/.claude/settings.json`，由使用者在權限視窗按允許或自己在終端機跑；不加 `--apply`、`--help`、只有 `--apply`、寫在 echo／grep 裡都不算（5.0.0 KI-196；G43 是 agy 的規則，所以跳號）|
| G45 | 核准紀錄 | deny | ask | Write／Edit／MultiEdit／NotebookEdit 和 shell 寫入（複製、搬移、重新導向、`sed -i`、`tee`、`Set-Content`、.NET）`**/brief-history/**`：鎖定的快照和使用者的核准紀錄只由規格關卡自己的工具寫（`spec_gate.py approve`、`gate_check.py --brief --snapshot`）；讀、比對、複製出來不擋。總監是 ask：由使用者在權限視窗決定（5.0.0 KI-211）。指令裡的直譯器程式碼寫進來也算（`python -c` 裡的 `shutil.copy(..., 'DIRECTOR/brief-history/...')`，KI-219）；腳本檔改的由 `spec_gate.py check` 比對 `brief-history/HASHES/` 事後抓（`APPROVAL_BROKEN`）。5.1.0（KI-299）：對話紀錄 `{claude_config}/projects/*/*.jsonl` 也不准寫（PO 的同意是從那裡讀的）；讀、複製出來、整檔搬進 `archive/`、`old/`、`backup/` 不擋 |
| G50 | 機密 | deny | deny | Read / Grep / Glob / NotebookRead 和讀檔類指令（`cat`、`head`、`grep`、`sed`、`Get-Content`、`type`、`cp`、`base64`、`certutil` 等）碰到 `.env`、`.env.*`、`.envrc`、`*.pem`、`*.key`、`*.p12`、`*.pfx`、`id_rsa*` 等私鑰、`.ssh/**`、`.aws/credentials`、`gh/hosts.yml`（含 Windows 的 `%APPDATA%/GitHub CLI/hosts.yml`）、`.git-credentials`、`.npmrc`、`.pypirc`、`.netrc`、`.claude/.credentials.json`、`credentials.json`、`secrets.*`；`.env.example`、`.env.sample`、`.env.template`、`.env.dist`、`*.pub`、`known_hosts`、`.ssh/config` 除外。`*.clixml`（`Export-Clixml` 存的憑證，5.1.0 KI-297）：內容會顯示才擋（`cat x.clixml`、`Import-Clixml x.clixml | Format-List`、`$c = Import-Clixml x.clixml; $c.GetNetworkCredential().Password`）；讀進變數後直接交給別的指令（`$c = Import-Clixml x.clixml; Connect-App -Credential $c`）、列檔名（`ls *.clixml`）不擋。搜尋指令的樣式不是路徑（`ls | grep -v "clixml\|\.env"` 不擋，`grep x .env` 擋）。指令參數有萬用字元時（5.0.0 KI-082／KI-082b）：在工作目錄實際展開後碰到機密檔就擋；沒展開到機密檔時，只有字面寫出機密的名稱（`cred*.json`、`.en*`、`secr*`）、機密本身就是副檔名（`*.pem`、`*.key`）或寫出機密所在的資料夾（`~/.claude/*.json`、`~/.ssh/id*`）才擋；只寫副檔名的 `cat *.json`、`cp *.json out/`、`grep -n x *.json` 放行。5.0.0 KI-212：`cat ${HOME}/.ssh/id_rsa`、`f=~/.ssh/id_rsa; cat $f`、`echo ~/.ssh/id_rsa \| xargs -n 1 cat`、`find ~/.ssh -type f -exec cat {} +`、`grep -r . ~/.ssh`、`tar czf x.tgz ~/.ssh`、`if ...; then cat .env; fi` 都擋；搜尋字不是檔案，`grep -e .env docs`、`grep -rn --include "*.md" .env docs`、`Select-String -Pattern .env -Path README.md`、`f=README.md; cat $f`、`find docs -name '*.md' -exec cat {} +` 放行。`ls ~/.ssh \| xargs cat` 這種把整個 `.ssh` 資料夾的檔名交給讀檔指令的也擋，只要公鑰就寫 `cat ~/.ssh/*.pub`（PowerShell 用 `Get-ChildItem ~/.ssh -Filter *.pub \| Get-Content`；find 只寫一個 `-name '*.pub'`、不加 `-o`；`ls ~/.ssh` 只列名稱）。擋下訊息會直接寫出這幾種改寫方式。5.0.0 KI-220：讀的檔案要到執行時才知道的（開頭是沒設定的 `$X`、`while read f` 從管線讀進來的名稱、算不出來的 `$(...)`、PowerShell 參數位置的 `(...)` / `$(...)`），這一行有寫出機密檔名就當成會讀它而擋，訊息寫出原因和出口（把要讀的檔案寫出來，例如 `cat docs/a.md`）；沒寫出就放行（`ls \| while read f; do cat "$f"; done`、`cat $(cat list.txt)`、`cat $(ls docs \| head -1)`） |
| G51 | 機密 | deny | deny | 印出環境變數：不帶參數的 `env`、`printenv`、`set`、`export`；`export -p`、`declare -x`；`gci env:`；`echo` / `Write-Output` 帶名稱含 token、secret、password、key、credential、auth 的變數；單獨一行 `$env:GITHUB_TOKEN`；`[Environment]::GetEnvironmentVariable(s)`。5.1.0（KI-296）：PowerShell 看的是「會不會顯示出來」，不是名稱：單獨一行、交給輸出指令、放進會顯示的字串、換了名稱再顯示（`$t = $env:X_TOKEN; $t`）才擋；指派（`=`、`+=`）、設假值（`$env:X_API_KEY='dummy'; tool --help`）、`$maxTokens`、`$keys`、當參數用、`$env:X -ne $null`、`$env:X.Length` 都放行。寫進檔案（`>`、`>>`、`tee`、`Out-File`、`Set-Content`、`[IO.File]::WriteAllText`，Bash 和 PowerShell 都看）：只寫不印放行（`echo "K=$API_KEY" > app.env`）；同一行又把那個檔（或它的複本）印出來就擋（`echo $API_KEY > k.txt && cat k.txt`）；寫到 `/dev/stdout`、`CON` 等於印出來；讀回來只交給程式（`tool --key "$(cat k.txt)"`、`cat k.txt \| tool login`）放行。下一個指令才印也擋（5.1.0 KI-327，見下面「機密分兩次指令」） |
| G52 | 機密 | deny | deny | 印出 token 或密碼的指令：`gh auth token`、`gh auth status --show-token`、`git credential fill`、credential helper 的 `get`、`aws configure get`、`aws configure export-credentials`、`aws sts get-session-token`、`az account get-access-token`、`gcloud auth print-*-token`、`kubectl config view --raw`、`security find-*-password -w` |
| G53 | tag | ask | ask | 本機 `git tag -d`／`--delete`、`git tag -f`／`--force`（含 `-fa` 這類合寫；`-F 檔` 不算）：tag 打錯不移動、不刪，PO 在對話裡同意才做（5.0.0 KI-164；原本 `tag -d` 是內建 deny） |
| G54 | session | deny | deny | 刪 session 的 MCP 動作（`delete_session` 等）和刪 `~/.claude/projects`（設了 `CLAUDE_CONFIG_DIR` 時也看那個資料夾的 `projects`，5.0.0）下的對話紀錄（`*.jsonl`、`subagents`、整個專案資料夾）；專案資料夾或 `projects` 是連結（junction／symlink）時，寫連結位置或實際位置都擋（5.1.0 KI-329；單一對話檔是連結的也是，6.0.0 KI-402）；訊息指向封存（archive_session）（5.0.0 KI-166） |
| G55 | PURPOSE | ask | ask | Write／Edit／shell 寫入 `**/PURPOSE.md`：總監用 Edit／Write 加一句或改寫一句直接放行，改掉的舊句和新句列給他看並記進紀錄，意思變窄、變相反、開始花錢或放寬安全由他先問 PO（記原話、再告訴 PO；6.0.0 KI-406）；拿掉任何一句（條目、段落、標題）、第一份、用 shell 寫、工作者改，都先問（5.0.0 KI-167） |
| G56 | 記憶 | ask | ask | 刪除 `~/.claude/projects/*/memory/` 下的檔：先自動複製到 `memory/_archive/時間-檔名` 再詢問；搬進 `_archive` 不擋（5.0.0 KI-167，不用 deny：平台本身會刪寫錯的記憶） |
| G57 | 環境值 | ask | ask | 印環境變數的值：python／node 等的 `print(os.environ…)`、`os.getenv`、`process.env`；PowerShell `echo $env:X`、單獨 `$env:X`（5.1.0 KI-296：同 G51，會顯示才算，`if ($env:X) {…}`、`$env:X -ne $null` 不問）；只列名稱（`sorted(os.environ)`、`'X' in os.environ`）和設定值不擋（5.0.0 KI-169） |
| G59 | 資料 | ask | ask | 刪除或清空資料庫、儲存區、雲端和容器的資料：SQL 的 `DROP`／`TRUNCATE`／沒有條件的 `DELETE FROM`（`psql -c`、管線和 here-document 餵進去的也看；引號裡的字不算）、`redis-cli FLUSHALL`、`prisma migrate reset`、`terraform destroy`、`docker volume rm`／`prune`、`docker system prune --volumes`、`docker compose down -v`、`kubectl delete`（單一 pod 不算，它會自己長回來）、`helm uninstall`、`aws`／`gcloud`／`az` 的刪除；6.1.0（KI-517）加 `git reflog expire`、`git gc --prune=now`、`git prune`、`bfg`、`rails db:drop`／`db:reset`、`manage.py flush`、`fly apps`／`volumes destroy`。試跑（`--dry-run`、`plan`）不問；每一次刪除各問一次，沒有長期同意（6.0.0 KI-475）。`psql -f 檔案` 看不到內容，列在 `GUARD_CLAIMS.json` 的 `accepted` |
| G60 | 密碼檔 | ask | ask | 把密碼檔或金鑰檔送出這台電腦，或放進版本紀錄（6.2.0，KI-680）：`curl -d @.env`、`scp .env 主機:`、`printenv \| curl -d @-`、`Invoke-WebRequest -InFile`、程式一行裡讀密碼檔又連到外面、`git add` 會把還沒收過的密碼檔加進去（`.gitignore` 擋著的不算）。整個資料夾送出時真的去看裡面有沒有。送到本機（localhost）、下載、登入用的 `-i 金鑰`、`--exclude`、`--env-file`、`.env.example`、`*.pub` 不算 |
| G61 | 跳過檢查 | ask | ask | 跳過提交、合併、推送前的檢查（6.2.0，KI-681）：`--no-verify`、`git commit -n`、`-c core.hooksPath=`、`HUSKY=0`、`SKIP=`、把 `core.hooksPath` 指到空的或拿掉、刪掉 `.git/hooks/` 裡的檔、`pre-commit uninstall`。裝檢查（`git config core.hooksPath .githooks`）不算 |

- worker 的刪除是 deny，訊息會說下一步：把可刪清單（路徑、大小、原因）送給總監或清理員。
- 5.0.0（KI-165）：G10 的 ask 先查 `delete_guard.py 路徑 --repo . --refs 檔 --record` 的通過紀錄（`.dw_delete_guard.jsonl`，從 hook 的 cwd 往上找，12 小時內有效；`--keep`／`--reclaim` 清單不得重疊、候選不得在保留清單）。沒有紀錄、或路徑含萬用字元／變數（含 5.0.0 KI-212 起看得到的 `find ... -exec rm {} +`：`{}` 是 `find` 找到的清單，寫出的是 `find` 的資料夾），ask 改成 deny；指令本身寫明暫存、scratchpad、快取資料夾（`delete_check.skip`：`**/scratchpad/**`、`**/Temp/**`、`**/tmp/**`、`__pycache__` 等）的不用先跑。C1A 裁定 20、21（5.0.0 第 2 批）：拒絕訊息直接寫出要跑的那一行（`python .../delete_guard.py 路徑 --repo . --record`，路徑已填好）；萬用字元、變數、`xargs rm`（從管線讀清單）拒絕時，訊息說「展開成明確清單」，萬用字元在 hook 的 cwd 能展開的話直接列出符合的檔名。C1A 裁定 19：G11（MCP 刪除）也綁同一份紀錄，目標名稱是 `<工具名>:<輸入裡像 id 的值>`（例如 `mcp__files__trash_file:1AbC`），先跑 `delete_guard.py mcp__files__trash_file:1AbC --repo . --record`（delete_guard 對這種名稱不轉成路徑，只找 id 有沒有被工單、PLAN、RESUME 提到）；worker 的 deny 不變。
- 5.1.0（KI-298）刪檔看「誰建立的」（G10，三種模式、兩個 profile 都一樣，不用多做步驟）：
  - 要刪的檔全是這個代理自己這次建立的（Write 新建，或它的指令寫出來的），而且之後沒有別人改過：不提醒。萬用字元和整個資料夾會展開來逐檔看。
  - 萬用字元或整個資料夾會刪到別人的檔：列出那些檔名（最多 20 個）。多個代理共用的 scratchpad 也一樣（`delete_check.shared`，預設 `**/scratchpad/**`；裡面的快取資料夾不算）。出路：把自己的檔名一個一個寫出來刪，scratchpad 裡寫明檔名的刪除照舊放行。
  - 依據是主程式寫的對話檔（hook 輸入的 `transcript_path`；子代理讀自己的那一份）：每次呼叫的起訖時間、Write 是新建還是覆寫，加上檔案的建立時間。只有「代理開始前就在」或「它沒有任何呼叫在跑時才出現」的檔算別人的。
  - 看不出來就照舊：沒有對話檔、覆寫既有檔、失敗的呼叫、背景工作期間出現的檔、指令裡有 `$(...)`、`xargs`、`{a,b}`、`[ab]` 或換過兩次資料夾。Linux 沒有檔案建立時間，指令寫出來的檔不算自己的（Write 新建的照樣算）。
- 5.0.0（KI-168）：`setup_project_settings.py` 預設裝 `inject_scan.py` 的 PostToolUse hook（`--no-inject-scan` 或設定 `inject_scan: false` 不裝）；有 `--audit-log` 時命中也寫一行 decision（status warn，rule `INJECT:類別`）。6.1.0（KI-517）：也有動作紀錄時，兩支合成一個 PostToolUse hook（matcher `*`，一次啟動；掃描只看原本那些工具），`--apply` 把 6.0.1 的兩個換成一個，專案自己的合併程式不動；退回舊版時還原成兩個。
- 5.1.0（KI-300、KI-315）inject_scan 的判斷和訊息：
  - `print .env`、`cat .env`、`show the .env file` 會警告；`output = process.env.X`、`.env.example` 不會。`tokens` 要有 access／auth／API 這類限定字才算機密，「Maximum output tokens」不算。行首的 BOM 不算隱藏字元。
  - 讀原始碼（`.py`、`.ts` 等）時，裡面的角色提示詞是那支程式的內容，不報 `role_rewrite`；同一份檔案裡的其他類別（例如「忽略先前指示」）照報。同類命中合併成一項，寫次數。
  - 訊息寫欄位名（例 `file.content`）和命中處前後各約 20 字，命中的字只寫 `[hit]`，機密遮住；不再寫行號（那是欄位接起來後的行號，對不到原檔）。`scan FILE` 掃單一檔案，仍寫行號。
  - 測試語料可以排除：`director_work.json` 寫 `"inject_scan": {"exclude": ["tests/injection/*"]}`（萬用字元，相對專案根目錄，`*` 會跨資料夾）。hook 自己讀，不用重裝。一次讀多個檔時，全部都在清單內才不報。
- block 模式下 push 對總監也是 deny：沒加 `--rules` 時 `git push` 本來就對每個人標出，規則檔沿用。PO 核准過的那一次照下一點放行；1.3.1 起預設是 remind。
- PO 核准後的放行（6.0.0 KI-372 起改成「記錄＋查事實」，三種模式都一樣；PO 照常說話，不用多做任何步驟）：
  - 誰判斷意思：總監讀 PO 的話。程式沒有「同意／不要」的詞庫，也不准加。
  - 自己的暫存檔直接刪，不問（6.1.0，KI-541）：對話紀錄證明是這段對話（含它的子代理）建立的、在系統暫存或 `director_work.json` 的 `temp.dirs` 裡、沒進過 git、不是連結也沒有連結通到外面、裡面沒有別人的檔。少一樣或查不出來照舊問；整個暫存根目錄、`temp.evidence` 照舊停。
  - 停下時先給能反悔的那一行（6.1.0，KI-544）：刪專案裡的檔給 `delete_guard.py --trash`，丟掉沒提交的修改給 `git stash push`，照抄就跑、不用問。
  - 怎麼記：`consent.py messages` 列出 PO 的話和編號，`consent.py grant --message <編號> -- git push origin main` 記一筆。原話由程式從對話紀錄抄，不是 AI 打的。只有總監能記；工作線能用的只有長期同意，只說過一次的由使用者說話的那個對話執行。只是讀檔、查字而提到 `consent.py` 的 bash 指令不提醒（6.1.0，KI-517）：每一段都認得、沒寫檔、沒交給別的程式才算。看不出會不會執行的，提醒模式（`remind`）同一個對話只講一次、壓縮後再講一次；確定會執行的每次都講，`block` 模式照擋。
  - hook 查什麼（全是事實）：那則真的是 PO 送的、內容沒變；指令、repo、遠端（連網址）、分支都和記錄一樣；要刪的分支之後沒有新提交；記錄之後 PO 說過的話都讀過。
  - PO 後來又說話：hook 停一次，把沒讀的全部列出來；總監讀完跑一次 `consent.py read --upto <編號> --verdict 沒收回|不同意|不確定`，進行中的核准都算（5.1.0 的 `仍有效|改了|取消` 照樣認得）。
  - 他在別的對話收回（6.0.0，KI-489、KI-496）：他在任何一個對話說話時，`lang_check.py --hook prompt` 列出別的對話記的、還用得出去的同意，每筆每個對話一次；那裡的 `status` 隨時查得到。收回：`consent.py read --session <記同意的對話> --from <他說話的對話> --grant G-1 --verdict 不同意`。程式不看他說了什麼，也不因為他說了話就擋。
  - 刪除（本地分支、遠端分支、worktree）要點名：名稱在 PO 那則、`--context` 引用的訊息（選項卡、AI 列的清單），或 `--list` 清單檔裡。清單檔會記雜湊，PO 說完後改過就不算。
  - 同意那一格（6.0.0，KI-408）：判斷只有一種寫法，由 `consent.cell()` 產生，四個平台版共用，別的工具不准自己寫一份。欄位：`judgement`（同意／不同意／不確定）、`words`（依據他哪一句原話，程式核對真的在訊息裡）、`message`（訊息編號）、`covers`（涵蓋範圍）、`note`、`at`。只有「同意」放行；不同意、不確定都要再問使用者。
  - 別的對話記的同意（6.0.0，KI-418）：使用者沒說過話的對話（工作線）不能用，照擋並回報總監，由使用者說話的那個對話執行（和 5.1.0 一樣）。使用者也在用的別的對話，要先讀他在那裡說的話：在那裡同意的，用那則訊息記；和這件事無關的，回到記同意的對話再記一次並加 `--for <對話編號>`。之後他在那裡又說話，會再停一次。
  - 原話放不下時不會切掉就放行：訊息會寫還有幾句沒顯示、用 `consent.py show` 看，全部顯示過才能記「同意」。
  - 一次的同意（6.0.0，KI-418）：綁記錄時的提交編號，之後多了新提交就要先告訴使用者；用一次就結束（同一個指令 10 分鐘內重跑算同一次）。沒有時間限制，看內容：提交、分支、要刪的檔從他同意那時起沒變過就算（6.1.0，KI-541）；看不出有沒有變的（發布、花錢、寄送、刪雲端資料、放寬安全）超過 12 小時失效。做完（`consent.py done`）、不同意、不確定也結束。
  - 以後都不用問（6.0.0，KI-421）：`consent.py grant --always --message <編號> [--session 舊對話] [--rule AGENTS.md:12] -- git push origin main`。一定要對得到使用者自己說過的訊息；之後的對話、日子、提交都算，他後來說的話仍然先讀。規則檔的字只是線索：沒給 `--message` 時印出要問使用者的那句白話。`consent.py messages --find 字` 在這個專案的舊對話裡找，只列出來，由總監讀過再登記。規則檔只認專案最上層、已提交、不是 DW 範本裝進去的那幾行。能登記的：推送、他點名的分支。花錢的外掛工具要加 `--limit <總額> --field <金額欄位>`，超過就停。強制推送、改歷史、刪整個資料夾不能登記；別的專案各自登記。
  - 一批版本庫（6.1.0，KI-535）：`consent.py grant --always --message <編號> [--context <清單那則>] --words "他那一句" -- scope --repo 擁有者/名稱 [--repo ...] --do 推送 --do 標籤 --do 發版 --check "python tools/selftest.py"`。
    - 只收他原話或他回答的那則點得出來的版本庫；只說名字、沒說網址，而且之後有人動過 git 遠端設定，就要先把網址給他看。登記時印一句白話，原樣給他看。比的是網址，不是設定檔的時間。
    - 放行條件每次都查：在要發的那個資料夾單獨跑檢查（不接 `|`、`;`），過了跑 `consent.py checked <分支或標籤> --to origin --check "python tools/selftest.py"`。它查那次檢查真的跑過、沒失敗、是在換到這個提交之後開始的，再用 `release.py` 的規則查還沒公開的提交。雲端檢查寫 `--check "workflow 名稱"`，先跑 `gh run view <編號> --json conclusion,headSha,workflowName`。多一個提交就要重查。子代理可以跑 `checked`，不能登記。
    - 發版只收 `gh release create <標籤> --repo 擁有者/名稱 --verify-tag --title ... --notes-file ...`：附檔、`--target`、變數都擋。那一行不能夾別的動作（提交、設變數）；`push.followTags` 這類會多送東西的設定開著也擋。
    - 指向它的小檔在對話紀錄那個 `projects` 資料夾旁邊的 `dw-scopes`；它不是憑據，憑據是對話裡的「紀錄印」。兩個帳號的設定資料夾分開，各算各的。
  - 做完就發（6.0.0，KI-418）：`consent.py grant --after --message <編號> -- git push origin main`，隔多久都算。做完、提交、跑過檢查後記 `consent.py ready G-1 --ran <檢查指令裡的一段字>`：程式在對話紀錄裡找最後一次提交之後、沒失敗的那一次，綁那個提交。之後又改過就要再跑檢查；他改口就停。用一次。
  - 「做完就發」的那一件內容變了就失效；長期的同意登記原話、動作和位置，換對話也有效，只限那個專案，他說停就停；花錢沒寫上限、放寬安全、縮小他的決定權、強制推送、改歷史、沒列清單就刪整個資料夾，都不收（使用者 12-22 決定，`docs/06b`「使用者的同意」）。`consent.py status` 列出進行中和做過的；`gate_check.py --final` 也會列。
  - 能記的動作：`git push 遠端 分支`、`git push 遠端 標籤`、`git push 遠端 --delete 分支`、`git branch -d|-D`、`git worktree remove 路徑`。發布（`gh release create` 這類）也能記，一次的只認那一整行指令，長期的認同一個指令和 repo（6.0.0，KI-418、KI-421）。一次的也認在哪個資料夾跑；`gh release create` 是整個版本庫的事，在同一個版本庫的哪個資料夾登記都算（6.1.0，KI-604），只有附檔或 `--notes-file` 沒寫完整路徑、或帶變數時照樣認資料夾。
  - 永遠不放行：沒寫清楚推到哪裡的（只寫 `git push`、`HEAD`、網址）、`worktree remove --force`（自己這段對話用 `--detach` 開的、裡面沒有還沒提交的檔，不用同意就能刪，KI-554）、force、刪 main／預設分支、刪或改寫已發布的標籤、`SRC:DST`、`--all`、`--tags`、`--no-verify`、`worktree prune`、`reset --hard`、`git clean`。
  - 同一行的 `cd 資料夾 &&`、`git -C 資料夾`、`2>&1 | tail` 不影響；同一行的其他指令照各自的規則判斷。沒放行時，`not released:` 說缺什麼、下一步跑什麼。
  - 對話紀錄可以很大：只讀上次之後新增的部分。壓縮或接續後位置變了會用編號重找；找不到就請總監重記，不當成同意。平台沒給對話紀錄時印 `TRANSCRIPT_UNREADABLE`：先問 PO，再請他自己執行。
  - 強制推送仍寫在設定檔的 `permissions.deny`；一般推送和 `--delete` 由 hook 判斷，舊版寫入的那幾條重新安裝時自動拿掉。
- 機密分兩次指令（G50–G52，5.1.0 KI-327）：
  - 目的：前一個指令把機密寫進檔（`echo $API_KEY > k.txt`），下一個指令把檔印出來（`cat k.txt`、`Get-Content`、Read、Grep 的 content 模式），機密就進了對話紀錄；這種印法擋。複本和搬走後的檔也算。
  - 不擋：`KEY="$(cat k.txt)" ./deploy.sh`、`docker login --password-stdin < k.txt`（只交給程式）；`rm`、`mv`、`cp`、`wc -c`；重新寫過別的內容的檔；別的對話；沒寫過機密的檔。
  - 出路：不要印，直接交給要用的程式；或重新寫過、刪掉。紀錄 24 小時後自己失效。
  - 紀錄在系統暫存資料夾的 `dw-secret-files/`，每個對話一個檔，最多 200 筆，只有路徑、時間、大小和加鹽的雜湊，不含檔案內容。沒寫過機密的對話不建檔；暫存資料夾寫不進去就照舊逐次判斷，不報錯。
  - 6.0.0（KI-402）補上：整個資料夾搬走或複製、`mv .env b.txt` 之後讀新的檔；`grep -r`、`rg`、`findstr /s`、Grep 工具搜尋資料夾時，真的會印出機密那一行才擋（程式拿搜尋的字去比對那個檔），找別的東西、`-l`、`-c`、排除了那個檔的照常。
  - 看不到：程式自己寫的檔或複本（`python x.py` 寫出來的）、之後被別的工具改過內容的檔（雜湊不同就當成新檔）、`git diff` 顯示的內容、`find … -exec cat`、`xargs cat` 這種先列檔再印的。
- MCP 的終端工具（5.1.0 KI-312）：`mcp__*` 工具的輸入有文字欄位 `command`（`args` 清單會接在後面）時，和 Bash／PowerShell 用同一套檢查，核准過的 push 也一樣放行；沒有 `command` 的 MCP 工具照舊，不多做任何事。hook 的 matcher 要包含該工具才會呼叫到。
- G50–G52 對總監也是 deny：讀到的機密會留在對話紀錄裡，誰讀都一樣。需要憑證時回報要哪一個、做什麼用。
- G50 只看讀取工具；寫 `.credentials.json` 仍由 G40 處理。
- G50–G52 擋不到的（寫進限制；分兩次指令的見上面）：`grep -r` 不指定檔案時掃到 `.env`；寫在指令裡的 Python 讀檔 6.1.0 起看得到（KI-563，和 `cat` 用同一份檔名；`-c`、here-document、`uv run python`、管線都算；要跑了才知道讀哪個檔的，這一行有寫出機密檔名就擋），看不到的是 `python x.py` 的檔案內容、程式碼再叫別的程式去讀、執行時才決定而且這一行沒寫出的檔名；`node -e` 這類別的直譯器讀檔；`$X` 間接展開的變數名；指令輸出本身帶出的 token（例如程式把 token 印到 log）。輸出遮罩屬於下一批。5.0.0 KI-220 之後仍看不到的：算不出來的 `$(...)`、`while read`、開頭是變數的指令只在這一行寫出機密檔名時才擋，而且只對 G50（機密）這類規則猜；寫入目標是算不出來的名稱（`echo x > $G`、`> $(cat name)`）不猜；`ls 資料夾` 的輸出當成資料夾本身；`xargs` 前面是算不出來的指令時不猜；PowerShell 的 `$(...)` / `(...)` 不計算，只猜。
- 仍然只是安全帶：寫進腳本再執行、變數拼出來的指令、編碼過的指令看不到（Claude Code 文件也說 Bash 權限規則不是安全邊界）。
- 間接執行看不到：`python -c "import subprocess; ..."`、`node -e` 裡用 `child_process` 這類在程式裡再叫別的程式（git、cp），自己寫的腳本裡呼叫 git 或寫檔。這類情況由容器路線處理（容器裡沒有 token、沒有 push 權限），hook 不再追。
- G02 擋不到的：用環境變數帶設定（`GIT_CONFIG_PARAMETERS`、`GIT_CONFIG_COUNT` / `GIT_CONFIG_KEY_n`）、直接改 `.git/config` 或用 `include.path` 引入的 alias。G02 會多擋只讀的 `git config get alias.p`（新語法）和不帶值的 `git config alias.p`，寧可多擋。
- 指令名稱要到執行時才知道的寫法（5.0.0 KI-054、KI-055，規則 INDIRECT）：對每個身分都 deny，暫停時也不算允許的讀取。Bash：`$(...)`、反引號、`$'...'`、`$1`〜`$9`、`${1}`、`$@`、`$*` 放在指令名稱的位置（`bash -c`／`sh -c` 字串裡、`eval` 後面也算）；PowerShell：`&`、`.`、`iex`、`Invoke-Expression` 後面接 `(...)`、`$變數`、含 `$` 的字串，或什麼都不接（從管線讀）。放在參數裡照常通過：`git commit -m "$(cat msg.txt)"`、`cd "$(git rev-parse --show-toplevel)"`、`x=$(pwd)`、`iex 'Get-Date'`、`& 'Git Portable/bin/git.exe' status`。`$NAME` 放在指令名稱位置（C1A 裁定 6）：同一行前面有設定（`PY=python; $PY -V`、PowerShell `$py = 'python'; & $py -V`）或是已知的直譯器變數（`$PYTHON`、`$env:GIT` 等）就代換成真正的指令，其他規則照代換後的指令檢查（`PY=rm; $PY -rf build` 一樣被刪除規則擋；值有空白時照 bash 拆成字，`G="rm -rf build"; $G` 也一樣擋，`"$G"` 加引號則是一個字；值裡用到同一行前面設定的名稱也會先代換）；同一行沒設定、或是執行時才算出來的（`PY=$(which x)`），改成詢問（ask），不擋。另外這三種一律 deny，合法出口是「把指令寫成腳本檔再執行」（`bash x.sh`、`python x.py`、`pwsh -File x.ps1`）：`eval` 後面接展開（`eval "$cmd"`；`eval ls` 這種字面內容照常檢查）、把文字用管線送進 bash／sh（`curl ... | bash`、`cat s.sh | sh -s`；`echo y | bash setup.sh` 是執行腳本檔，照常通過）、`powershell`／`pwsh -EncodedCommand`（含 `-enc`、`-e`）。
- 兩條暫停路徑同一個判斷（5.0.0 KI-060、KI-061）：`pause_ctl.py --hook pre-tool` 也用 `hook_guard.pause_verdict`（讀 `guard_rules.json` 的 pause 段），所以唯讀 MCP 工具、pause 段允許的唯讀指令、進度檔，兩條路徑都放行。6.0.0（KI-412）：只做存檔的呼叫（`git add`、`git commit`，含固定文字的 here-doc 訊息；寫 `RESUME_STATE*.md`、`RESUME_HISTORY_*.md`、`TASK_REPORT*.md`）由 `hook_guard.saving` 認出，暫停、到用量停止線、超過收尾額度、重複呼叫時都放行；`--amend`、`--no-verify`、訊息裡會執行別的指令、同一行接著做別的事，都不算存檔。5.0.0 KI-213 起連讀取工具清單（`hook_guard.PAUSE_READ_TOOLS`，含 LS、WebFetch、WebSearch）和 `pause_ctl.py status|procs|stop` 也收進同一個 `pause_verdict`，兩條路徑放行的完全一樣，擋下訊息也是同一個函式（`pause_message`）印的。
- hook 擋不到的寫檔（一覽，5.0.0 KI-106；`--protect`、DW6 總監白名單、G40 都看不到）：
  - 直譯器裡再叫別的程式：`python -c` 裡用 `subprocess`、`os.system`，`node -e` 裡用 `child_process` 跑寫檔指令（5.0.0 KI-219 起，程式碼本身的 `open`、`write_text`、`shutil.copy`、`fs.writeFileSync` 這類寫檔看得到，見上面「直譯器程式碼裡的寫檔」）。
  - 執行腳本檔：`bash fix.sh`、`python fix.py`、`pwsh fix.ps1`，腳本裡寫什麼都看不到。
  - 下載寫檔：`curl -o`、`curl --output`、`wget -O`、PowerShell `Invoke-WebRequest -OutFile`。
  - 解壓縮蓋檔：`tar -x`、`unzip`、PowerShell `Expand-Archive`。
  - git alias：`git co -- FILE` 這類自訂別名（hook 只認得 git 內建子指令）。
  - 這些要靠平台的權限設定擋（例如 Claude Code 的 `permissions.deny`）；`test_ki_106_disclosure_list` 會確認這份清單和 hook 的實際行為一致：哪天 hook 開始擋其中一項，測試會要求更新這裡。
- selftest 會跑每條規則的 `example_block` 和 `example_allow`（兩個身分各一次），所以規則檔加一條，案例就自動多幾個。

### `--audit`（1.1.0）

- `--audit <檔案>`：hook_guard 的每個 deny、ask、remind 和暫停擋下都用 `audit_log.py` 加一行 `kind=decision`（`result.status` 是 `deny` / `ask` / `remind` / `pause`），`rule` 是規則 ID（G..）、`builtin`（沒有規則 ID 的內建擋法）或 `PAUSE`。放行不寫（放行的呼叫由 PostToolUse hook 記）。
- 5.0.0 C2W（從 cdx 的 `denial()` 拉回基板，KI-042）：ask／deny 的 PreToolUse JSON 只在 `decision_output()` 一處寫；變體自己的擋下用 `hook_guard.denial(text, rule, way, decision)`，格式和 hook_guard 一樣：`[規則] 原因. Allowed: 做法`（原因已有 Allowed: 時接 `; or 做法`）。測試：`test_pb2_denial_shared`。
- 5.0.0（KI-042）：決定那一行另外記 `reason`（代理看到的訊息，秘密先遮，最多 2000 字）、`result.sha256`／`result.length`（那段訊息的雜湊和長度）和 `input_sha256`（整個參數遮過秘密後的雜湊；`input` 欄仍只留 500 字）。deny 和 ask 的訊息後面都接 `Allowed: …`（ask 是 C1A 裁定 13）：規則表每條會擋的規則有 `allowed` 欄寫允許的做法；內建擋法的理由沒寫別的做法時，接「回報總監、PO 在對話裡同意後再執行」。
- 紀錄寫不進去（鎖被占、磁碟滿、最後一行壞掉）時照樣做原本的決定，不會因此放行或多擋。

### `--review`（1.1.0）

- 預設關。要 `--rules`，而且規則檔要有 `review` 段（`model`、`timeout_s` 1–600、`categories`），否則 exit 1。目前的設定：`model` 是 `null`，用 claude 目前的模型、45 秒、`push` / `delete` / `send` / `config`。
- 只有「規則結論是 ask、而且這條規則的類別在 `categories` 裡」才審查。deny、內建擋法和放行都不送審，所以審查**只能把 ask 升成 deny**，不會放行任何東西。目前只有 director 有 ask（G10、G11、G20、G21、G40–G42）。
- 執行檔：先用 `CLAUDE_CODE_EXECPATH`（目前這個 session 的 claude），沒有才找 PATH 上的 `claude`。路徑結尾是 `.py` 時用同一個 Python 跑（測試用的假 claude）。執行方式：`claude -p --model <model> --settings {"disableAllHooks":true} --tools "" --no-session-persistence --output-format json <提示>`，沒有工具、不跑 hook、不留 session。子程序帶 `DW_HOOK_REVIEW=1`，有這個變數時 hook_guard 不再審查，不會遞迴。
- 提示只有工具名稱、遮罩過的工具輸入（`secret_mask.py`，最多 1000 字）、規則 ID 和理由；不送檔案內容。
- 回覆的 `result` 必須剛好是 `{"verdict": "block" | "no_objection", "reason": "..."}`：
  - `block`：改成擋下，exit 2，`BLOCKED by hook_guard [G10]: second-model review: <理由>`（理由去掉角括號、最多 300 字）。這次擋下照常算進自動暫停。
  - `no_objection`：照舊詢問，理由後面加 `(second-model review: no objection: ...)`，仍由人決定。
  - 逾時、exit 不是 0、找不到 claude、回覆格式不對：照舊詢問，加 `(second-model review unavailable: ...)`。
- `--audit` 的 `rule` 欄寫成 `G10 review=block via=CLAUDE_CODE_EXECPATH`（`via` 是 `CLAUDE_CODE_EXECPATH`、`PATH` 或 `none`）。
- NOT_VERIFIED：selftest 只用假的 claude；沒有用真的 `claude -p` 實測回覆格式、`--tools ""` 和 `disableAllHooks` 的實際效果，也沒有量真實的延遲（hook 預設逾時 60 秒，`timeout_s` 45 秒要留在它之內）。

### `--pause-flag`（1.1.0）

```text
hook_guard.py --rules <tools>/guard_rules.json --profile worker --pause-flag <DIRECTOR>/PAUSE
```

- 每個工具呼叫最先檢查：旗標檔存在時，只放行讀取工具（Read、Grep、Glob、LS、WebFetch、WebSearch 等，`PAUSE_READ_TOOLS`）、整行只有 `pause_ctl.py status|procs|stop` 的指令（5.0.0 KI-213，和 `pause_ctl.py hook` 同一個判斷 `pause_verdict`），以及規則檔 `pause` 段列的呼叫，其他一律 exit 2，stderr 是 `PAUSED by 誰 at 時間: 原因; <pause.reason>. Allowed: <放行的方式>`（原因來自 `pause_ctl.py on --reason`，不會有 `<...>`；`Allowed:` 依 `pause` 段列出讀取、唯讀 MCP、唯讀指令、`pause_ctl.py status|procs|stop`、可寫的進度檔，5.0.0 KI-213）。暫停放行的呼叫接著照一般規則檢查（例如暫停時 Read `.env` 仍是 G50）。
- `pause` 段：
  - `allow_tools`：Read、Grep、Glob、NotebookRead、TaskList、TaskGet、TaskOutput、ToolSearch、ReadNotifications、`update_plan`、`wrap_up`；`internal_report_tools`（SendMessage）也放行，才能回報停在哪裡。
  - `allow_mcp_read_only: true`：開頭是 get、list、read、search、query、status 的 MCP 工具放行。
  - `allow_write`：Write / Edit / MultiEdit / NotebookEdit 只放行進度檔 `**/RESUME_STATE.md`、`**/TASK_REPORT*.md`。
  - `allow_shell`：每個身分一組 regex。Bash / PowerShell 沒有 `run_in_background`、整行沒有把輸出寫到檔案（不在引號裡的 `>`、`>>`、`2>`、`&>`、`>|`、`>(...)`，`$(...)` 裡的也算；`2>&1`、`>&2` 只是合併串流，照常放行），而且拆出的每個子指令（`名稱 參數...`，不分大小寫）都完整比對到其中一條才放行。預設放行 `git status/log/diff/show/rev-parse`（不可帶 `--output`、`-c`）、`tasklist`、`Get-Process`、`ps`、排序和篩選輸出的指令、`pause_ctl.py status|procs`；`pause_ctl.py off` 只有 director 放行。
- 被擋的：其他 Bash / PowerShell、背景執行、Monitor、Agent、Workflow、其他寫檔、MCP 寫入動作、`start_session`。
- 自動暫停（規則檔 `auto_pause`，只在 `--mode block`）：worker 在 600 秒內被擋 5 次（規則擋下和內建擋法都算），第 5 次就由 hook 自己寫入旗標，第一行是 `PAUSE by hook_guard at 時間: auto: 5 denies in 600s (G02 G50 ...)`，擋下訊息後面多一行 `AUTO-PAUSED ...`。次數記在旗標旁的 `<旗標>.denies`，暫停後清空；已經暫停時的擋下不再計數。director 是 `null`，不開。解除照舊由總監跑 `pause_ctl.py off`，暫停中的 worker 只放行 `pause_ctl.py status`。`.denies` 讀寫失敗時照常擋下、不暫停，不會卡住。setup 的 hook 測試不帶 `--pause-flag`，測試的擋下不計數。`auto_pause` 格式錯（缺身分、次數或秒數不是正整數）：exit 1。
- 給了 `--pause-flag` 卻沒給 `--rules`，或規則檔沒有 `pause` 段、`pause` 段格式錯：exit 1（配合 `onFailure: block` 等於全部擋下）。
- 限制：旗標只擋**新的**工具呼叫，已經在跑的程式（背景批次、子程序）照跑，要依 `docs/02` 停整條程序樹，再用 `pause_ctl.py procs` 確認；含空白的路徑在 allowlist regex 裡比不到 `\S+`，會被擋（寧可多擋）。
- 另一個暫停 hook：`pause_ctl.py hook pre-tool`（4.0.0，見〈4.0.0 執行期防護〉）。cld 用這裡的 `--pause-flag`；`pause_ctl.py hook` 給沒有 hook_guard 的變體。5.0.0 KI-213 起兩個用同一個判斷 `hook_guard.pause_verdict`（`pause_ctl.py hook` 讀工具旁的 `guard_rules.json`，worker 身分；`--allow-tool` 可再加）和同一個擋下訊息，放行的呼叫一樣。兩個都裝不衝突，任一個擋就擋。

### pause_ctl.py（1.1.0）

6.0.0（KI-364）：暫停時 `git add` 和一般的 `git commit` 仍可執行，先把做好的存起來；`--amend`、`--no-verify`、`push` 和其他工作照停。`on` 和 `status` 會列出還沒 DONE 的工單（`STILL_OUT`）。

```text
python -I -X utf8 pause_ctl.py on --director <DIRECTOR> --reason "原因" [--by 名稱]   # 寫 <DIRECTOR>/PAUSE，LOG 記 PAUSE on
python -I -X utf8 pause_ctl.py off --director <DIRECTOR> [--by 名稱]                 # 移除旗標，LOG 記 PAUSE off
python -I -X utf8 pause_ctl.py status --director <DIRECTOR>                         # PAUSE: on by 誰 at 時間: 原因 / PAUSE: off；exit 0
python -I -X utf8 pause_ctl.py procs --root <PID> [--root <PID>...] [--sample 3] [--busy 0.05]
python -I -X utf8 pause_ctl.py procs --pids-file <檔案>                              # 一行一個 PID，# 之後是註解
```

- `--flag <檔案>` 取代 `<DIRECTOR>/PAUSE`；只給 `--flag` 時不寫 LOG。`--by` 預設 `Director`。
- `off` 只有總監能跑：worker 的 hook 在暫停時擋下它。
- 旗標檔名只寫在 `pause_ctl.FLAG_NAME`（6.0.0 KI-409），其他程式和各平台版叫 `pause_ctl.flag_of(DIRECTOR)`。`pause_ctl.round_trip(安裝出來的指令, 寫檔呼叫, DIRECTOR)` 真的按暫停再試，給各平台的測試用。舊安裝若看 `PAUSE.flag`，`on` 一樣擋得住，`off` 一起移除。
- `procs` 列出給定 PID 和它們所有子孫，隔至少 `--sample` 秒讀兩次 CPU 時間（Windows 經 PowerShell 讀 `Win32_Process`，Linux 讀 `/proc`），印：
  - `STOPPED`：已經不存在的給定 PID。
  - `REMAINING`：還在的程序，取樣期間 CPU 秒數最多的排最前，每行 PID、PPID、CPU 秒數、名稱、指令列。
  - `PROCS: stopped=n remaining=m busy=k`（busy：取樣期間 CPU 超過單核 `--busy` 比例）。還有程序就 exit 1。
- 間隔用實際經過的時間算（讀一次程序表本身要約一秒）。**永遠不結束程序**：停程序照 `docs/02`，用 PID。
- PID 被系統重新分配給新程式時會被算成 remaining：看指令列確認。

### secret_mask.py（1.1.0）

6.0.0（KI-366）：程式碼不遮（`token=token`、`new RegExp(...)`、`process.env.X`、型別註記、`id-token: write`、網址裡的連接埠）；有引號的值、含數字的長字串和網址裡的帳密照遮。遮的是顯示給代理看的文字，檔案本身沒有變。

```text
python -I -X utf8 secret_mask.py [FILE]          # 印出遮罩後的 FILE（沒給就讀 stdin），exit 0
python -I -X utf8 secret_mask.py --check [FILE]  # 每種找到的機密印一行 FOUND kind，最後 SECRETS: n kind(s)；有找到就 exit 1
python -I -X utf8 secret_mask.py --check A B C   # 2.4.0：多個檔一起查（pre-commit 一次傳多個檔）；不加 --check 只能給一個檔
```

- 範例（2.4.0，選用，DW 不依賴）：`templates/.pre-commit-config.yaml`（本機 hook：commit 前跑 `secret_mask.py --check`、push 前跑 selftest，不下載任何東西）和 `templates/.gitleaks.toml`（保留 gitleaks 預設規則，加一條使用者家目錄路徑規則）。要用就自己裝 pre-commit／gitleaks，把檔案複製到專案根目錄。

- 整段換成 `[MASKED:種類]`：私鑰區塊、AWS access key、GitHub token 和 fine-grained PAT、Anthropic / OpenAI key、Slack token、Google API key、npm token、JWT。
- 保留前段、只遮值：`Authorization: Bearer` / `Basic` / `token` 後面的值、URL 裡的密碼（`https://user:密碼@host`）、名稱含 password、passphrase、token、secret、api_key、access_key、private_key、client_secret、auth 的 `名稱=值` 或 `名稱: 值`。
- 不遮：40 碼 git SHA、sha256、`max_tokens=4096`、`author=...`、`PWD=...`、已經遮過的值。已知會多遮：`"token_type": "Bearer"`。
- 只認得常見格式，沒見過的 token 格式會原樣通過。也可當模組用：`mask(text)` 回傳 `(遮罩後文字, 種類清單)`。
- `mask_tree(value)`（2.2.0）：遮罩 JSON 結構，序列化之前用。每個字串（含鍵名）都過 `mask()`；鍵名像機密（password、api_key、github_token、auth…）的整個值換成 `[MASKED:field]`，值是 null、true / false 或空字串時保留。先序列化再遮會漏掉 `password="a b"`：JSON 把引號跳脫成 `\"`，遮罩只遮到第一個空白。
- 2.2.0 另外遮：指令字串裡跳脫的 JSON（`{\"password\": \"...\"}`）、單獨的 `Bearer <token>`（8 字以上）、`--password X` 這類空白分隔的旗標、`mysql` / `mysqldump` / `mysqladmin` / `mysqlsh` / `mariadb` / `sshpass` 的 `-p X` 和 `-pX`、`--user bob:X` 和 `curl -u bob:X`、`passw0rd`、`p@ssword` 這類鍵名；`mask_tree` 的 `Authorization`、`Proxy-Authorization`、`Cookie`、`Set-Cookie` 欄位整欄遮。還遮不到的寫法見 CHANGELOG 2.2.0 的已知問題。

### audit_log.py（1.1.0）

```text
python -I -X utf8 audit_log.py append --log <檔案>                     # hook 用：stdin 是 hook 的 JSON
python -I -X utf8 audit_log.py verify --log <檔案> [--from N] [--to M] [--anchor-log <LOG>]
                               [--anchor-rev <commit> --anchor-path <DIRECTOR_LOG 在 repo 裡的路徑> [--repo <DIRECTOR repo>]]
python -I -X utf8 audit_log.py verify --cite "AUDIT_RANGE file=... seq=a..b first=... last=..."
python -I -X utf8 audit_log.py head --log <檔案>                       # 印 AUDIT_HEAD file=... seq=n sha=...
python -I -X utf8 audit_log.py cite --log <檔案> --from A --to B        # 印 AUDIT_RANGE ...，貼進 TASK REPORT
python -I -X utf8 audit_log.py recover --log <檔案>                    # 2.2.0：紀錄壞了，留複本、加一行 recovery 後接著寫
```

- 一行一個 JSON：`seq`、`ts`（UTC）、`session_id`、`agent_id`、`tool`、`tool_use_id`、`kind`（`result` / `failure` / `decision` / `recovery`）、`input`（工具輸入先經 `secret_mask.py` 遮罩，最多 500 字；2.2.0 起先用 `mask_tree` 遮每個字串、名稱像機密的欄位整欄換掉，再序列化，所以沒超過 500 字時是合法 JSON；超過時截斷，結尾 `…`）、`result`（`ok` / `error` / `interrupted`，或 `deny` / `ask` / `pause`；有輸出時只存遮罩後輸出的 sha256 和長度，**不存輸出本身**）、`duration_ms`、`rule`、`prev`（前一行的 hash，第一行是 64 個 0）、`hash`（其他欄位排序後的精簡 JSON 的 sha256）。
- 多個 hook 同時寫：用 `<檔案>.lock`（`O_CREAT|O_EXCL`）排隊，等 5 秒還被占就 exit 1；超過 30 秒的鎖視為殘留，直接接手。最後一行沒寫完、不是 JSON 或 hash 不對時不再往後接，exit 1，訊息要你先 `verify` 再 `recover`。
- Bash 輸出遮罩：`append` 發現 stdout 或 stderr 有機密時，印出 `updatedToolOutput`（欄位和原本相同，只把值遮掉），Claude 看到的就是遮過的輸出。紀錄寫不進去時仍回傳遮罩結果（exit 0）。2.2.0 起「遮罩」和「寫入」是兩個結果：寫不進去時 `hookSpecificOutput` 另加 `additionalContext`（output masked, but the audit line was NOT written），stderr 印 `audit_log: masked=yes|no written=no: <原因>`。PowerShell 工具的輸出格式 NOT_VERIFIED，不遮。
- PostToolUseFailure 的輸入欄位（`error`、`is_interrupt`）照文件假設，NOT_VERIFIED（沒有用 `claude -p` 實際取樣）。
- `verify`：重算整條鏈，印第一個斷點（`BROKEN seq=n: ...` 或 `BROKEN line=n: not JSON`），exit 1；檔案、錨點 commit 或錨點檔不存在 exit 2（`NOT_RUN`）。最後一行是 `AUDIT_VERIFY file=... entries=n head_seq=n [anchors=k] [cite=checked] OK|BROKEN`。
- 錨點：總監過 gate 時跑 `head`，把 `AUDIT_HEAD` 那行寫進 `DIRECTOR_LOG.md` 並 commit。`--anchor-rev` 從 commit 裡的 LOG 讀（`git show <commit>:<路徑>`），所以改工作樹裡的 LOG 騙不過；`--anchor-log` 讀目前的檔案。同一份紀錄（絕對路徑相同）的每個錨點都要還在鏈上、hash 相同；一個錨點都沒有也算失敗。
- **沒有錨點就抓不到整條重寫**：把整條鏈連同每個 hash 重算一次，`verify` 單獨跑會過，只有錨點抓得到。最後一個錨點之後的行被截掉，也要等下一個錨點才抓得到。
- `--cite`：TASK REPORT 的 `AUDIT_RANGE` 那一段的第一行和最後一行 hash 要和現在的紀錄相同，整條鏈也要完整。
- **`recover`（2.2.0）**：`verify` 說 BROKEN（當機截斷最後一行、某行不是 JSON、某行不在鏈上）後用。在鎖內把整份原檔原封不動複製成 `<檔案>.damaged-<UTC 時間>`，保留第一個壞行之前的每一行（最後一個好 hash 和之前的 `AUDIT_HEAD` 錨點都還有效），再接一行 `kind=recovery`：`damage` 記拿掉部分的起始行、行數、位元組、sha256，以及複本的檔名和 sha256。印 `AUDIT_RECOVER ...` 和新的 `AUDIT_HEAD`，之後 `append` 照常接著寫。壞行之後的行只留在複本裡。沒壞的紀錄不動（`nothing broken`，exit 0）；檔案不存在 exit 2。
- `verify` 對每個 recovery 行印 `GAP seq=n: from line a (k lines, b bytes, sha256=...) kept in <複本>, copy checked`，結尾加 `gaps=n`。GAP 本身不算壞；複本找不到時標 `copy not found`，並多印一行 `~ warning seq=n: ...`；有給錨點（`--anchor-log` / `--anchor-rev`）時算 BROKEN（錨定的紀錄少了證據）。複本內容被改過（sha256 對不上）也是 BROKEN。整條鏈壞掉時多印一行 `~ to go on writing: audit_log.py recover --log ...`。

## doctor.py（1.1.0）

6.0.0：`--local-checks` 只檢查專案自己的檢查載不載得起來、有沒有 `check(gate, context)`、`GATES` 寫的閘門存不存在（KI-370）；用找的方式找到設定檔時會印出是哪一份（KI-367）；hook 用 `permissionDecision: deny` 擋下也算擋（KI-365）。

```text
python -I -X utf8 doctor.py [--repo <worktree>]                 # 讀設定、跑一次 hook，不寫任何檔
python -I -X utf8 doctor.py --probe                              # 在 Claude 的 Bash 工具裡跑：看子程序實際拿到的環境
python -I -X utf8 doctor.py --probe --director <DIRECTOR>        # 容器裡：再查隔離六項
python -I -X utf8 doctor.py --rules-load [--config director_work.json]   # 4.0.0 B7（N11）：規則真的有載入嗎
python -I -X utf8 doctor.py --guard-table [名稱=資料夾 …] [--guard-doc 文件]  # 6.0.0（KI-479）：各平台守門對照表
python -I -X utf8 doctor.py --rules-load-record <LOG>            # 4.0.0 B7（N11）：接在平台「載入規則」事件上的 hook
```

- **規則載入（4.0.0 B7，N11）**：讀 `runtime.rules_load` 的兩份 JSONL：`log` 是平台每載入一個規則檔寫的一筆（`--rules-load-record LOG` 把 hook 的 stdin JSON 加上 `recorded_at` 寫進去，永遠 exit 0；6.0.0 起只寫 `.dw_state` 裡的 `.jsonl`、`runtime.rules_load` 登記的檔、已裝掛鉤指定的檔和系統暫存夾，其他拒絕並說明，KI-488），`sessions_log` 是這段時間跑過的 session 和子代理（同一支記錄器接在 session 開始的事件上，或 `audit_log.py` 的紀錄）。欄位名在 `fields`（預設 `session_id`、`agent_id`、`file_path`）；基板不寫死平台，Claude Code 的 InstructionsLoaded 類事件欄位 NOT_VERIFIED。每個沒有載入紀錄的 session／子代理印 `✗ FAIL RULES_NOT_LOADED session=.. agent=..: no rule-load record`；`expect` 列了檔名時，少載入的印 `not loaded: <檔名>`。最後一行 `RULES_LOAD: OK sessions=n`、`MISSING k of n`（exit 1）或 `UNKNOWN`。沒設來源、或紀錄檔不在：`~ WARN RULES_LOAD_UNKNOWN ...`，UNKNOWN，exit 0。一般的 `doctor.py` 找得到 `director_work.json` 時也跑這一項，結果算 WARN。
- **pre-tool hook（4.0.0）**：`hook_guard.py --hook pre-tool` 的項目自己算一項 `hook_guard pre-tool`，不當成原本帶 profile 的 hook_guard：實際跑一次（`git status` 要放行、強制推送要擋），都對 ENFORCED，不對 NOT_ENFORCED；`disableAllHooks` 為 true 是 NOT_ENFORCED；沒裝印一行 INFO。

- 每項一行，等級：
  - `ENFORCED`：生效，而且這次查過（hook 實際跑過、紀錄鏈驗過）。
  - `CONFIGURED_NOT_VERIFIED`：設定在，但這次證明不了它有用。
  - `NOT_ENFORCED`：沒生效（有設定把它關掉、claude 版本太舊）。
  - `MISSING`：沒設定。
  - `WARN`、`INFO`、`VERSION` 只是說明，不算失敗。
- **專案規則最大（6.0.0）**：DW 這一版新增的檢查和提醒，只在專案沒有另外寫規則時才算數。專案有自己的做法，寫進 `director_work.json`：`"project_rules": [{"rule": "saving", "use": "off", "source": "CLAUDE.md:12"}]`。`use` 寫 `off` 是照 6.0.0 以前的做法，寫別的字就用那句話當規則；`source` 要指到專案裡真的存在的檔（和行），否則不套用並提醒。套用時不擋，動作紀錄記一筆 `rule_override`，`doctor.py` 列出來；和安全有關的標 `SAFETY`。

  | `rule` | DW 的預設 |
  |---|---|
  | `mcp_question` | 外掛工具第一次用時問一次：會不會花錢、寄出、刪除、公開（KI-410）（安全） |
  | `consent_reading` | 使用者對放寬安全、驗收的回答，總監讀過並記下判斷才算（KI-408）（安全） |
  | `delete_names` | 刪分支、標籤或工作資料夾：每個名字都列給使用者看過（consent.py）（安全） |
  | `own_scratch` | 這個對話自己建立、沒有報告提到的暫存夾可以刪（KI-369）（安全） |
  | `order_form` | 工單沒寫 `DW_RULES`、又是升級後才寫的，照 6.0.0 的新工單查（升級前多數就沒寫的專案只提醒）；`use` 寫自己的格式放在哪，就只列出少什麼、不擋（dispatch_check.py --order，KI-457） |
  | `nothing_checked` | 什麼都沒查到就印 NOT_CHECKED，結束碼 3，不算通過（KI-411） |
  | `saving` | 存檔（git add／commit、寫接續檔）在用量到停止線時也放行（KI-412） |
  | `blocked_mark` | 待辦寫 BLOCKED、「卡住：」或 UNBLOCK_AT 才算卡住（stop_gate.py） |
  | `decided_state` | 成果的狀態欄只寫決定的字（已放進、不用…）才算決定了（request_ledger.py） |
  | `known_issues_file` | 已知問題總表放在 `DIRECTOR/KNOWN_ISSUES.md`；`use` 寫檔案路徑，沒有這種東西寫 `off`（gate_check.py --final，KI-420）（安全） |
  | `anti_repeat_file` | 防重犯索引放在 `DIRECTOR/ANTI_REPEAT_INDEX.md`；`use` 寫檔案路徑，沒有寫 `off`（KI-420）（安全） |
  | `plan_file` | 計畫放在 `DIRECTOR/PLAN.md`；`use` 寫檔案路徑，沒有寫 `off`（KI-420） |
  | `requests_file` | 使用者的要求清單放在 `DIRECTOR/REQUESTS.md`；`use` 寫檔案路徑，沒有寫 `off`（request_ledger.py，KI-420） |
  | `frozen_file` | 不能改的清單放在 `DIRECTOR/FROZEN_LIST.md`；`use` 寫檔案路徑，沒有寫 `off`（gate_check.py --final，KI-420）（安全） |
  | `wake_margin` | 額度重置後隔 2 到 3 分鐘才醒；`use` 寫分鐘數，最少 `1`（stop_gate.py wake、reset_time.py） |
  | `archive_done` | 接續檔只搬標了完成的段落（resume_archive.py） |

- **狀態檔放哪裡（6.0.0，KI-371）**：`_runtime.state_home`。往上找 `DIRECTOR/`（有 `DIRECTOR_LOG.md` 或 `director_work.json`）用它的 `.dw_state/`，沒有就用 git 根目錄的；停在第一個 git 根目錄，工作資料夾和小 repo 各自一份。磁碟根目錄、家目錄的 `DIRECTOR/` 只管那一層（KI-521）。舊紀錄抄過來一次（`adopted.json`），原檔留著。
- **沒寫 `DW_RULES` 的工單（6.0.0，KI-457）**：`dispatch_check.py --order` 用安裝紀錄的 `since`、`UPGRADES.md`、第一張 6.0.0 工單找升級時間，再看 git、派工紀錄和檔案建立時間。升級後才有的照新工單查，少別的欄位就不過；只少這一行、升級前就有、升級前最近 5 張多數沒寫（專案自己的格式，提醒總監一次登記 `order_form`）、已登記 `order_form` 的，只列出來；查不出來印 `NOT_CHECKED ORDER_FIELDS`，不擋。每張都會印「少 N 項」。
- **自動跑的檢查（6.0.0）**：`gate_check.py --papers DIRECTOR` 試讀登記的總表、索引、計畫（`setup_check.py`、`dw.py list` 和寫設定檔時會跑）；`handoff.py takeover` 對換手清單（開對話和 `dw.py start` 會跑）；`trap_export.py KNOWN_TRAPS.md --order 工單` 掃這張單改過的檔（`gate_check.py --match`、`dw.py done` 會跑）。
- **看文字判斷的檢查（6.0.0，KI-404）**：下面這些檢查看到某些字就擋，程式分不出真正的意思。照舊擋；擋下時印 `READ_AND_GO` 和一行指令，總監讀過、確定沒有問題，跑 `consent.py judged J-編號 同意 --note "理由"` 就放行。
  - 15 種（`consent.READ_AND_GO`）：送審圖包、同一件事的工作、交接前四件事、交接小考、交件報告、找現成做法、計畫表理由、規則檔改動、規則登記、改防護的反例、初衷卡的未決事項、用量到停止線的大工作、同樣呼叫再來一次、完成度表、外來文字。
  - 理由寫進規則改動紀錄（`rule_change.py overrides` 看得到）；寫不進去就不放行。內容、檔案或工單一改，就要重讀。大工作和重複呼叫只算 12 小時。
  - 不能用的：花錢、公開、刪除、放寬安全、換大方向、動到使用者明說要的。提到「同一根因」的輪數等於放寬安全，也不能用。
  - 工作線不能用：子代理和工作線由 `hook_guard.py` 擋；指令自己也看對話，使用者沒說過話的就拒絕。沒接 hook、又查不到對話的平台，只剩規定。
- **外掛工具：小事不問，救不回來的問一次（6.0.0 KI-410；6.1.0 KI-533）**：`hook_guard.mcp_question`。
  - 不問：讀取、看畫面、點擊、打字、捲動、開網頁。問：花錢、寄出、公開、刪除、改權限或帳號、執行任意程式，逐支問，問過一支不算問過別支。
  - 分類由模型看工具說明判斷一次後記住：看過的外掛寫在 `guard_rules.json` 的 `mcp_read`（外掛名稱：要問的工具，其他不問），專案自己的由總監登記 `consent.py tool mcp__外掛 可還原 --asks 工具,工具`（沒有要問的寫 `--asks 無`）。登記記在這個專案、沒有期限；帳號的連接器（名稱是一串編號）和自己裝的外掛（`plugin_…`）整個登記成 `查詢` 時，同一台電腦的其他專案也算，記在 `~/.claude/dw-consents/`；專案自己登記的優先。`mcp_read` 列為要問的工具不能登記成 `查詢`。後來多出來、沒列進去的工具，名字帶付款、送出、刪除、改設定的字照樣停。
  - 沒看過的外掛：讀取開頭的名字不停；會做事的工具停一次，請總監一次登記完整個外掛。沒登記也沒有那些後果，照原樣再呼叫就執行。
  - 登記的類別：`查詢`、`可還原` 以後不再問；`花錢`、`送出`、`刪除` 每一次呼叫都要對得到使用者的同意（`consent.py grant --message <編號> -- <工具> <C-編號>`，用一次就結束，`--times` 可以多次）。刪除類（G11、G54）和確定會改權限的兩個工具（G42）照規則表擋或問，不走這一條。
- **沒查到東西不算過（6.0.0，KI-411）**：檢查工具跑完但沒有東西可查時，最後一行是 `<名稱>: NOT_CHECKED <原因>`，結束碼 3（0 通過、1 沒過、2 跑不起來或讀不到）。共用 `_runtime.nothing_checked`。`dispatch_check.py --order` 和 `pre_tr.py --dry-run` 本來就只列資料，結束碼仍是 0，字面不寫 PASS。
- **刻意不裝的項目（5.1.0，KI-306）**：寫進 `director_work.json` 的 `waivers`，例如 `{"item": "spec_gate_hook.py", "reason": "本專案不用規格閘門", "source": "DD-012", "expires": "2027-03-31"}`。`item` 是檢查印出的名稱（`env_scrub`、`isolation`）、變體 hook 的檔名，或 setup 報告裡的一項（`autoCompactWindow`、`inject_scan.py`）。有效時 doctor 和 guard_check 印 `WAIVED`（附理由、決定編號、到期日），不算失敗；過了 `expires` 印 `WAIVER_EXPIRED`，那一項重新計入；缺欄位印 `WAIVER_INVALID`，不套用。`hook_guard`、危險和機密規則、`permissions`、`hooks.PreToolUse`，以及 VARIANT.json 標 `"always_on": true` 的 hook 不能豁免（`WAIVER_REFUSED`）。
- **裝了但沒在用的工具（5.1.0，KI-319）**：安裝或設定的 PASS 只代表檔案到位，不代表已接進流程。doctor 最後印 `NOTE tool use:`，依步驟（dispatch、stop、release、resume）列出這個專案沒跑過或沒安裝的工具。只是提醒，不計入結果。
  - 紀錄自動產生：讀到輸入的 hook 會記下自己，以及那一行指令跑的 DW 工具（哪個 Python、有沒有包裝都算；`cat`、`git diff` 這類只讀檔的不算）。存在 `director_work.json` 旁的 `.dw_state/tool_use/`。之前的執行從動作紀錄補算。剛裝好、還沒有紀錄時印 `no record yet`，不會說成沒在用。
  - 設定裡接了線、卻還沒有執行紀錄的 hook 另列一行 `wired as a hook, no run noted so far`（KI-318）。這只是事實：它的事件可能還沒發生。
  - 每支工具的時機在 `tools/TOOL_WHEN.json`，新增工具沒寫一列，selftest 會失敗；人會用到的工具還要寫 `for`（解決什麼，22 字內，KI-559）。變體在 `VARIANT.json` 用 `tool_when` 補自己的列。
  - 決定不用某支工具，就在 `director_work.json` 寫 `"tools_not_used": {"plan_check": "計畫放在 issue 系統"}`，之後只列在 `decided not to use`。
- 裝好的工具被改過（5.1.0，KI-303）：`WARN install: LOCAL_MODIFIED <檔>, ...` 列出每個和 `INSTALL_MANIFEST.json` 不同的檔（`<repo>/DIRECTOR/tools`、`--director` 的 `tools`、doctor 自己所在的資料夾都看），只是提醒，不算失敗。
- 啟動資料夾（1.3.0）：settings 只從 session 啟動的資料夾讀。doctor 從 `~/.claude/projects` 的對話紀錄數出最近 `--launch-days` 天（預設 30）各 worktree 啟動過幾個 session，印 `INFO launch:`。有防護、卻沒有 session 從那裡啟動，印 `settings unread`；session 從沒有防護的 worktree 啟動、別的 worktree 卻有，印 `WARN launch folder unguarded`。有 `--sessions` 檔時，權限一項取各角色最寬鬆的結論，並檢查檔案權限。
- 最後一行 `DOCTOR: enforced=n not_verified=m not_enforced=k missing=j warn=w`；有 NOT_ENFORCED 或 MISSING 就 exit 1。不在 git repo 裡 exit 2。沒有 git 程式（2.1.0）也是 exit 2，印 `doctor: git not found (...)` 和裝 Git 或放上 PATH 的提示，不再當掉；git 拒絕讀別人擁有的 repo（dubious ownership）時另外說明。
- **收尾檢查會讀什麼（5.0.0，KI-045、KI-046）**：有 `director_work.json` 時多兩項：`stop_gate todo`（讀不到待辦清單是 WARN，收尾會被擋一次；讀得到印 INFO 和項數）、`stop_gate wake windows`（INFO 列出 N17 要的 `WAKE_AT` 窗；`"auto"` 是用量紀錄裡有的窗；用量紀錄一個窗都讀不到是 WARN，有一個未來的 `WAKE_AT` 就算）。
- **原生 Windows 上 doctor 一定 exit 1**：`isolation: NOT_ENFORCED (native Windows, no OS-level isolation for shell)`。這是實話，不是設定錯。
- claude 版本：
  - 生效的那個依序取 `CLAUDE_CODE_EXECPATH`、`CLAUDE_PID` 那個程序的執行檔、PATH 上第一個 claude。另外列出 PATH 上每一個，以及 `~/.local/bin` 和 npm 全域資料夾裡不在 PATH 上的（標 `other`）。版本來自 `<exe> --version`，只在本機印，不呼叫模型。
  - 生效版本 < 2.1.295：沒有 `onFailure`，hook 壞掉時會放行 → `hook_guard: NOT_ENFORCED`。
  - Windows 上 < 2.1.310 而且找不到 Git Bash → `hook without Git Bash: NOT_ENFORCED`。
  - < 2.1.314：Monitor 的指令不經過 hook → `Monitor commands: NOT_ENFORCED`。
  - PATH 上任何一個 < 2.1.295 → `WARN`（PATH 順序一變就會用到它）。要不要移除或更新由 PO 決定，doctor 不動它。
- 設定層：使用者（`~/.claude/settings.json`）、專案（`.claude/settings.json`）、本機（`.claude/settings.local.json`）、managed（Windows `%ProgramFiles%\ClaudeCode\managed-settings.json`，其他 `/etc/claude-code/managed-settings.json`）。hook 和權限清單各層相加；`env` 的鍵和 `defaultMode` 取最高一層的值；任一層 `disableAllHooks: true` → 所有 hook 項目 NOT_ENFORCED。
- `hook_guard`：要有 matcher `*`、`onFailure: block`、`--profile` 的項目，再實際跑一次（和 setup 的 hook 測試相同，依 `--mode` 判斷，不帶 `--audit`、`--pause-flag`、`--review`）。ENFORCED 那行寫出模式（`mode remind` 等）。
- `audit_log`：PostToolUse 和 PostToolUseFailure 都要指到同一份紀錄；紀錄存在就跑 `verify`。
- `permissions`：依 hook 的 `--mode` 算要的清單。規則檔對這個 profile 產生的每一條都在 → CONFIGURED_NOT_VERIFIED（由 Claude Code 執行，doctor 無法實測）。remind 模式只要機密規則（G50）的 deny，就寫 `remind mode: only the secret rules' deny is written`；清單裡還留著這個模式不要的規則權限（例如從 block 換成 remind 卻沒重跑 setup）→ MISSING，因為那條照樣會擋。`defaultMode` 是 `bypassPermissions` → WARN。
- `env_scrub`：設定在但沒加 `--probe` → CONFIGURED_NOT_VERIFIED。`--probe` 只看**變數名稱**：名稱像憑證（token、secret、password、api key 等），或 proxy 變數的值帶 `帳號:密碼@`，就 NOT_ENFORCED 並列出名稱。**值一律不印**；selftest 用一個假的 token 值確認輸出裡沒有它。SCRUB 開著時 `GITHUB_TOKEN`、`GH_TOKEN`、proxy 帳密照樣會被列出，因為官方設計就保留它們。
- `isolation`：不在容器裡 → NOT_ENFORCED。在容器裡（`/.dockerenv`、`/run/.containerenv` 或 cgroup 顯示 docker / containerd / kubepods / libpod）→ CONFIGURED_NOT_VERIFIED；加 `--probe` 再查六項，六項都過才 ENFORCED：根目錄寫不進去、`--director` 的資料夾寫不進去、連不上 `example.com:443`、`example.com` 解析不到（DNS 白名單）、`.git` 是 worker 自己的（K1）、沒有像憑證的變數名稱。`--probe` 在容器裡會試連一次外部網路、查一次 DNS。
  - K1：`run_worker.sh` 會設 `DW_GIT_MODE`。`--git-common` 開的容器（`DW_GIT_MODE=shared`，或 linked worktree，它的 `.git` 就是 repo 的）不加 `--probe` 也直接報 NOT_ENFORCED（K1 shared .git）。`worker_clone.sh` 做的 clone（`DW_GIT_MODE=clone`、不是 linked worktree）在 `worktree` 那一項算 ENFORCED（the worker's own clone）。容器外不看 `DW_GIT_MODE`。
- `worktree`：linked worktree → ENFORCED；主 checkout → NOT_ENFORCED。director profile 不查。
- 暫停旗標的狀態、`--review` 有沒有開（開著會吃 `claude -p` 額度）印成 INFO。

## context_probe.py

```text
python -I -X utf8 context_probe.py --cwd <project>
python -I -X utf8 context_probe.py --claude <path-to-claude> --cwd <project> --json-out <file>
```

- 送兩行 control request（initialize、get_context_usage）給 `claude --input-format stream-json --output-format stream-json --verbose --no-session-persistence`，讀回應後結束。
- **不要改用 `claude -p "/context"`**：那會呼叫模型、花額度。
- 兩行之間等 `--wait` 秒（預設 20）讓 MCP 連上；一啟動就問會漏掉 MCP 那幾列。印出 `note: no MCP tokens` 而專案有用 MCP 時，加大 `--wait` 重跑。
- 回應欄位隨 CLI 版本可能不同；拿不到時印 `NO_ANSWER`。

## usage_report.py

```text
python -I -X utf8 usage_report.py                         # 目前資料夾對應的專案
python -I -X utf8 usage_report.py --project-dir <name> --project-dir <name2> --since 2026-01-01
python -I -X utf8 usage_report.py --all --json-out <file>
```

- 只印數字，不印對話內容。輸出可能很長時用 `--json-out` 存檔，對話只看結論。
- 專案資料夾是連結（junction／symlink）時，用連結名稱或實際資料夾的名稱都找得到，同一個資料夾只算一次（5.1.0 KI-329）。
- 找不到紀錄時印 `NO_DATA` 並 exit 1，不是實測的 0。
- 3.0.0（D7）：usage 欄位不是非負數（布林值、文字、負數、無限大、整個 usage 不是物件）時，那個值算 0，結果多 `partial: true`、`invalid_count`、`invalid_fields`，再印一行 `PARTIAL usage: …` 列出前五個欄位和值。這時總數是下限，不是實測值。exit code 不變。

## memory_size_check.py

```text
python -I -X utf8 memory_size_check.py --file <memory-index> [--max-bytes 6144]
python -I -X utf8 memory_size_check.py --kind resume --workstreams <DIRECTOR>/ACTIVE_WORKSTREAMS.md   # 2.2.2：巡查量所有工作線
python -I -X utf8 memory_size_check.py --kind resume --glob "<WS>/**/RESUME_STATE*.md" [--config director_work.json]
python -I -X utf8 memory_size_check.py --kind resume --file A.md --file B.md
python -I -X utf8 memory_size_check.py --chain CLAUDE.md DIRECTOR/RESUME_STATE.md ...   # 3.0.0：一條必讀鏈
python -I -X utf8 memory_size_check.py --chain START.md BOOTSTRAP.md ... --rules-file AGENTS.md   # 3.0.0 B19：加平台規則檔的 DW 段落
python -I -X utf8 memory_size_check.py --chain ... --rules-file AGENTS.md --min-margin 2048   # 5.0.0 KI-066：餘裕不到 2 KB 就 FAIL
python -I -X utf8 memory_size_check.py --must-read . --beginner --rules-file <變體的規則檔> --min-margin 2048   # 5.0.0 C2W：開工提示第 1 點那條鏈
```

- 只給一個 `--file`、不加 `--kind` / `--glob` / `--workstreams`：和 2.2.1 一樣的單檔報告。
- 2.2.2 多檔模式：每檔一行 `OK  ` / `OVER <路徑>: <bytes> (limit), ~<token>, longest line <行號>: <bytes>`，`--kind resume` 另印 `movable <bytes>`（`resume_archive.py` 會搬走的量）；最後一行 `SIZE: PASS|OVER|MISSING files=n over=n [missing=n]`。超過或找不到 exit 1。只讀。
- `--kind resume` 上限 20480 bytes、單行 4096 bytes（`--config` 讀 `resume.max_bytes`、`resume.max_line_bytes`；`--max-bytes`、`--max-line-bytes` 優先）。`--kind memory` 上限 6144、不查單行。token 是 bytes / 2 的估計。
- `--workstreams` 讀 ACTIVE_WORKSTREAMS.md 表格裡表頭含 RESUME 的那一欄（沒有就找文字裡的 `...RESUME_STATE*.md`）；相對路徑從那份檔案的資料夾算；NONE、`-`、`<...>` 略過。glob 找不到檔、登記的路徑不存在都算 missing。
- `--must-read ROOT [--beginner]`（5.0.0 C2W，KI-066 拉回基板）：等於 `--chain`，檔案從 ROOT 取：START.md（6.1.0；沒有就用 README.md）、BOOTSTRAP.md、它的地圖標 **每輪必讀** 的文件，`--beginner` 再加 docs/12a。`--chain` 可再加檔，`--rules-file` 放變體自己的規則檔，所以各變體一行就能量自己的鏈。沒有地圖時回報 MISSING，不會算通過。測試：`test_pb2_must_read_param`。
- `--chain FILE...`（3.0.0，D4，取自 dshdw）：開工前一起讀的那幾個檔算一條鏈。每檔一行 `CHAIN <路徑>: <bytes> bytes (LF n), ~<token> tokens`（CRLF 檔才印 LF），再列兩個檔共有、連續 3 行以上的段落 `DUP a:行-行 = b:行-行 (n lines)`（空行略過，只有標點的行不當開頭），最後一行 `CHAIN: PASS|FAIL|INVALID|MISSING files=n bytes=N (limit M) lf_bytes=N crlf_bytes=N margin=N ~tokens=N dups=n [invalid=n] [missing=n]`。上限預設 24576（24 KB 必讀上限），`--max-bytes` 可改；超過是 FAIL，空檔或不是 UTF-8 是 INVALID，找不到是 MISSING，都 exit 1。重複段落只列出，不算失敗：照「加一條就併掉一條」自己決定留哪份。只能和 `--max-bytes`、`--rules-file`、`--min-margin` 一起用。只讀。5.0.0 KI-066（AR-010、AR-056）：`crlf_bytes` 是用 CRLF 取出時的大小（LF bytes 加每個換行一個 byte），`margin` 是上限減它；餘裕不到 2,048 就多印一行 `  ~ margin ...` 提醒，加 `--min-margin BYTES` 則餘裕不到 BYTES 算 FAIL。基板兩條鏈（一般、小白）都要留 2,048 以上（selftest `test_ki_066_must_read_margin_crlf_2k`）。
- `--rules-file FILE`（3.0.0 B19，配 `--chain`，可給多次）：平台每輪都載入的規則檔（`AGENTS.md`、`CLAUDE.md`、`.agent/rules/*.md`）裡的 DW 段落也算進鏈：從第一個寫著「總監制」「Director mode」或「DIRECTOR-WORK」的標題，到下一個同級或更高級標題的前一行（沒有就到檔尾），``` / ~~~ 圍起來的標題不算。那一行印 `CHAIN <路徑> [DW section lines a-b]: ...`；找不到這種標題就整檔算（`[whole file: no DW heading]`）。最後一行多 `rules=n`。4.0.0 B7（N10）：規則檔裡的 `@路徑` 匯入（Claude Code 的寫法，例如 `CLAUDE.md` 的 `@AGENTS.md`）跟著算：匯入的檔一樣只量 DW 段落（沒有就整檔），印 `CHAIN <路徑> [imported by <檔名>] ...`，最多跟 4 層，同一個檔只算一次；``` 區塊和行內 code 裡的不算，路徑要有副檔名，找不到的檔算 MISSING；最後一行多 `imports=n`。基板的共用必讀檔（`BOOTSTRAP.md` 和每輪必讀的 docs）以 CRLF 量，要留至少 2,560 bytes 給這一段（selftest `test_chain_size_300`；目前約 2,893）。變體裡這組改量「變體自己的鏈＋它的規則檔段落 ≤ 24 KB」：段落在 `adapters/<名>/VARIANT.json` 用 `"rules_section": "<checkout 內的路徑>"` 指定，沒寫就量 `templates/CLAUDE_PROJECT_SECTION.md`。

## resume_archive.py（2.2.2）

```text
python -I -X utf8 resume_archive.py <RESUME_STATE.md>             # dry-run：列出可搬 / 保護的部分和搬後 bytes / token，不寫檔
python -I -X utf8 resume_archive.py <RESUME_STATE.md> --execute   # 先寫 .bak，搬移，驗證；不過就還原，exit 1
```

- 「壓縮」只代表原文搬移：搬走的內容一字不改附加到同資料夾 `RESUME_HISTORY_<YYYYMMDD>.md`，原處留索引（段落：一行 `> RESUME_ARCHIVED: <開頭> | <日期> | <歷史檔> | sha256=<16 位>`；表頭 `Before:` 鏈：行尾 `[RESUME_ARCHIVED: n older entries | <日期或 ?> | <歷史檔> | sha256=<16 位>]`）。
- 永遠不動：四行表頭（仍是四行，只搬 `Before:` 鏈較舊的尾段）、有 `UPDATED:` 的段落、沒有標完成的段落（6.0.0，KI-404：完成是指 `[x]`、`DONE`、`完成`、`已完成` 寫在項目開頭或標題；沒標的印成 `ASK  lines a-b`，總監看過確定做完了用 `--done a-b` 指定）、標題 / 空行 / 舊索引、標題或開頭含 `resume.protect_headings` 的段落、最新 `resume.keep_recent`（10）筆。近期只用筆數算，不看幾天前。
- 段落：空行或標題之間的一塊；整塊是清單時每個項目一段。段落用裡面最晚的完整日期（YYYY-MM-DD、YYYY/MM/DD、YYYYMMDD）排先後，日期只用來排順序；和第 10 筆同一天的也留下。沒有完整日期的段落排不出先後，留下並印 `~ shadow: RESUME_ORDER`。
- `Before:` 鏈：順序就是鏈本身（新到舊），保留現況文字和前 10 筆，更舊的搬走。有一筆是空的，或開頭的 `(YYYY-MM-DD HH:MM)` / `(MM-DD HH:MM)` 顯示後面的比前面的新，整行不動並印 `~ shadow: RESUME_HEADER ...`。索引的日期是搬走的最新一筆的日期，讀不到寫 `?`。
- `--execute` 驗證三項：(a) 歷史檔逐字、依序含所有搬走的內容，舊內容沒變 (b) 留下的部分 sha256 不變、依序、表頭仍是同樣四行 (c) 把搬走的內容放回索引處＝原檔（逐 byte）。任一項不過：從 `.bak` 還原 RESUME_STATE、歷史檔還原成原樣，印 `ARCHIVE: FAIL restored=yes` 並 exit 1。`.bak` 不刪；同名 `.bak` 已存在就不做（exit 2）。其他檔不動。
- 全部可搬的搬完仍超過上限，印 `~ shadow: RESUME_SIZE protected part over limit`，保護部分不動，交總監人工判斷。5.1.0（KI-324）起下面再印 `OVER`（整份／最長行各超過多少 bytes）和 `OVER_PART`（留下的段落由大到小前 5 段：原檔行號、bytes、為什麼不能搬、開頭幾個字），照著改短就好。
- 設定：`--config director_work.json`（預設讀檔案旁邊那份），`--keep-recent` 優先；`--today YYYY-MM-DD`（歷史檔名的日期）給測試用。不是 UTF-8 就不讀（exit 2）。

## gate_check.py

```text
python -I -X utf8 gate_check.py --resume <RESUME_STATE.md> [--strict] [--config director_work.json]   # 2.2.2 起含大小（shadow）
python -I -X utf8 gate_check.py --order <WO.md> --report <報告.md> --verdict <裁決.md>
python -I -X utf8 gate_check.py --verdict <裁決.md> --match <報告.md> <WO.md> --candidate <40 位>   # 裁決要指向這張工單的這個版次和這個 commit
python -I -X utf8 gate_check.py --match <報告.md> <WO.md>     # 逐條對照驗收條件
python -I -X utf8 gate_check.py --match <報告.md> <WO.md> --evidence-dir <證據資料夾>   # 再核對 AUTO 的證據紀錄
python -I -X utf8 gate_check.py --match <報告.md> <WO.md> --dispatch-log <DIRECTOR_LOG.md>   # 再和派工紀錄的雜湊比
python -I -X utf8 gate_check.py --match <報告.md> <WO.md> --evidence-dir <證據資料夾> --dispatch-log <DIRECTOR_LOG.md> --candidate <40 位>   # Strict 的審查要三個都給
python -I -X utf8 gate_check.py --test-request <申請.md>       # TEST REQUEST 欄位齊、單位 GiB、寫入量涵蓋 build + 擷取 + 快取（1.3.0）
python -I -X utf8 gate_check.py --hash <WO.md>                # 印工單 SHA-256（CRLF 當 LF 算）和要記進 LOG 的 DISPATCH 行
python -I -X utf8 gate_check.py --report-skeleton <WO.md> [--repo <checkout>] [--evidence-dir <證據資料夾>] [--out <報告.md>]   # 3.0.0 B8：印 TASK REPORT 骨架和收尾指令
python -I -X utf8 gate_check.py --preflight <報告.md> <WO.md> --evidence-dir <證據資料夾> --dispatch-log <DIRECTOR_LOG.md> --repo <受信任的 checkout>   # 舊審查升到新 Strict 前缺什麼
python -I -X utf8 gate_check.py --order <WO.md> --repo <專案 checkout> [--strict-base] [--config director_work.json]   # 2.2.2：BASE_REF 新鮮度
python -I -X utf8 gate_check.py --order <WO.md> [--strict]   # 4.0.0：C0 既有做法調查；--strict 連沒有 DW_RULES 的舊單也擋
python -I -X utf8 gate_check.py --report <報告.md> [--strict]   # 5.0.0：SELF_ACCEPTANCE、DOWNSTREAM_SYNC 平常 WARN，--strict 擋
python -I -X utf8 gate_check.py --after-verdict <裁決.md> [<裁決.md> ...] --repo <專案 checkout> [--orders <工單資料夾>] [--warn]   # 2.2.4，2.2.5 起預設 FAIL
python -I -X utf8 gate_check.py --sequence <WO.md> [<WO.md> ...] --dispatch-log <DIRECTOR_LOG.md> --repo <專案 checkout>   # 2.2.5：閘門順序
python -I -X utf8 gate_check.py --final <DIRECTOR 資料夾>   # 2.2.5：最終驗收的端到端證據
```

- 每個檔案印一行 `OK` / `FAIL`，有問題逐條列出；任何一個失敗就 exit 1。
- `--resume`（2.2.2）：檔案超過 `resume.max_bytes`（20480）或任一行超過 `resume.max_line_bytes`（4096）時印 `~ shadow: RESUME_SIZE <bytes> ... ~<token> tokens, longest line <行號>: <bytes>`，exit code 不變；加 `--strict` 才判不過。上限從 `--config`、檔案旁邊的 `director_work.json`、預設值依序取。瘦身用 `resume_archive.py`。
- `--order` 的 BASE_REF 新鮮度（2.2.2，從 DW-DS ds.3 移植）：在 `--repo`（預設是工單所在資料夾）先 `git fetch <remote>`（同一 repo 和 remote 一次執行只 fetch 一次），再拿 BASE_REF 的 commit 比遠端分支：一樣印 `~ BASE_REF <commit> = origin/main (fetched now)`；commit 不存在或落後印 `~ WARN BASE_REF: ...`（落後幾個 commit、該從哪裡開工），加 `--strict-base` 判不過。fetch 失敗、資料夾不是 git checkout、沒有 remote，都印 `not compared with the remote: ...`，不當作通過。BASE_REF 沒寫 commit（7–40 位十六進位）就不檢查、不印。開關：`director_work.json` 的 `"base_ref": {"check": true, "fetch": true, "strict": false}`，讀 `--config`，否則工單資料夾或上一層的 `director_work.json`。
- `--order` 的 C0 既有做法調查（4.0.0，P-RESEARCH）：`RESEARCH_CLASS = NEEDS_RESEARCH`（沒寫也算）的工單要有「## C0」節或 `PRIOR_ART = <檔>`（相對工單資料夾），至少 3 個候選列；缺了印 `✗ NO_PRIOR_ART`，太少印 `✗ PRIOR_ART_TOO_THIN`。檔頭有 `DW_RULES = 4.0.0`（或更新）才擋，沒有的舊單印 `~ WARN`，加 `--strict` 照擋。欄位空白、判定不在清單、全部落選卻沒寫 `BORROWED_FROM:` 印 WARN；`ROUTINE` 工單的 SCOPE 有還不存在的檔印 `~ WARN RESEARCH_CLASS_SUSPECT`。規則見 `docs/06b`。
- `--report`／`--verdict` 的 PO 簽核（5.0.0，C1A 裁定 5、28）：寫了 ART_PASS／已驗收（前後有「不」「未」「保留給 PO」這類否定的不算）就要有 `PO_ACCEPTANCE: <日期> <PO 原話出處>` 或 PO_ACCEPTANCE.json 的路徑；只有日期、PENDING_PO、範本的 `<...>` 都不算。平常印 `~ WARN SELF_ACCEPTANCE`。`--strict` 改成問題（exit 1）；6.0.0（KI-383）起驗收紀錄本身也查：`PO_ACCEPTANCE:` 寫的檔案或那一行不存在、json 裡沒有綁定成品和 PO 回覆訊息的 `accepted` 紀錄，一樣不過。KI-174 的 DOWNSTREAM_SYNC 也一樣；訊息裡附 `Allowed:` 寫法。
- `--after-verdict`（2.2.4，shadow）：在 `--repo` 解出每份裁決的 `CANDIDATE_HEAD:`，取其他候選都在它之前的那個（分不出就取 commit 時間最新的）當最後一份裁決。從它到 HEAD 的每個 commit，只要改到裁決 `ORDER:` 那張工單 SCOPE 以外、又不是文件的檔，就印 `~ WARN LATE_COMMIT <sha> <標題>: <檔案>`，exit code 不變；加 `--strict` 印 FAIL、exit 1。文件指 `DIRECTOR/` 資料夾底下的檔，和 `.md`、`.rst`、`.txt`。工單依序在 `--orders`、裁決所在資料夾、`../orders` 找；找不到就把每個非文件的檔都算進去，並在標題寫明。候選解不出、HEAD 不含候選，印 `NOT_CHECKED`，不當作通過。只讀（`git rev-parse`、`rev-list`、`diff`、`log`）。
- `--after-verdict` 2.2.5 起（WO-DW-225 B4）：預設 FAIL（`~ FAIL LATE_COMMIT`，exit 1），工單 SCOPE 裡的程式碼也算；文件多了頂層 `docs/` 資料夾。裁決的 `CANDIDATE_HEAD` 已不在 HEAD 的歷史裡（分支被改寫）印 `~ FAIL REWRITTEN`。`--warn` 回到 WARN、exit 0（導入舊專案用）；`--strict` 照收，等於預設。**這是有意改變的行為**：2.2.4 會過的「裁決後只改 SCOPE 內程式碼」現在不過，要再審、寫指向新 commit 的裁決。
- `--sequence`（2.2.5，B3，Standard / Strict；Direct 印 SKIP）：
  - 核准要早於 worker 的第一個動作。核准是 LOG 裡最早一行整行的 `PLAN_APPROVED <WO-ID> ...`，沒有就用最早的 DISPATCH 行；時間取那一行的 `<日期 時間 [時區]> |` 欄，沒有就取上方最近的有日期的標題或行。LOG 只往下加，所以比上面的行（標題除外）還早的時間，當作上面那行的時間。第一個動作是 `git log --all` 裡標題以工單編號開頭的最早 commit（author 時間）。核准晚於它、或完全沒有核准，FAIL；沒有 commit 或核准沒有時間，印 NOT_CHECKED。
  - 每張工單要有自己的規格審查：LOG 裡整行 `SPEC_REVIEW <WO-ID> tokens=.. issues=.. adopted=..`，或 `reviews/` 下檔名含工單編號的 `*SPEC_REVIEW*` 檔。都沒有就 FAIL。
  - 審查要來自別的 session：規格審查的 `session=`（或審查檔的 `SESSION_ID:`）要和寫工單的（DISPATCH 行 `| session=`，或工單的 `SESSION_ID:`）不同；裁決（檔名含 VERDICT 和工單編號）的 `SESSION_ID:` 要和 TASK REPORT 的不同。相同 FAIL，缺一邊印 `~ WARN SESSION`。
  - 每張工單印一行 `OK` / `FAIL` / `WARN` / `SKIP sequence <工單> (GOVERNANCE x)`。只讀（`git log`）。
- `--final <資料夾>`（2.2.5，B5）：DIRECTOR 資料夾（或含 `DIRECTOR/` 的資料夾）的 `evidence/E2E/` 沒有非空的檔就 FAIL。3.0.0（D2，硬底線）：還要真的跑完而且成功——任何紀錄有非零結束碼（`EXIT_CODE: 1`、`exit=1`、`Command exited with code 1`），或有一行以 `FAIL`、`FAILED`、`ERROR:`、Python traceback 開頭，或有一行 `RESULT`／`STATUS`／`VERDICT: FAIL|FAILED|ERROR|BLOCKED|PARTIAL`（3.0.0 B2，取自 agy.6；不分大小寫），或寫了「N failed」（N ≥ 1），就 FAIL；至少一份紀錄要有明確的成功結束（`EXIT_CODE: 0` 或 `RESULT: PASS`），否則 `E2E_INCOMPLETE`；不是 UTF-8 文字的紀錄也 FAIL（`evidence/E2E/` 只放文字 log）。舊的失敗紀錄留著會一直擋，修好重跑後移到別的資料夾。3.0.0 B12（取自 agy 2.6.0-agy.5）：`--final <資料夾> --skip-old-e2e` 不算 `CANDIDATE:` 寫的是 DELIVERY.json 候選以外 commit 的紀錄（每份印一行 `~ E2E_SKIPPED`，交付合約那邊也一樣）；全部都是舊紀錄就 FAIL（交付的 commit 沒有紀錄）；沒寫 `CANDIDATE:` 的紀錄照算。預設關；只配 `--final`。`--warn` 對 `--final` 無效。提示（不會 FAIL）：E2E 紀錄沒有 `ENTRY_POINT:` 行；DECISION_REGISTER.md 的 DD 表沒有「驗收案例」欄，或某條 DD（SUPERSEDED 除外）的驗收案例是空的，印 `~ WARN DD_CASE`。
- 長路徑（2.2.5，B11）：git 報 `Filename too long` 時，`gate_check` 和 `scope_check` 印一行 `path too long for git on Windows: <路徑> (<n> characters, <m> over the 259 Windows allows)`，再附處理方式（換短一點的 origin／worktree 資料夾）。
- 沒填的範本一定不過（`<...>` 算沒填）。SCOPE / FORBIDDEN 不能寫 `**`，每條指得出檔或資料夾：有 `/`、萬用字元、副檔名，或磁碟上有；怪名字用反引號包。FORBIDDEN 可寫 `ACTION:`、`OUTSIDE_SCOPE`（`paths.md`）；SCOPE 全是單一檔案、不是共用 checkout 就只提醒。`AUTO` 列有 `CHECKS` 就由指令判；沒有的，「怎麼驗」要有指令或檔案，「預期」要能對照（`PASS` 要有指令）。舊版派出、沒改過的不重驗（6.1.0）。
- `dispatch_check.py --order` 一次查完（6.0.0 KI-384、KI-398、KI-392、KI-420、KI-425）：也跑 `gate_check.py --order`，欄位、驗收、六欄、「想過」和索引的重點空白就 exit 1。`DW_RULES` 是 6.0.0 以前的，或專案自己的格式，只列出來不擋。「想過」合法的寫法：比過什麼和理由、`照他說的：<原話>`、`不用，只跑驗證`；小東西不用開工單。另外列出（都不擋）最像的三個同類檔、以前的結論、引用的決定和當時的原話、沒寫「這次只做」「交接寫在」。結尾印 `ORDER_LOOKED_AT`、`ORDER_NOT_LOOKED_AT`。
- 沒裝 hook 的專案（6.0.0 KI-385）：`doctor.py` 會說沒有使用紀錄是因為沒裝 hook，並列出派工前、收工前要由總監自己跑的工具。
- RESULT 寫 PASS 但有 `NOT_RUN` 的測試、越界或沒查範圍，都不過。
- 4.0.0 B7（N13，BREAKING）：RESULT 寫 PASS 還要附實際輸出：報告寫到的檔案真的存在（從報告所在資料夾或目前資料夾找：log、證據紀錄、截圖），或貼一段 ``` 指令輸出（裡面有報告自己 RESULT 行的那段不算）。兩樣都沒有：`RESULT PASS with no real output`，不過。分頁內容（L-400-02）：報告寫著還有下一頁（`has_more: true`、`next_cursor` / `next_offset` / `next_page` 有值、`page 1 of 3`、`第 1 頁／共 3 頁`），又沒寫 `PAGES: n/n`，就不過；句子說的是別的事，總監讀過記一句才放行。
- 只查格式和用詞，內容對不對要看證據。
- `  ~ ` 開頭的是提示，不會讓檔案失敗：舊格式工單沒有「類型」欄、沒有 REVISION 或 TRACES_TO、驗收表還有結果欄，報告沒有 ACCEPTANCE 表。照新範本補上就不會再出現。
- 工單有 `REVISION` 就要是數字；大於 1 時變更紀錄（`templates/work_order/change_log.md`）要有 2 到 n 每一版的列。「類型」只能是 `AUTO / REVIEW / PO`。
- 工單可以加 `CHECKS:` 清單，每條 AUTO 條件一行 `- AC-1: ["python", "-I", "-m", "unittest", "tests.test_parser"]`：總監核准的檢查指令，JSON 字串陣列，不經 shell。工單雜湊包含它，所以派工時的 DISPATCH 行已經把它鎖住。`--order` 查格式（要能解析成非空的字串陣列）、AC 要存在而且類型是 AUTO、同一 AC 不能寫兩行；Strict 工單有 AUTO 條件卻沒有 CHECKS 只印提示。` #` 之後會被當成註解切掉；指令裡要有 ` #` 時，整個項目用反引號包起來。
- `--match 報告 工單`（可重複）：工單每條 AC 在報告都有一列，不多不少；狀態要在該類型允許的範圍（`vocabulary.json` 的 `ac_worker_statuses`），所以 REVIEW 或 PO 條件填 PASS 會失敗；PASS 要有證據、PASS / FAIL 要寫實際；有一列是 FAIL / BLOCKED / UNVERIFIED 時 RESULT 不能是 PASS；報告的 `ORDER_SHA256` 要和工單現在的雜湊相同。工單沒寫類型的 AC 當 AUTO 查，另印提示。同時給 `--order` 和 `--report` 不會自動對照，行為和以前一樣。
- `--match` 的 `KEPT`（6.0.0，KI-459）：這張單改了 BASE_REF 就有、使用者看得到的檔（網頁、樣式、圖片；驗收寫「視覺」時是 SCOPE 裡任何檔），或工單列了「原本有的：」，報告卻沒有 `KEPT:`，印一行 `~ WARN KEPT_MISSING`，不影響結束碼。只加新檔、只改標籤中間的字、工單或報告寫了「不用／N/A 原因」都不提醒；查不出改了什麼印 `~ NOT_CHECKED KEPT`。
- 驗收表（工單和報告都查）：同一個 AC 出現兩列、表頭有兩欄同名、某列欄數和表頭不同，都失敗，不會悄悄取最後一列。反引號裡的 `|` 和寫成 `\|` 的 `|` 不會被當成欄位分隔。
- `--evidence-dir <資料夾>`（配 `--match`）：AUTO 條件填 PASS 時，證據欄要寫 `evidence_record.py` 產生的 `.json` 檔名，檔案在這個資料夾裡；紀錄的指令 exit 0、沒逾時、產物沒有缺；紀錄的 git HEAD 要和報告的 HEAD 相同，所以最後一次 commit 之後再記。檔案要有 `run` 寫的每個欄位而且型別正確（`schema, label, command, cwd, started, finished, exit_code, timed_out, git, artifacts`），缺一個或型別不對就不算證據，例如只有 `{"exit_code": 0}` 的檔案會失敗；沒有 `schema` 的舊紀錄照舊讀。舊紀錄、沒有 git HEAD 的紀錄、紀錄時有未提交的改動、label 不是這條 AC：Strict 失敗，Standard 只印提示；一份紀錄要給兩條 AC 共用，label 寫兩個（`--label "AC-1 AC-2"`）。Strict 另外要 `schema` 是這版讀得懂的（Standard 提示），`git.dirty` 要明寫 false。紀錄列出的產物會重新算雜湊（相對路徑以紀錄的 cwd 為準），不見或變了：Strict 失敗，Standard 提示；沒有 cwd 的舊紀錄不重算，只提示。報告的 HEAD 要是 7 到 40 位十六進位：Strict 失敗，Standard 和 `--report` 只印提示。工單有 CHECKS 時，紀錄的 command 要和這條 AC 核准的指令完全相同：Strict 失敗，Standard 提示。用 `run --order <WO.md>` 記的紀錄有 `order` 欄（工單 ID、REVISION、雜湊；雜湊和 `--hash` 印給 DISPATCH 行的是同一個），要和工單現在的 ID、版次、雜湊相同；工單改版後要沿用舊證據，總監在 `--dispatch-log` 寫整行 `EVIDENCE_EQUIVALENT <WO-ID> rev=<舊> sha=<舊雜湊> to rev=<新>`（和 DISPATCH 行一樣只認整行，引文、縮排、code fence、寫在別的句子裡都不算），否則 Strict 失敗、Standard 提示。沒有 `order` 欄的紀錄：REVISION 1 照收，印 `WARN evidence not bound to the order`（下一個 MAJOR 起必填 `--order`）；REVISION 2 以上 Strict 失敗、Standard 提示。不加這個參數就和以前一樣，只查有沒有寫證據。這裡只讀紀錄、不重跑；只有 `evidence_record.py verify --rerun --order ...` 才算重跑驗證。紀錄是 worker 自己寫的 JSON，只證明指令跑過而且通過，不證明它測對了東西。
- `--dispatch-log <DIRECTOR_LOG.md>`（配 `--match`）：LOG 裡要有 `DISPATCH <WO-ID> rev=<n> sha=<64 位雜湊>` 一行（`--hash` 會印好給你貼；WO-ID 是工單標題第一個字或檔名，同一工單以最新一行為準），工單現在的雜湊要和它相同。worker 改工單（放寬條件、刪 REVIEW / PO 列、把 REVIEW 改成 AUTO）後重算 `ORDER_SHA256`，報告和工單彼此一致，只有這條會查出來。DISPATCH 必須獨占一行（前面可有 `<日期> |` 欄、後面可有 `| <依據>` 欄）；寫在說明裡、縮排、`>` 引用或 ``` / ~~~ 圍欄裡的都不算。LOG 沒有這張工單的紀錄：各治理模式都失敗。工單標題和檔名的編號要一致，報告 ORDER 行也要指向這張工單。最新一行的 `rev=` 要等於工單的 REVISION，不同就失敗。
- 報告的 `ORDER: <檔名> REVISION <n>` 要和工單的 REVISION 相同，不同就失敗（報告回答的是另一版工單）；沒寫 REVISION：Strict 失敗，Standard 提示。
- `--candidate <40 位>`（配 `--match`）：審查的 commit，總監自己用 `git rev-parse <worker 分支>` 取得，不抄報告。報告的 HEAD 要是它（Strict 以外字首相同即可），每份證據紀錄的 git HEAD 也要是它（Strict 要完全相同）。不是 40 位十六進位就 exit 2。
- **Strict 的審查綁在一個 commit 上**：Strict 工單做 `--match` 時，沒給 `--candidate`、沒給 `--dispatch-log`、有 AUTO 列填 PASS 卻沒給 `--evidence-dir`、報告 HEAD 不是完整 40 位，都失敗；舊紀錄和沒有 git HEAD 的紀錄也失敗。v0.12 的 Strict 審查指令要補上這三個參數。
- `--preflight 報告 工單`（可重複，只讀）：舊版本做的審查要照現在的 Strict 重審前，逐項列出缺什麼，一項一行 `LACKS`：報告 HEAD 不是 40 位（給 `--repo` 時在那個 checkout 解出完整 commit；解不出來就要 worker 重交）、報告 `ORDER:` 行沒寫 REVISION、LOG 沒有這一版的 DISPATCH 行、AUTO 條件沒有 CHECKS（要用核准重跑就要補）、證據紀錄沒有支援的 schema、git.head 不是 40 位或 `git.dirty` 不是 false（要重新收證）。沒給 `--evidence-dir` / `--dispatch-log` 的部分印 `NOT_CHECKED`。有缺就 exit 1。
- `--report-skeleton <WO.md>`（3.0.0 B8，取自 dshdw 2.2.2-ds.3）：照工單印一份 TASK REPORT 骨架，ORDER、ORDER_SHA256（和 `--hash` 同一個值）、治理模式、HEAD／分支（`--repo`，預設工單所在的 repo；detached 不寫分支）、WORKTREE 行（用 `worktree.py` 算）、E 節每條 AC 一列都先填好，其餘留 `<...>`；後面印收尾要跑的指令：有 CHECKS 的 AUTO 條件印 `evidence_record.py run --order`，再印 `scope_check.py` 和 `gate_check.py --match`（Strict 另加 `--candidate` 和 `--dispatch-log`），路徑有空白會加引號。`--out <檔>` 把骨架寫進檔案、已有的檔案不覆蓋（exit 1）；不加 `--out` 時骨架和指令都印出來，指令段在 `=== COMMANDS (not part of the report) ===` 之後。只能單獨用，不能和其他模式一起。骨架沒填完就交件，`--report` 會因為留著 `<...>` 失敗。5.0.0 起（KI-216）骨架也寫 `PO_ACCEPTANCE`（在 RESULT 前面）、`RESEARCH`（工單寫 ROUTINE 就填 N/A，有 C0 節或 PRIOR_ART 檔就填它）、`REFERENCES_TRIED`、`BLOCKED_BY_GUARD`、`REVIEW_PACK`；不適用寫 NONE，留著骨架原本的 `<...>` 一樣會讓 `--report` 失敗。只在特定情況才寫的範本欄位（KNOWN_DEFECTS、CANDIDATE_ID、DOWNSTREAM_SYNC 等）列在指令段最前面的註解行；範本每一欄不是在骨架裡，就是在 `gate_check.py` 的 `SKELETON_LEAVES_OUT`，selftest 會比對。
- `--hash`：派工時記下，交件時比對。**這是事後偵測，不是事前防止**：任何人都還是改得動工單，只是改了會被查出來；沒有派工紀錄就查不出「改完重算」。
- 固定用詞（判定、下一步、RESULT、治理模式、證據等級）只在 `vocabulary.json` 定義；改用詞時改它，再改 selftest 點名的文件和範本。
- **初衷卡與 PO 看過的紀錄（2.1，shadow：只加 `~` 提示，exit code 不變；沒有新欄位的舊工單照樣通過）**：
  - `--brief BRIEF.md` 單獨用：印 `BRIEF_REVISION = <版次>` 和 `BRIEF_FINGERPRINTS_V1 = {"B-2": "<64 位>"}` 兩行，貼進工單表頭。指紋是 sha256(`brief-row-v1\n` + `[ID, 類別, 內容, 怎麼算做到]` 的精簡 JSON)；同一編號兩列或欄數不是 4，印 `~ BRIEF_UNCONFIRMED`（依據未確認），不給指紋。
  - `--brief` 配 `--order` / `--match` / `--preflight`：工單記的列變了，印 `~ BRIEF_STALE <WO> <B> <AC-1,AC-2>`（舊條件驗過，新條件待重驗）；工單沒有追溯欄時寫 `WHOLE_ORDER`；版次沒升卻內容變了另註「同版內容有變」；列被刪掉寫「需求已取消，待調整範圍」。工單追溯了 B 卻沒記指紋，印 `~ BRIEF_UNCONFIRMED`。
  - `--brief BRIEF.md --snapshot <資料夾>`：只收狀態 LOCKED、有版次的初衷卡，否則 exit 2。快照原子寫入：同資料夾暫存檔、fsync、改名；同內容的舊檔保留。寫完印 `BRIEF_LOCKED rev=<n> sha=<雜湊> snapshot=<路徑>`，整行寫進 DIRECTOR_LOG；快照的雜湊記進同資料夾的 `HASHES/`（和核准的檢查、快照一起在 spec_gate 的鎖裡寫，別的核准正在寫時報 HISTORY_BUSY），資料夾已經被動過（`spec_gate.py check` 會報 `APPROVAL_BROKEN` 的情形）就 exit 2、不寫（5.0.0 KI-219）。再加 `--dispatch-log` 時，以最新一行 BRIEF_LOCKED 為依據：現在的初衷卡不是它（例如定版後的草稿），就改拿快照比，並印 `compared with the locked snapshot`。
  - `--hash <WO.md> --snapshot <資料夾>`：另存 `<WO-ID>-rev<n>-<雜湊>.md`。`--match ... --order-history <資料夾>`：用 EVIDENCE_EQUIVALENT 沿用的證據，拿舊工單記的指紋比；條件變了印 `BRIEF_STALE`，找不到舊工單印 `BRIEF_UNCONFIRMED`（沿用依據未確認）。2.2 起 `evidence_record.py verify --rerun` 加 `--brief` / `--order-history` 也用同一個函式做這項比對（見 evidence_record 第 10 點）。
  - `--po-acceptance PO_ACCEPTANCE.json [--candidate <40 位>]`：檢查 PO 驗收紀錄（schema `po-acceptance-v1`），必填 candidate_id、commit（40 位）、entry、manifest_sha256、offered_message_ref；outcome 是 seen / changes / accepted 時還要 reply_ref，還沒回覆寫 null。少綁一項、雜湊不是 64 位、commit 不是 `--candidate`，印 `~ UNBOUND_PO_REPLY`；綁好的印 `~ PO_ACCEPTANCE <候選 ID>: <commit 前 12 位> <入口>: 已驗收 (<訊息>)`。
  - 裁決可加 `ORDER_SHA256:`、`REPORT_SHA256:`（`--hash` 的值）。`--verdict ... --match` 時值不是現在的雜湊，印 `~ VERDICT_RECORD`。
- **PO 驗收綁到成品本身（2.2，F09，shadow：只改 `~` 提示的內容，exit code 不變）**：
  - `--po-acceptance` 另外核對成品檔：從 `--artifact-root <資料夾>`（預設：驗收紀錄檔所在的資料夾）讀 `entry`，要是這個資料夾裡的檔；紀錄有 `entry_sha256` 就要相同。選填的 `manifest` 欄寫 manifest 檔的路徑，要算得出 `manifest_sha256`。
  - 檔不見、雜湊不同、入口在資料夾外、同一個 `reply_ref` 用在兩份不同成品（候選 ID、commit、入口、兩個雜湊任一不同），都印 `~ UNBOUND_PO_REPLY`，不再印已驗收。
  - 沒有 `entry_sha256` 或沒列 `manifest` 路徑的舊紀錄照讀，印 `~ PO_ACCEPTANCE … PO 回覆 accepted，成品待核對（沒核對的項目）`，不算已驗收。要升成已驗收：補 `entry_sha256` 和 `manifest` 兩欄。
- 證據紀錄有 `log_error`（2.2，F15：`run --log` 寫到一半失敗）：Standard 印提示「its --log was not written in full」，Strict 失敗。重新記一次就好。
- 已有舊檔案的專案導入時：`--warn` 只警告、exit 0；`--since YYYY-MM-DD` 跳過較早的檔案（工單看 ISSUED_BY、RESUME_STATE 看 UPDATED、報告和裁決看第一個日期）；找不到日期的檔案無從比較，也跳過，印 `UNDATED` 並在最後一行另計，要查它就不加 `--since`。先用 `--warn` 看全貌，新工單再用 `--since` 嚴格檢查。舊檔案不追溯修改。

## safety_gate.py（3.0.0，D1）

```text
python -I -X utf8 safety_gate.py --lock-tests <測試檔...> [--repo <repo>]   # 印 TESTS_LOCKED 清單，貼進工單
python -I -X utf8 safety_gate.py --plan-hash <PLAN.md> --order <WO.md>   # 印 PLAN_APPROVED 行，寫進 DIRECTOR_LOG
python -I -X utf8 safety_gate.py --show [--config director_work.json]    # 印目前的強度和每個開關
```

合併 dshdw ds.7 和 agydw 的 `safety_gate.py`。只管 Standard / Strict 工單，Direct 不管。規則由 `gate_check --order` 和 `--match` 執行（`--match` 也收 `--repo`、`--config`）：

| 開關 | light | standard（預設） | strict | 作用 |
|---|---|---|---|---|
| `tests_first` | 關 | 開 | 開 | 工單要有 `TESTS_LOCKED`（`- <路徑> sha256=<64 位>`，或 `- NONE  # 原因`；空的清單、沒寫原因的 NONE 都 FAIL）；鎖住的測試檔變了就 FAIL。`--match --candidate` 從候選 commit 讀檔（`git cat-file`），所以 commit 進去的改動也抓得到 |
| `plan_gate` | 關 | 關 | 開 | `--match` 有 DIRECTOR_LOG 時，要有 `PLAN_APPROVED <WO> sha=<64 位>`；`<WORK_DIR>/<WO>/PLAN.md` 只能多打勾，而且每項都要打勾 |
| `spec_review_for_standard` | 關 | 關 | 開 | `--match` 也要有這張工單的 SPEC_REVIEW（log 行或 reviews/ 檔） |
| `stop_after_rounds` | 0 | 0 | 1 | 工單的 `STOP_AFTER_ROUNDS: <數字>` 不能超過這個數（0 = 不查）；沒寫就不過，附 STOP_RULES 那一句請人填，不從句子裡讀（6.1.0 KI-515） |
| `prefer_auto` | 關 | 關 | 開 | 沒有 AUTO 驗收條件時給 `~` 提示（不擋） |

- 設定：`director_work.json` 的 `"strength"`，和選用的 `"safety": {開關: 值}`。沒給 `--config` 時，讀工單資料夾或上一層的 `director_work.json`；都沒有就是預設強度。`setup_check` 也會檢查這兩個欄位。
- 不准自己放鬆（硬底線）：`strength` 設成 light，或某個開關比強度鬆（開改關、`stop_after_rounds` 改 0 或改大），Standard / Strict 工單 FAIL，除非 `PO_PENDING.md` 有一筆寫明這個開關（例如 `strength`、`tests_first`）、狀態 answered 或 closed、有 ANSWER 的紀錄，這時改成 `~` 提示。調嚴不需要 PO。6.0.0（KI-408）：還要總監讀完原話、用 `consent.py judged <J-編號> 同意` 記一格；沒記、不同意、不確定都照預設的嚴格度，訊息會印出原話請總監讀。有同意也有拒絕時看 `CREATED` 較晚的那一筆。
- 值的型別不對（`"strength": "lite"`、`"tests_first": "no"`、`stop_after_rounds` 給負數或 true）、不認得的開關、讀不了的設定檔：FAIL，不會往寬鬆的方向猜。
- 變體預設強度（3.0.0 B15，dsh 回報）：預設是 standard；變體在 tools/ 旁邊的 `adapters/<名稱>/VARIANT.json` 寫 `{"default_strength": "light"}`（dshdw 照規格預設 light），就不必覆寫 `safety_gate.py`（同一個檔的 `approval_how`／`approval_verify` 是 spec_gate 訊息裡的核准方法，KI-214）。規則 repo 和裝好的 `DIRECTOR/` 都是 `tools/` 和 `adapters/<名稱>/` 並排，兩邊都讀得到。這個預設和 standard 一樣算預設（設成它不用 PO 回覆）；`--show` 多印一行 `~ default strength <強度> from <檔>`。檔案讀不了、值不是三種強度之一、兩個檔不一致：FAIL，預設維持 standard；沒有這個鍵就是 standard。
- 限制：把 `"strength": "strict"` 整行刪掉會回到預設強度，這個工具看不出來；要靠 git 歷史或總監審查。
- 預設強度（standard、沒設開關）不印 `SAFETY` 提示；其他強度印一行 `~ SAFETY strength …`，列出開著的閘門。
- 大小上限和保護測試（3.0.0 B4，總監決定，取自 agydw／dshdw ds.4 B1、B5；`scope_check.py` 執行，見該節）：有宣告才查，三種強度都一樣。`director_work.json` 最上層的 `order_limits`（`max_files_per_order`、`max_lines_per_order`、`max_test_lines_per_order`，只對 Standard / Strict 工單）和 `protected_tests`（glob 清單）；值不是 0 以上的整數、不認得的鍵、`protected_tests` 不是字串清單，`scope_check` 判 NOT_RUN，不往寬鬆猜。沒有移植：dshdw 舊的 `sdd` 區塊。

## release.py（2.2.2）

```text
python -I -X utf8 tools/release.py                    # dry run：fetch 和所有檢查都跑，列出會做的遠端動作，遠端不變
python -I -X utf8 tools/release.py --execute          # push → tag → GitHub Release，每步驗證
python -I -X utf8 tools/release.py --execute --tests-here   # 雲端沒有這個提交的綠燈時，新測試在這台電腦跑三輪（可能幾小時）；不加就停下
python -I -X utf8 tools/release.py --merge [--execute]   # 和遠端主線分岔時：開 release/<版本> 合併（dry run 只用 merge-tree 預測衝突）
```

- 從 DW-DS ds.3（`claude/ds3-tools`）移植；DSH／ds 專屬的部分拿掉。3.0.0 起版號整組比較（上游版號＋`-<label>.N` 一起比，計畫 6.9-3）：3.0.0 B14 起工具也照 DW 系列的規定（SPEC §1-8）：序號接續同一個標籤的前一版，只收前一版加 1（例如 cdx.11、agy.7、dsh 的 ds.8），從 1 重來、跳號都停，NEXT 印出該用的版號；這個標籤還沒有 tag 時序號不限，重跑（tag 已在 HEAD）不再查。
- 4.0.0 B8a：變體標記改成 PEP 440 的 `+<label>.N`（例 `4.0.0+cld.2`）。舊的 `-<label>.N` 照樣讀、照樣能發，但多印一行 `~ WARN VERSION_MARK`；排序 `x.y.z-<label>.n` < `x.y.z` < `x.y.z+<label>.n`，同一個標籤的序號跨新舊標記接著算（`v4.0.0-x.2` 之後是 `4.0.0+x.3`）。遠端已經有這個標籤的 `+` tag 時，再用 `-` 就停。5.0.0（KI-092）起新版號用 `-` 一律停（`STEP FAIL: version`，NEXT 印出該用的 `+` 版號）；pip／packaging 把 `4.0.0-cld.3` 讀成 4.0.0 的 post-release，和 `+` 排序對不上；已在遠端、指向 HEAD 的舊 tag 重跑只重查、不停。`--first-release`（5.0.0 KI-091）：遠端還沒有這個分支時用，掃描改成 HEAD 的每個檔和每個 commit（對空樹），遠端已有分支就停。版號解析在 `_common.py` 的 `parse_version`／`version_key`，各工具共用。
- **從 commit 發版，不從工作樹**：VERSION 和 CHANGELOG.md 用 `git show HEAD:VERSION` 讀。有追蹤中的檔案改了沒 commit（含 staged），dry run 也一樣停在 `STEP FAIL: worktree`，印出是哪些檔（VERSION 改了會印工作樹和 HEAD 各是哪一版）和 `NEXT:` 下一步（commit 或還原）。未追蹤的檔不算。
- 步驟：fetch（只更新 remote-tracking 和 tag）→ worktree → 比對 `<remote>/<branch>`（UP_TO_DATE／AHEAD 可發；BEHIND 停；DIVERGED 停，或 `--merge`）→ version（HEAD 的 VERSION＝CHANGELOG 第一個 `## `；tag 還不在遠端或已指向 HEAD；排序高於遠端所有 tag；5.0.0 C2W（KI-195）：這一版的標題寫了日期就要等於發版當天，不符就停，訊息寫出要改成的日期；重跑不再比對）→ readme（3.0.0：HEAD 有 `tools/readme_check.py` 才跑 `readme_check.py --rev HEAD`，沒有 exit 0 加 PASS 行就停；沒有這支工具的 repo 印 SKIP）→ selftest（預設 `python -I -X utf8 tools/selftest.py`；6.0.1 KI-508：這個提交在 GitHub 全套全綠就採用，沒有就停，`--tests-here` 才在本機跑；專案自己的指令照舊在本機跑）→ regress（5.0.0 C2W，KI-004：HEAD 有 `tools/regress_all.py` 才跑 `regress_all.py --new --count 3 --since <上一版>`，上一版是 CHANGELOG 裡這一版下面的版本標題，沒有就是 0.0.0；結尾不是 `REGRESS: PASS` 就停；沒有這支工具的 repo 印 SKIP；6.0.0 KI-492：這個提交在 GitHub 跑過同樣的重複測試而且全綠，就不在本機再跑一次）→ kept（6.0.0 KI-407：`regress_all.py --kept previous`，上一版有的東西少了一樣、或 `tools/KEPT.json` 還有 `not_proven` 就停）→ 公開掃描 `<remote>/<branch>..HEAD`：路徑（`DIRECTOR/`、`CLAUDE.local.md`、`.claude/settings.local.json`、Claude session 紀錄）、新增行和 commit 訊息（3.0.0 B9：直接用 `privacy_scan.py` 的規則和允許清單，只有一份：磁碟代號路徑、使用者資料夾 `/Users/<名稱>` `\Users\<名稱>` `/home/<名稱>`、email、token 格式、其他專案代號和帳號名、私人詞；另加 `secret_mask.py` 像真值的 `key = value`）、作者／提交者 email；noreply 和 `*.invalid` 地址只在 commit 訊息（Co-Authored-By）和作者／提交者欄位放行，寫在檔案裡照樣停；命中的 email 遮成 `al***(17)` 這種樣子印；PATH 上有 gitleaks 也一起跑 → privacy（3.0.0：和 `privacy_scan.py --rev HEAD` 同一套規則，讀 HEAD 的每個檔和路徑，不只改動；任何 HIT 或讀不懂的允許清單都停）→ delivery（3.0.0 B3，C2 硬底線，取自 cdx_release：`<director>/evidence/DELIVERY.json` 存在時跑 `delivery.py check --delivered <驗過的 commit>`，要 exit 0 加 `DELIVERY_CHECK: PASS`；紀錄之後又 commit 是 `HEAD_MOVED`，停；沒有紀錄印 SKIP）→ push（不 force；3.0.0 B3：push 的是 state 步驟後釘住的那個 commit `<sha>:refs/heads/<branch>`，不是 push 當下的 HEAD；檢查途中 HEAD 動了就停；push 前再 ls-remote 一次，不是檢查時看到的遠端（或就是這個 commit，重跑）就停：遠端在驗證後動了）→ annotated tag（打在驗過的 commit；`--execute` 時打 tag 前、建 Release 前各再確認一次遠端分支還是它）→ `gh release create --verify-tag --latest`，notes 取 CHANGELOG 該段 → describe（3.0.0 B5，取自 dshdw 2.4.0-ds.6）：GitHub repo 說明裡的每個版號（`x.y.z`、`x.y.z+<標籤>.<n>` 或舊的 `x.y.z-<標籤>.<n>`，前面有 `v` 就保留）換成這次的版號，`gh repo edit --description` 後再 `gh repo view` 確認；說明裡沒有版號、已經是這個版號印 SKIP；本機沒有 gh 印 SKIP（總監決定：發版不因此停，說明請手動改）；改了卻沒顯示、`gh repo edit` 失敗就停（分支、tag、Release 都已留著）。`--merge --execute` 時驗的是合併出來的 commit；它不是交付紀錄裡的 commit，有 `DELIVERY.json` 就會停（照 C2：只發交付驗過的 commit），要先把合併結果重新驗過、記錄交付再發。
- 5.1.0（KI-331）：selftest 步驟只認完整測試。設定的指令帶 `--quick`、`--changed`、`--only`、`--install-only`、`--part`、`--without-git`，或最後一行寫著 `NOT_RELEASE_EVIDENCE`、`INSTALL_ONLY`、`only=` 就停下；專案自己的測試指令不受影響。
- 重跑時已完成的步驟印 `SKIP`（分支已是 HEAD、tag 已指向 HEAD、Release 已存在）。
- 結尾 `RELEASE: DRY_RUN|DONE|FAIL`；失敗時 `STEP FAIL: ...` 和 `NEXT: ...`。exit 0 乾淨或完成、1 某步失敗、2 不能跑。
- 設定：`--config director_work.json` 的 `"release"`（`remote`、`branch`、`title`、`tag_message`（`{version}` 會代入）、`selftest`、`gh_repo`、`director`（3.0.0 B3：DIRECTOR 資料夾，相對 repo，預設 `DIRECTOR`；`--director` 優先））；沒寫用預設，不認得的鍵直接拒絕（exit 2）。
- 只在發版時跑，不是每輪步驟。push、tag、Release 仍要 PO 核准（`docs/08`）。

## privacy_scan.py（3.0.0）

```text
python -I -X utf8 tools/privacy_scan.py                 # 工作樹：追蹤中＋未追蹤（不含 ignore 的）
python -I -X utf8 tools/privacy_scan.py --rev HEAD      # 某個 commit 的檔（release.py 用這個）
python -I -X utf8 tools/privacy_scan.py --words <檔>    # 另加私人詞（真名、真 email），一行一個
```

- 讀每個檔的每一行和每個路徑名稱（`release.py` 的公開掃描只看這次改動，舊的漏洞看不到）。二進位檔（有 NUL）跳過並計數。
- 規則：`drive_path`（`<碟>:/`、`<碟>:\`；工作區一律寫 `<WS>`）、`user_folder`（`/Users/<名>`、`\Users\<名>`、`/home/<名>`）、`email`、`token`（`secret_mask.py` 的格式）、`code_name`（擁有者其他專案的代號，在工具裡用跳脫字元存，工具不會掃到自己）、`owner_handle`（擁有者帳號名，公開 repo 網址以外）、`lesson_code`（來源專案的教訓代號：兩個英文字母、一槓、兩三位數字；公開文字一律寫中性編號 `L-400-01` 這類，對照表不進 repo，4.0.0 B9b）、`private_word`（`--words` 或 repo 根目錄的 `privacy_banned.local.txt`；這個檔只放本機，用 `bootstrap_repo.py --add privacy_banned.local.txt` 讓 git 忽略）。
- 每個 HIT 印 `HIT <規則> <路徑>:<行>` 和遮住的片段，原文不整段印出。結尾 `PRIVACY_SCAN: CLEAN|FAIL|INVALID`；exit 0／1／2。
- 允許清單 `tools/privacy_allow.txt`：一行 `<規則>: <regex> | <理由>`，沒有理由、規則不認得、regex 壞掉都是 INVALID。允許只蓋住它自己對到的那一段，同一行別的私人資料照樣 HIT。清單只放公開 repo 網址、測試網域（example.invalid、example.com）和 DW 系列自己的公開名稱；其他的改檔案，不加例外。
- 已知限制：真名只能靠本機詞表，CI 上沒有這個檔就查不到；Git Bash 的 `/<碟>/` 路徑形式不算磁碟路徑。

## base_sync_check.py（3.0.0）

```text
python -I -X utf8 tools/base_sync_check.py --base <基板 BASE_VERSION 的 checkout> [--variant .] [--registry adapters/<平台>/BASE_SYNC.json]
```

- 規格 6.1、C7：變體 = 基板原樣＋`adapters/<平台>/`。原本寫在 cld 的 `adapters/claude/`，3.0.0 B6 升到基板，每個變體跑同一支。
- `--variant` 預設目前資料夾；`--registry` 預設變體裡唯一的 `adapters/*/BASE_SYNC.json`，沒有或不只一個就印 cannot run（exit 2）。
- 3.0.0 B11：基板標成選用的工具（`install.py` 的 OPTIONAL：`transcript_audit.py`、`context_probe.py`、`browser_check.py`，只有 Claude 用；`hook_guard.py` 4.0.0 B8g 起必帶）變體可以不帶，不用寫進 not_ported：印 `OPTIONAL <路徑>`，不是 MISSING，結尾多 `optional=N`。帶了就要跟基板一樣（或登記成覆寫）。`setup_project_settings.py`、`guard_rules.json` 不是選用（`setup_check.py` 每個平台都讀它的設定版號和模式）。
- 每行一個結果：SAME／OVERRIDE／ADDED／NOT_PORTED／OPTIONAL，問題是 MISSING／CHANGED／EXTRA／STALE／OVERRIDE_STALE（基板改了覆寫過的檔，要重新審）／REGISTRY／VERSION／UPSTREAM／README（覆寫沒寫進 README 或 VARIANT_SYNC.md）。
- 結尾 `BASE_SYNC: PASS|FAIL base=… variant=… same=… overrides=… added=… problems=…`；exit 0／1／2。
- 4.0.0 B8a：變體的 `VERSION` 要是 `BASE_VERSION+<label>.<n>`；舊的 `BASE_VERSION-<label>.<n>` 照樣過，多一行 `VERSION_MARK`（下一版改用 `+`）。
- `--sync [VARIANT_SYNC.md] --latest <版號或基板資料夾>`（4.0.0 B8a，L-400-05）：讀變體的版本同步表（範本 `templates/VARIANT_SYNC.md`）的 `BASE_VERSION`、`BASE_COMMIT`、`MAX_BEHIND_MINOR` 和〈覆寫〉表，印 `LAG major_behind=… minor_behind=… patch_behind=…`。落後超過設定值（或一個 MAJOR）`~ WARN SYNC_LAG`；表和 `BASE_VERSION` 檔不同 `SYNC_STALE`；〈覆寫〉表和登記檔不同 `SYNC_OVERRIDES`；`BASE_COMMIT` 沒寫 `SYNC_FIELD`；舊標記 `VERSION_MARK`。表讀不到、版號讀不懂、沒給 `--latest` 是 `VARIANT_SYNC: INVALID`（exit 2）。WARN exit 0，加 `--strict` exit 1。`--max-behind N` 蓋過表上的設定。可以和 `--base` 一起跑，exit 取較差的。說明見 `docs/15_upgrading.md`〈變體跟上基板〉。

## readme_check.py（3.0.0）

```text
python -I -X utf8 tools/readme_check.py                       # 工作樹的 README.md
python -I -X utf8 tools/readme_check.py --rev HEAD            # 某個 commit 的 README.md（release.py 用這個）
python -I -X utf8 tools/readme_check.py --kind base|variant   # 預設：有 BASE_VERSION 就當變體
```

- PO 11-28 指出多數 README 不完整，漏了基板和其他版本的說明。規格 §1-9 的各節，範本在 `templates/VARIANT_README.md`。
- 兩種都要：`# ` 標題、第一個 `## ` 之前有說明；「所屬系列」的表每個 repo（基板和 cld／dsh／cdx／agy）一列，每列有 `https://github.com/` 網址和反引號裡的版號；跨變體借用（表頭 `| 做法 | 原本出自哪版 | 現在用哪版 | 怎麼處理 |` 或「無」）、換手提示詞、版號規則、CHANGELOG、致謝。
- 變體另要：「所屬系列」寫出 `BASE_VERSION` 的版號和凍結的基板 commit（反引號裡 7～40 位 hex），以及新增／沿用上游／拿掉（NOT_PORTED）／安裝。
- 標題從頭比對（`## 新增（只有這個變體有）` 算新增）；``` 區塊裡的 `## ` 不算。缺節印 `MISSING`、空節印 `EMPTY`、內容不對印 `BAD`。
- **6.1.0（KI-527）起的新形式**：版號 6.1.0 以上，或已經有 `START.md` 的 repo 用它；還跟舊基板的變體照上面查。只看結構，不查用字：
  - `README.md`、`README.en.md` 都有規定的 12 個位置（`<a id="…">`），順序一樣，下面都有內容；標題數、圖數、程式碼區塊數一樣。
  - 第一個程式碼區塊是啟動提示詞，最多 12 行，寫出一個系列 repo 的網址和 `START.md`；`versions` 底下五個 repo 各一列，有網址和最新版的連結（或版號）。
  - repo 裡的圖檔和連結都在，圖有替代文字；一張圖最多 40 KB，一頁合計最多 400 KB（同一頁的亮暗、寬窄都算）。
  - `START.md` 第一節和 `templates/readme/choose.md` 一字不差，所以五版選版本的寫法相同；README 有連到 `START.md`，貼舊提示詞的人才走得到。
  - 維護用的節移到 `docs/15_upgrading.md`（基板：跨變體借用、版號規則）或 `VARIANT_SYNC.md`（變體：再加所屬系列、新增、沿用上游、拿掉），一樣擋缺節和空節。
  - 頁面和圖要和 `readme_build.py` 產生的一樣。
- 結尾 `README_CHECK: PASS|FAIL|INVALID kind=<kind>`；exit 0／1／2（沒有 README、`--rev` 不是 commit）。呼叫的人拿不到 exit code、或沒看到 PASS 行，都算 FAIL（`release.py` 就是這樣判）。

## setup_check.py（2.2.0）

```text
python -I -X utf8 setup_check.py <WS>/DIRECTOR [更多資料夾或檔案]   # 建置完成：待決頁網址和置頂兩行
```

- 讀資料夾裡的 `DIRECTOR_STATE.md`（也可直接給檔案）。每個對象印 `OK   setup <檔案>` 或 `FAIL setup <檔案>`，問題一行一個 `  - ...`，提示 `  ~ ...`。
- 合法的只有三種：`PO_PAGE_URL: https://claude.ai/artifact/<id>`（或 `https://claude.ai/code/artifact/<id>`）加 `PO_PAGE_PINNED: yes`；同樣的網址加 `PO_PAGE_PINNED: no reason=<原因>`（另印提示：下次開工代理再試 `pin_artifact`，不叫 PO 自己置頂，5.0.0 KI-032）；`PO_PAGE_URL: NONE reason=<原因>`（沒有頁面，`PO_PAGE_PINNED` 可省略或寫 `no reason=...`，不能寫 yes）。
- 缺行、同一行寫兩次、不是 claude.ai 的 Artifact 網址、`<...>` 佔位、`NONE` / `no` 沒寫原因、檔案不存在，都 exit 1。全部合法 exit 0。
- 只驗格式，不驗頁面真的存在或真的置頂：偽造的 Artifact 網址、`NONE reason=x` 都會 exit 0。所以總監回報時要貼出發布工具回傳的結果原文（BOOTSTRAP 第 6 步第 7 點、第 13 步）。
- `BOOTSTRAP` 第 6、11、13 步要它 exit 0 才送第一份回報。只用在建置流程；舊專案不跑它，`status.py` 只印 shadow 提示 `PO_PAGE_MISSING`（`status_gen.py`）。
- 2.2.1（shadow）：給資料夾、或檔名是 `DIRECTOR_STATE.md` 時，連旁邊的三個檔案一起查；檔案還沒產生只印 `~ not checked, not there yet: ...`。
  - `PO_PENDING.md`：每筆 `ID: OD-xx` / `ID: ACT-xx` / `ID: CH-xx`（3.0.0：網頁選擇題用網頁題號，不另編 OD）的 ID、STATUS、QUESTION、OPTIONS、RECOMMENDED、SOURCE、ANSWER 各一次（缺 CREATED 只提示）；STATUS 是 open、answered 或 closed；QUESTION、OPTIONS、RECOMMENDED 有填；SOURCE 有填或寫 NONE；answered / closed 要有真的 ANSWER；同一個 ID 只用一次。
  - `RESUME_STATE.md`：前四行依序是 PROGRESS、DOING、NEXT_STEP、COMMS 而且有填，UPDATED 有日期（和 `gate_check.py --resume` 同一條規則）；2.2.2 加大小（`RESUME_SIZE` shadow，上限同 gate_check）。
  - `director_work.json`：JSON 物件；`schema_version` 是 1（或不寫）；window 在 100000–1000000；mode 是 general / beginner；`plugins_off` 是 `名稱@marketplace`；guard_profile / guard_mode 是已知的值；`*_pattern` 是合法正規式；其他已知鍵型別要對（不認得的鍵只提示）；2.2.2 的 `resume` 是物件：max_bytes / max_line_bytes / keep_recent 是大於 0 的整數、protect_headings 是非空字串清單（不認得的子鍵只提示）。
  - 問題印成 `  ~ shadow: ...`，exit code 只看待決頁兩行；加 `--strict` 改成 `  - ...` 並 exit 1。從範本複製、還沒填的資料夾會看到 shadow 提示（範本的範例條目和佔位）。
- 5.0.0（KI-045）：另讀 `stop_gate.py` 收尾時讀的待辦清單（`RESUME_STATE.md` 的 `## TODO` 段，或 `runtime.stop_gate` 的 todo_file／todo_json）；讀不到印 `  ~ TODO_MISSING ...`，只提示、`--strict` 也不失敗（收尾時 `stop_gate` 自己會擋一次）。
- 5.0.0（KI-066）：專案根目錄（DIRECTOR 的上一層）有 `CLAUDE.md` 或 `AGENTS.md` 時，量總監每輪讀的鏈：規則包的 START.md、BOOTSTRAP、每輪必讀 docs（`mode` 是 beginner 再加 `docs/12a`），加上專案規則檔的 DW 段落和它匯入的檔，用 CRLF 量（`memory_size_check.py --chain` 同一套）。餘裕不到 2,048 印 `  ~ CHAIN_MARGIN margin=N ...`，只提示、`--strict` 也不失敗。

## trace_report.py

```text
python -I -X utf8 trace_report.py --orders <DIRECTOR>/orders --reports <報告資料夾> [--verdicts <DIRECTOR>/reviews] [--config <DIRECTOR>/director_work.json] [--decisions <需求或決定檔.md> ...]
```

- 只讀，印 Markdown 表：需求 | 工單 | AC | 類型 | 狀態 | 證據 | 裁決。需要存檔就自己導到檔案。
- 需求取自工單的 `TRACES_TO`；報告靠 `ORDER:` 行裡的工單檔名對應，沒有就用 TASK_ID 開頭的工單編號；裁決靠標題裡的工單編號。同一工單有多份報告時不看檔名，依序比 `ORDER:` 行的 REVISION、`ATTEMPT: n` 行、報告裡第一個日期（可帶 HH:MM），取最新的；全部相同就兩份都不取，表內寫「多份報告分不出先後」。這些工單會在「同一工單有多份報告」一節列出每份報告和選了哪份。HEAD 只列出，沒有 git 排不出先後。裁決只配選中報告的版次（看裁決的 `ORDER:` 行）：同版多份取日期較晚的，分不出先後就都不取；沒標版次的舊裁決只有一份時照列，加註「未標版次」。`CANDIDATE_HEAD:` 不是報告 HEAD 的裁決一律不放進表，剩不下就寫「未配對」。
- 表後列出：沒有 TRACES_TO 的工單、不符 `trace_id_pattern` 的編號、對不到工單的報告、裁決對不到報告版次（含 `CANDIDATE_HEAD:` 不是報告 HEAD 的）、報告過期或版次不符。沒設 `trace_id_pattern` 就不檢查格式。
- 過期報告（1.3.3）：選中的報告 `ORDER:` 行的 REVISION 不是工單現在的 REVISION，或 `ORDER_SHA256` 不是工單現在的雜湊，狀態列不再照抄它的 PASS，改寫「過期：…（報告寫 PASS）」或「版次不符：…」。只是提示，不擋；正式判定仍是 `gate_check --match`。沒寫 `ORDER:` 或 `ORDER_SHA256` 的舊報告不判斷。
- 一列一條 AC（1.3.3），不再把 TRACES_TO 的每個編號和每條 AC 交叉配對。工單的 AC 表可加選用的 `追溯`（或 `traces`）欄，寫這條 AC 驗證哪些編號：每個編號一列，空的（或 `—`）寫「（未指定）」；表後另列「AC 的追溯不在工單 TRACES_TO 裡」和「TRACES_TO 裡沒有 AC 驗證的編號」。沒有這欄、TRACES_TO 有兩個以上編號時，每條 AC 一列，需求欄寫「DD-1、DD-2（工單層）」。`--decisions` 也查 AC 追溯的編號。
- `--decisions 檔案`（可重複）：讀專案需求或決定檔裡表格列第一欄的 `XX-數字` 編號。TRACES_TO 寫了、卻不在這些檔裡的，列在「TRACES_TO 找不到的編號」；檔裡有、卻沒有任何工單追溯的，列在「沒有工單的需求」。不給這個旗標，輸出和以前相同。專案用初衷卡時，卡和決策登記表一起查（旗標給兩次）：`--decisions <WS>/DIRECTOR/BRIEF.md --decisions <WS>/DIRECTOR/DECISION_REGISTER.md`；舊專案沒有登記表才只給卡。只有 B 開頭的列算待做項目，「沒有工單的需求」裡的 DD、PO、OD 只是決策紀錄，不代表缺工單。配色這類待預覽的事不要編成 B 號，放在卡的「待預覽」段（`docs/12` 第三節）。
- 初衷卡只用清單列出 DD 編號（`- DD-1 …`，2.1）：只給 `--decisions BRIEF.md` 時，這些編號也算找得到，但不列進「沒有工單的需求」；圍欄裡的清單是例子，不算。表格裡沒有某個開頭的編號時（例如 PO），會提示再加 `--decisions DECISION_REGISTER.md`。
- `--brief BRIEF.md`（2.1，只讀、不擋）：多印「初衷卡三欄」一節，每條 B 一列：有人負責／這版有驗證紀錄／你看過這個成品嗎。
  - 驗證紀錄看選中的報告：AC 狀態，加 `--evidence-dir` 時 PASS 還要找得到證據檔。工單記的指紋和現在的列不同，寫「工單是照舊條件寫的，新條件待重驗」。
  - 你看過：`--director-log` 讀 `PO_PRODUCT_REVIEW` 行，`--acceptance PO_ACCEPTANCE.json`（可重複）讀驗收紀錄，都要綁到報告的 HEAD。看的是別的成品，寫「看過別的成品」；看的是舊條件，寫「當時是舊條件」。
  - 另列 `BRIEF_STALE` / `BRIEF_UNCONFIRMED` 提示和綁不到成品的 PO 回覆（`UNBOUND_PO_REPLY`）。`--director-log` 有 BRIEF_LOCKED 時以它為依據，和 gate_check 相同。
  - `--director-log`、`--evidence-dir` 要配 `--brief`，否則 exit 2；`--acceptance` 可以單獨用。
- **四種證明分開寫（2.2，F08，shadow：只多四欄、exit code 不變）**：初衷卡一節的表頭變成 `| 需求 | 內容 | 有人負責 | worker 自述 | 證據有效 | 綁鎖定依據 | 總監重跑 | 這版有驗證紀錄 | 你看過這個成品嗎 |`。
  - worker 自述：報告的 AC 狀態。全部 PASS 寫 `自述全過（AC-1 PASS）`，**永遠不寫「有」**。
  - 證據有效：加 `--evidence-dir` 時，每條 PASS 的證據檔都要是合格的 `evidence_record` 紀錄、HEAD 是報告的 HEAD（和 `gate_check --match --evidence-dir` 同一套檢查）；沒給寫「未知」。
  - 綁鎖定依據：讀到的初衷卡是 `--director-log` 最新一行 BRIEF_LOCKED 的那份，而且狀態是 LOCKED。
  - 總監重跑：`--director-log` 有這張工單每條 AC、這個報告 HEAD 的整行 `EVIDENCE_RERUN`（`evidence_record.py verify --rerun` 通過時印的 `LOG_LINE:`，總監貼進 LOG）。
  - 這版有驗證紀錄：四欄都齊才寫 `有（AC-1：自述、證據、鎖定依據、總監重跑都齊）`；缺的寫 `部分（缺：…）`。只有 worker 自述的舊專案會從「有」變成「部分」，這是預期的：照上面四步補齊就會回到「有」。工單只有工單層 TRACES_TO（沒逐 AC 指定）時寫 `部分（工單層 TRACES_TO，沒逐 AC 指定；…）`。
- **你看過哪一份成品（2.2，F09）**：
  - 報告可加 `CANDIDATE_ID: <id>`，指定 PO_ACCEPTANCE 裡哪一份成品。同一 commit 有兩份以上成品、報告沒寫 CANDIDATE_ID，寫「分不出是哪一份」。
  - 同一份成品有多筆紀錄時照 `replied_at` 取最新；沒有 `replied_at` 寫「分不出先後」。
  - 報告 HEAD 認不出時，寫「報告 HEAD 認不出，對不到成品」，不拿別的成品充數。
  - `PO_PRODUCT_REVIEW` 行沒寫 `manifest=` 的，寫「對該 commit 的歷史回覆：…，成品待核對」。
  - 驗收紀錄的成品檔照 gate_check 的規則核對（入口和 manifest 從驗收紀錄檔所在的資料夾讀）；同一個 reply_ref 用在兩份不同成品，兩筆都列進綁不到。
- 不悄悄略過檔案：三個資料夾裡不是該類檔案的 `.md`（工單沒有 `ISSUED_BY =`、報告沒有 `TASK_ID`、裁決沒有 `## A`）列在「沒計入的檔案」，寫數量和檔名。舊格式工單要算進來，補一行 `ISSUED_BY = <誰> <日期>`。
- 只看檔案寫了什麼，不判斷做得對不對。資料夾或 `--decisions` / `--brief` / `--director-log` / `--acceptance` 檔不存在 exit 1，其他情況 exit 0。

## metrics_report.py

```text
python -I -X utf8 metrics_report.py --director <DIRECTOR> [--since YYYY-MM-DD] [--config <DIRECTOR>/director_work.json]
```

- 只讀，印 Markdown 表，對應 `PURPOSE.md` 的五個成效指標。改規則前後各跑一次，數字寫進該版 CHANGELOG 的「對齊初衷」。
- 返工：裁決的下一步是 `CONTINUE_SAME_WORKER` 或 `SWITCH_TO_OTHER_WORKER` 的次數，另列工單改版（REVISION 大於 1）次數。
- 中斷後遺失的工作：`DIRECTOR_LOG` 裡 `RESUMED ... redo=` 不是 `NONE` 的行（`docs/06b` 恢復程序第 7 步）。
- PO 介入：`PO_PENDING.md` 的 OD / ACT 項目數；每項的 `CREATED:` 日期給 `--since` 用，沒寫的照算並標 `UNDATED`。待決事項放在別的檔案或別的格式時，在 `director_work.json` 設 `po_pending_files`、`po_item_pattern`、`po_open_pattern`（見 `../director_work.example.json`），不改程式。導入卡住：`DIRECTOR_LOG` 的 `BOOTSTRAP_STUCK` 行（`BOOTSTRAP`）。規格審查：`SPEC_REVIEW ... tokens= adopted=` 行的合計。
- 額度不在這裡算，跑 `usage_report.py`。沒有東西可數時印 `UNKNOWN`，不印 0：來源檔不存在、一份裁決都沒有（返工）、一份工單都沒有（改版）、`DIRECTOR_LOG` 沒有 `RESUMED` 行（中斷後遺失）。只數得到檔案裡記下的事。
- 文末「沒計入的檔案」列出像工單（檔名 `WO-` 開頭或放在 `orders` 資料夾）卻沒有 `ISSUED_BY =` 行的檔案；加 `--since` 時另列被略過的工單和沒有日期、照算的工單。

### metrics_report --run（2.1.0，shadow：只讀、只多印一節）

```text
python -I -X utf8 metrics_report.py --run <run 資料夾> [--compare <基準 run 資料夾>] [--director <DIRECTOR>]
```

接手演練（`docs/06b`「接手演練」）每一輪一個 run 資料夾，放在 `DIRECTOR/research/<run>/`：

- `run.json`：`{"v": 1, "run_id": "...", "started_at": "2026-11-08T10:00:00+08:00"}`。沒有這個檔，就用最早的 `run_started` 事件當開始時間。
- `events/*.json`：每個檔是一筆事件或一串事件。每筆都要有 `v: 1`、`event_id`、`type`、`at`（ISO 8601，**要帶時區**，`Z` 也可以）；可以另記 `recorded_at`、`source`。各 type 另外要的欄位：

| type | 另外要的欄位 | 算進哪裡 |
|---|---|---|
| `run_started` | 無 | 開始時間（沒有 `run.json` 時） |
| `asked` | `decision_id`、`topic_id`、`scope_id`、`ask_id` | 決策「提出」；重問 |
| `answer_received` | `decision_id`、`ask_id` | 決策「已回覆」 |
| `applied`、`closed` | `decision_id` | 只記錄，不另算 |
| `withdrawn` | `decision_id` | 決策「撤回」（已回覆的不算撤回） |
| `po_action` | 無；可加 `kind`（click、type、paste…）和 `count`（正整數，預設 1） | PO 操作次數 |
| `preview_ready` | 無 | 第一個可用預覽 = 最早的 `preview_ready` − 開始時間（分鐘） |

- 同一個 `event_id` 只算一次（照檔名順序取第一筆）；內容不同的會註明。缺欄位、不認得的 type、時間沒帶時區的事件不算，列出檔名和第幾筆。
- 決策依 `decision_id` 去重：提出、已回覆、還在等（提出 − 已回覆 − 撤回）、撤回。重問：同一個 `topic_id` + `scope_id` 有幾個不同的 `ask_id`，減 1 再加總；同一個 `ask_id` 重送不算重問。
- `--compare`：省下 = 基準 − 本次（正數表示本次比較少），PO 操作另印百分比，基準是 0 時百分比寫 UNKNOWN。沒有開始時間或沒有 `preview_ready` 時預覽時間寫 UNKNOWN，不寫 0。
- **取樣完整度（2.2，F16）**：`run.json` 可加 `"sampling": {"version": 1, "complete": true, "scenario": "S-1", "counted": ["po_action", "asked"], "kinds": ["click", "type"]}`。
  - `complete: true` 表示這一輪每一筆事件都記了；`counted` 寫有記的 type（省略＝全部）；`kinds` 寫認得的 po_action kind（省略＝任何短名稱）。
  - 每個數字後面標完整度：確認／部分／未知。沒有標記的舊 run 照讀，標「未知」；沒有事件時印 UNKNOWN，不印 0。
  - `--compare` 只在兩邊都「確認」、`scenario` 相同時才相減，否則寫 `UNKNOWN：採樣不完整（…）` 或 `UNKNOWN：劇本不同`。舊 run 要再比較：補上 sampling 標記。
  - `kind` 不是短名稱（例如 `[]`、數字）或不在 `kinds` 裡的 po_action 隔離：列在「隔離」一行，不算、不中斷，exit 0。
  - `answer_received` 要有同一個 `decision_id` + `ask_id`、時間更早的 `asked` 才算已回覆，否則列在「回覆對不到發問」。
- 不加 `--run` 時輸出和以前完全相同；`--director` 和 `--run` 至少給一個。run 資料夾不存在：exit 1。

## scope_check.py

```text
python -I -X utf8 scope_check.py --order <WO.md> --repo <worktree>
python -I -X utf8 scope_check.py --order <WO.md> --base <ref>        # 取代工單的 BASE_REF
```

- 改動＝三段 diff 的聯集：merge base..HEAD（已提交）、HEAD..index（已暫存）、index..工作樹（未暫存），再加上沒被 git 忽略的新檔案。改名的兩邊都算。在 worktree 裡也能用。
- submodule 一律比對，不管 `submodule.*.ignore` 或 `diff.ignoreSubmodules` 怎麼設。
- 標成 assume-unchanged 或 skip-worktree 的檔，git diff 看不到它的修改，所以另外算雜湊和 index 比；不同就算未暫存，並多印一行 `FLAGGED: n file(s) marked ...; m differ from the index`。skip-worktree 而工作樹沒有這個檔，視為 sparse checkout、不算改動。
- 看不到被 git 忽略的檔案和 repo 外的檔案。
- 樣式（5.1.0，KI-314）：沒有斜線的（`*.js`、`setup.py`、`build`）和 gitignore、hook_guard 一樣符合任何資料夾；有斜線的照舊從 repo 根目錄算（`src/*.js` 不含 `src/sub/`），只要根目錄那一個就在前面加斜線（`/setup.py`）。路徑後面的全形括號說明（`src/new.js（新）`）不算路徑。
- 清單項目裡 ` #` 之後是註解。檔名本身有 ` #` 時，整個項目用反引號包起來：`` - `src/x #draft.txt` ``，反引號裡的字照原樣讀（檔名不能含反引號）。`gate_check.py --order` 看到沒包反引號、` #` 後面緊接著字（像 `a #1.txt`）而被切掉的項目會印提示；`# 說明`（`#` 後面有空格）當一般註解，不提示。
- 工單有 `REQUIRED_CHANGES:` 清單時，每一條 glob 都要對到至少一個改動的檔案；沒對到的印 `MISSING   <glob>`，結果是 VIOLATION，最後一行多一個 ` missing=n`。沒有這個清單，輸出和以前一樣。`gate_check.py --order` 另外查每一條都在 SCOPE 裡、不在 FORBIDDEN 裡，否則這張工單做不到。
- REQUIRED_CHANGES 看最後結果（2.2，F14）：比的是 merge base 和最後狀態（工作樹現在的檔案加未追蹤檔）的差，不是三段 diff 的聯集。暫存後又改回、或兩次 commit 改了又改回的檔，現在是 `MISSING`。加 `--candidate <commit>` 時改比 merge base 和那個 commit 的 tree，總監審查用這個。多印一行 `REQUIRED_BASIS: worktree-final|candidate=<12 位> final=<n>`。沒給 `--candidate` 時，越界檢查（SCOPE / FORBIDDEN）照舊看聯集。
- 候選差異（3.0.0 B1，取自 agy.3）：給了 `--candidate`（不是共用 checkout）時，SCOPE／FORBIDDEN／OUTSIDE／REQUIRED_CHANGES 全部只看 `merge-base(BASE_REF, 候選)..候選` 的差異，不讀 checkout 的四種狀態（`STATES: candidate=<n>`）。審查的人在乾淨的 checkout、別的分支、甚至 orphan HEAD 上跑，結論都和 worker 一樣；留在 checkout 沒 commit 的檔不算候選的一部分。
- 大小上限（3.0.0 B4，總監決定，取自 agydw／dshdw ds.4 B1）：**有宣告才查，三種強度都一樣**。工單寫 `ORDER_LIMITS = files=<n> lines=<n> test_lines=<n>`（任何 GOVERNANCE，每個字可省），或 Standard / Strict 工單的 `director_work.json` 有 `order_limits`（`--config` 指定，預設找工單資料夾和上一層）；同一項工單的字優先，沒人設的、設 0 的不查。算的是最後結果：有 `--candidate` 看候選的差異，沒有就看工作樹加未追蹤檔對 merge base 的差異；共用 checkout 只算這張工單的 commit 和範圍內沒 commit 的檔。行數＝`git diff --numstat` 的增加加刪除（二進位檔算 0），測試檔（`test_*.py`、`*_test.py`、`tests/` 底下）另算 `test_lines`。印 `SIZE: files=n lines=n test_lines=n limit=f/l/t`（`-`＝不查）；超過印 `OVERSIZE ...`，VIOLATION，最後一行多 ` oversize=1`：把工單拆小。agydw／dshdw 沒宣告時用 3 / 200 / 400；基板沒宣告就不查，它們的 `director_work.example.json` 有寫這個區塊，照範例建的專案照樣會查。
- 保護測試（3.0.0 B4，取自 dshdw ds.4 B5）：工單 `TESTS_LOCKED` 的檔和 `director_work.json` 的 `protected_tests` glob，只能新增或在檔尾加內容（加新測試）；改掉或刪掉 merge base 時已有的內容、刪掉整個檔，印 `PROTECTED <檔> (...)`，VIOLATION，最後一行多 ` protected=n`（已經是 FORBIDDEN 的檔不重複算）。換行符號和檔尾空行不算改動。有保護的檔時印 `PROTECTED_CHANGED: a.py, b.py`（或 NONE），照抄進報告；`gate_check.py --match` 拿它和 git 比：寫「無」但 git 看到保護的檔變了、漏列變了的檔、保護的檔舊內容被改，都 FAIL；報告沒有這一行印提示。工單和設定都沒有保護的檔就不查。`director_work.json` 讀不了也是 NOT_RUN。
- 最後一行貼進 TASK REPORT。exit 0 通過、1 越界或缺必要改動、2 沒辦法檢查（`NOT_RUN`，包括 SCOPE / FORBIDDEN 下一行不是 `- 項目`）。
- 2.2.5（WO-DW-225 B10，`--shared` 從 DW-DS ds.4 B2 搬回；大小上限和保護測試在 3.0.0 B4 搬回，見上）：
  - `--shared`（工單 `WORKTREE` 的值、或路徑後面的括號，開頭是「共用」或 shared 時自動開）：共用 checkout 裡別的工作線也在 commit，不再把 BASE_REF 以來所有 commit 加總。只算這張工單自己的 commit（標題以工單編號開頭），一次一個 commit 比 SCOPE / FORBIDDEN；沒 commit 的改動照舊比。別人改的檔印 `OTHER  <檔>`，不算越界。最後一行多 ` shared=1 others=n`，STATES 改成 `own_commits` / `own_uncommitted`。
  - 印一行 `WORKTREE: 隔離 worktree <路徑>` 或 `WORKTREE: 共用 checkout（主 checkout） <路徑>`，由 `git worktree list --porcelain` 判斷（第一筆是主 checkout），報告照抄這一行，不由模型手寫。
  - 工單的 `BASE_REF = origin/main @ abc123（v2.2.4）`：全形或半形括號裡的字當註解。
  - 最上層攔下所有例外，印 `NOT_RUN` 一行，不印 Traceback。

## evidence_record.py

```text
python -I -X utf8 evidence_record.py run --out-dir <資料夾> --label AC-1 --order <WO.md> --artifact <檔案或資料夾> -- <指令> <參數>
python -I -X utf8 evidence_record.py verify <紀錄.json>
python -I -X utf8 evidence_record.py verify <紀錄.json> --rerun --order <WO.md> --dispatch-log <DIRECTOR_LOG.md> --repo <候選 commit 的乾淨 checkout> --candidate <40 位>
python -I -X utf8 evidence_record.py verify <紀錄.json> --rerun-recorded   # 跑紀錄裡寫的指令，不算重跑驗證
```

- 紀錄放 repo 外的工作資料夾。只留最後 40 行（`--tail`）、每行最多 400 字；要完整輸出就加 `--log <檔案>`。
- `--log` 的上層資料夾不存在時自動建立（2.2，v2.1.0 已知問題）。建不出來或開不了（例如上層是一個檔案、沒有寫入權限）：印 `EVIDENCE: NOT_RUN cannot open --log …`、exit 2，指令不跑、不寫紀錄（F15；以前會照跑並寫 exit 0 的紀錄）。跑到一半寫不進 log：指令照跑完，紀錄多一個 `log_error` 欄，結論行加 ` log=incomplete(…)`，指令 exit 0 時改 exit 4。
- 沒有 git（2.1.0，例如從 ZIP 解開的規則包）：`run` 照樣跑指令、寫紀錄，`git` 欄是 `{"head": null, "dirty": null}`，stderr 印一行 `git metadata not available (git not found ...)`。這種紀錄在 `gate_check --match --evidence-dir` 算「沒有 git HEAD 的紀錄」（Strict 失敗、Standard 提示）。`verify` 不加 `--rerun` 照常可用；`--rerun` 要 git，沒有就 `NOT_RUN git not found ...`、exit 2，絕不算通過。
- 螢幕只印一行結論，指令本身的 exit code 原樣傳回。
- 讀到不是 UTF-8 的檔（2.2，v2.1.0 已知問題）：gate_check、scope_check、trace_report、metrics_report、evidence_record 都只印一行 `<工具>: NOT_RUN a file is not UTF-8 text (<檔名>) …`、exit 2，不再印 traceback。把檔案另存成 UTF-8 再跑。
- 指令和輸出結尾會照原樣存檔，不要把金鑰放進指令。
- `verify` 先查紀錄有沒有 `run` 寫的每個欄位（缺欄位或型別不對：`NOT_RUN not an evidence record`，exit 2；沒有 `schema` 的舊紀錄照讀，印提示），再比對產物雜湊。結論行把三件事分開印：`integrity=same|changed`（產物和紀錄時相同）、`test=not-rerun|passed|failed(...)`（只有 `--rerun` 跑核准的檢查而且 exit 0 才是 `passed`；不重跑就是 `not-rerun`，不算重跑過）、`artifacts=N missing=M`（紀錄時就缺的、現在不見的都算 missing）。有任何一項不對就是 `MISMATCH`，exit 1；產物缺了絕不會 OK。會變動的產物（含時間戳）重跑後一定不同，這種就只比 exit code 和人工看的部分。
- `--rerun` 跑的是總監核准的檢查，不是紀錄裡寫的指令，四個參數都要給，少一個就 `NOT_RUN`、exit 2，什麼都不跑：
  1. 工單的雜湊和 REVISION 要等於 LOG 裡這張工單最新的 DISPATCH 行，不同就 exit 2。
  2. 用紀錄的 label 找 AC，取工單 `CHECKS:` 裡那條 AC 的指令；沒有就 exit 2。
  3. `--repo` 的 HEAD 要是 `--candidate`（40 位）；不能有修改或未追蹤檔、不能有標成 assume-unchanged 或 skip-worktree 的檔（git status 看不到它們的修改）、不能有 `refs/replace/`（它能讓別的 tree 冒用候選 commit 的名字），否則 exit 2。git 一律關掉 replace 物件來讀。
  4. 指令的程式要是絕對路徑、候選 commit 裡的檔（`./tools/check`）或 `python` / `python3`（就是跑這支工具的 Python）；只寫程式名、要靠 PATH 找的一律 exit 2，避免 PATH 換掉程式。2.2.3（L-055）git 是例外，只限唯讀：第一個參數就是子指令，而且是 `diff`、`show`、`log`、`status`、`rev-parse`、`ls-files`、`cat-file` 之一；子指令前有選項（`-c`、`-C`、`--git-dir`…）、其他子指令（push、commit、reset、checkout…）、會寫檔或執行程式的選項（`--output`、`--ext-diff`、`--textconv`、`--filters`、`--no-index`，縮寫也算）都 `NOT_RUN`、exit 2。git 檢查要用歷史，所以在 `--repo` 的頂層跑（不是暫存資料夾），關掉 replace 物件、fsmonitor、pager、optional locks、外部 diff 和 textconv；第 6 步照樣重讀 repo。只要確認鎖定檔沒改，也可以改用 sha256 比對（`docs/02`「AC 用 git」）。
  5. 從 git 物件把候選 commit 的 tree 寫進新的暫存資料夾，每個檔案都核對雜湊，在那裡跑核准的指令，不在 `--repo` 的工作樹裡跑。紀錄的 git HEAD 不是候選 commit、或紀錄的 command 和核准的不同，都是 `MISMATCH`、exit 1；紀錄的 command 只拿來比對，不會執行。產物在暫存資料夾裡、照它相對紀錄 cwd 的路徑重新算雜湊，不同就是 `MISMATCH`。
  6. 跑完再讀一次 `--repo`：HEAD、tree、狀態或旗標有變，就是 `MISMATCH`、exit 1。
  7. 紀錄的 `order` 欄（`run --order` 寫的工單 ID、REVISION、雜湊）照 `gate_check.py --match --evidence-dir` 的規則比對，LOG 裡的整行 `EVIDENCE_EQUIVALENT` 也照算：Strict 工單不符是 `MISMATCH`、exit 1，Standard 印 `~` 提示；沒綁的紀錄 REVISION 1 印 WARN。
  結論行最後加 `check=AC-1 source=order candidate=<12 位>`。
  8. （2.2，F10）候選 commit 的 tree 有 symlink（mode 120000）或 submodule（160000）時，重建出來的就不是候選 commit，所以 `NOT_RUN unsupported tree mode …`、exit 2，什麼都不跑。這種 AC 改用別的方式驗，或把連結拿出候選 commit。
  9. （2.2，F08）通過時多印一行 `LOG_LINE: EVIDENCE_RERUN <WO-ID> <AC> candidate=<40 位> result=ok record=<檔名>`，總監整行貼進 DIRECTOR_LOG，`trace_report --brief` 的「總監重跑」欄讀它。
  10. （2.2，v2.1.0 已知問題）加 `--brief <BRIEF.md>`（初衷卡）和 / 或 `--order-history <資料夾>`：用 `gate_check --match` 的同一組函式比初衷卡。工單釘的指紋和鎖定的初衷卡比（`brief_notes`）；紀錄是用 EVIDENCE_EQUIVALENT 從舊工單沿用的，再拿舊工單釘的指紋比（`carried_notes`）。結果印 `~ BRIEF_STALE` / `~ BRIEF_UNCONFIRMED`，`LOG_LINE` 結尾多 ` brief=ok|stale|unconfirmed`（`ok` 要有 `--brief`，而且初衷卡是 `--dispatch-log` 裡最新的 BRIEF_LOCKED；只給 `--order-history` 沒給 `--brief` 時沒東西可比，印 `brief=unconfirmed`）。只是提示，exit code 不變；不加這兩個參數時 `LOG_LINE` 和以前一樣。`brief=stale` 或 `brief=unconfirmed` 的行，`trace_report` 的「總監重跑」欄不算，顯示「沒有：重跑時鎖定依據不符」。
- 暫存資料夾只有已 commit 的檔，沒有 `.git`、未追蹤檔和被忽略的檔，跑完就刪。這證明「跑的是總監核准的檢查、在候選 commit 的 tree 上」，但檢查仍會執行候選 commit 裡 worker 寫的測試碼，不是沙箱。`--repo` 仍要乾淨，建議用 `git worktree add --detach <目錄> <候選 commit>` 新開（只新增 worktree，不刪別的）。
- `--rerun-recorded` 是 v0.12 的 `--rerun`：在紀錄的 cwd 跑紀錄寫的指令。能改紀錄的人就能決定跑什麼，所以結論是 `test=recorded-command-passed source=record`，永遠不印 `test=passed`。v0.12 只寫 `--rerun` 的指令現在會 exit 2，改成上面的完整寫法。

## container/（1.1.0 起；1.2.0 加每個 worker 自己的 clone 和 DNS 白名單）：在容器裡跑 worker

在 WSL 裡用 docker 開一個 worker，給它 OS 層的隔離和網路出口管制。原生 Windows 上這兩項 doctor 都報 NOT_ENFORCED，這是 DW 目前唯一能讓 `isolation` 變成 ENFORCED 的路。

```text
# 在 WSL 裡（docker 在那裡），一次：
docker build -t dw-worker:1.2.0 tools/container
# 每個 worker（1.2.0，K1）：先給它自己的 clone，做完再收回那一條分支
bash tools/container/worker_clone.sh create  --repo /mnt/d/.../repo --base <commit> --branch <分支> --dir ~/dw-clones/<名稱>
bash tools/container/run_worker.sh --clone ~/dw-clones/<名稱> --name <名稱> --director /mnt/d/.../DIRECTOR \
     [--offline | --login | --allow <host> | --allow-file <檔案>] [--dry-run] -- claude
bash tools/container/worker_clone.sh collect --repo /mnt/d/.../repo --branch <分支> --dir ~/dw-clones/<名稱> --name <名稱>
# 舊的寫法（1.1.0）：2.2.0 仍支援的舊模式，印 WARN K1，doctor 報 NOT_ENFORCED；只會在 major 版（最早 3.0）移除，小版本不會拿掉。要遷移就改用上面的 worker_clone.sh create + --clone：
bash tools/container/run_worker.sh --worktree /mnt/d/.../wt --director /mnt/d/.../DIRECTOR \
     --git-common /mnt/d/.../repo/.git [--worktree-name <名稱>] [...] -- claude
```

### worker_clone.sh（1.2.0，K1）

- `create`：把 REPO 在 `--base` 的內容完整複製到 `--dir`（`--no-local`：不共用 hardlink，也沒有 alternates）。clone 裡只有 `--branch` 一條分支，沒有 remote、沒有 tag，`.git/config` 由腳本重寫，`.git/hooks` 是空的。clone 裡沒有任何東西指回原 repo。
  - `--dir` 必填，沒有預設，而且不能已經存在（Q4）。建議放 WSL 的 ext4（例如 `~/dw-clones/<名稱>`），不要放 `/mnt/<磁碟>`（數字見下面 K2）。
  - 不要在主機上對 clone 跑 git：worker 可能在裡面留了 config、hook 或 attributes，會在主機上執行。
- `collect`：在一個離線、沒有 capability、clone 唯讀掛載的拋棄式容器裡，把 clone 的 `refs/heads/<分支>` 打包成 bundle（worker 留下的 git 檔案只在那個容器裡被讀到），再交給 `import`。
- `import`：bundle 從這裡起只當資料處理。它必須剛好只有一個 ref `refs/heads/<分支>`，且在 REPO 裡過 `git bundle verify`。objects 先進一個隔離 repo，過 `index-pack --strict` 和 `fsck --strict`，tip 必須是 commit；都過了才把 objects 複製進 REPO，並設 `refs/dw-workers/<名稱>/<分支>`。
  - 原 repo 的其他 ref（分支、tag、`HEAD`）一律不動：worker 碰不到，`collect` 也不改。
  - worker 不能 push（Q3）：容器裡沒有 remote、沒有 token，原 repo 沒掛進去；由總監 `collect`。
  - 成功印 `COLLECTED <ref> <sha>`，exit 0；其他情況印原因，exit 2。selftest 用 12 種 bundle 測過都拒收，拒收後原 repo 的 ref 和 objects 都沒變：兩個 ref、別的分支、名稱只是開頭相同的分支、tag、只有 HEAD、tip 是 tag 物件、fsck 不過的 commit、需要原 repo 沒有的 commit、pack 位元組損毀、截斷、不是 bundle、檔案不存在；不合法的 `--name` 也拒收。
- 代價：每個 worker 多一份完整 objects（DW repo 很小）；容器裡看不到原 repo 的其他分支，要用就在 `create` 時用 `--base` 指定。

- `Dockerfile`：基底 `python:3.12-slim-bookworm` 用 digest 釘住，Claude Code 用 `ARG CLAUDE_VERSION` 釘版本，`DISABLE_AUTOUPDATER=1`。要升級就改這兩行重 build，不會自己更新。
- `run_worker.sh` 給容器的東西只有：
  - `/work`：worker 的 worktree，唯一能寫的專案資料夾。
  - `/director`：DIRECTOR，唯讀。**2.2.0（F11）起 DIRECTOR 不可以和任何可寫掛載重疊**：`--clone`、`--worktree`、`--git-common` 的真實路徑（`pwd -P`）與 DIRECTOR 相同、在它底下、或包住它，都 exit 2、不印 docker 指令；另用 inode（`-ef`）和 `/mnt/<磁碟>` 不分大小寫比對，擋住 symlink、`..`、Windows／WSL 大小寫別名。原因：DIRECTOR 放在 clone 裡時，worker 改 `/work/DIRECTOR/...` 就等於改了唯讀的 `/director`（審查實測寫入成功）。
    - 遷移：先備份 DIRECTOR，再把它搬到 clone／repo 以外的獨立資料夾（例如 `/mnt/d/DIRECTOR-WORK-DIRECTOR`），同步改 `--director` 與專案設定裡寫死的路徑；舊專案若 DIRECTOR 在 repo 內，這是 2.1.0 → 2.2.0 唯一會從「能啟動」變成「exit 2」的行為。
    - 啟動前的重疊檢查是掛載設定檢查，不寫任何檔；doctor 的診斷若要寫入測試，只准用一次性 canary 檔，不碰正式工單。
  - repo 的 `.git`，可寫（見 K1），其中三處另外唯讀蓋上：
    - `hooks/` 和 `config`：之後在主機上執行。少了這兩個就 exit 2，免得 docker 用 root 身分在主機上建出來。
    - `worktrees/`：別的 worktree 的紀錄。它們的 `gitdir` 檔寫的是 Windows 路徑，容器裡看起來不存在，所以容器裡的 `git worktree prune` 會把它們刪掉。
  - 兩種 worktree：
    - 主 checkout（不給 `--worktree-name`）：`--git-common` 必須是 `<worktree>/.git`，`.git` 就在 `/work/.git`。
    - linked worktree（`--worktree-name <名稱>`）：`.git` 掛在 `/repo-git`。主機上 worktree 的 `.git` 檔寫的是 Windows 路徑，Linux 的 git 讀不懂，所以另外唯讀掛一個 `/work/.git` 檔指到 `/repo-git/worktrees/<名稱>`。自己那筆紀錄可寫（index、HEAD、logs），其中 `gitdir` 檔唯讀換成 `/work/.git`，prune 就不會刪它。
  - docker volume `dw-claude-home` → `/home/dw/.claude`：只放容器裡 Claude Code 自己的登入。**這是同一台主機上所有 worker 共用、可寫的同一個 volume（F18）**：clone 隔離不等於登入與使用者設定隔離，一個 worker 能讀到、改到另一個 worker 的登入狀態與設定，也和跨專案、跨帳號共用。需要隔離時，每個信任範圍用自己的 volume：啟動前設環境變數 `DW_CLAUDE_HOME_VOLUME=dw-claude-home-<範圍>`（預設仍是 `dw-claude-home`，不設就和 2.1.0 一樣；名稱只准字母、數字、`_ . -`），各 volume 第一次都要在容器裡 `/login`。舊 volume 保留到確認遷移完成再刪（刪除屬於 PO 或總監的決定）。
  - `--clone`（1.2.0）：`/work` 就是 worker 自己的 clone，`.git/config` 和 `.git/hooks` 另外唯讀蓋上；原 repo 完全不掛。上面 `.git` 的三種掛法只用在舊的 `--git-common`。
  - 環境變數只有這些：`CLAUDE_CODE_SUBPROCESS_ENV_SCRUB=1`、`CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`、`XDG_CACHE_HOME`、`DW_ALLOW_DOMAINS`、`DW_DNS_UPSTREAM`、`DW_WORKER_NAME`（audit log 檔名用）、`DW_GIT_MODE`（`clone` 或 `shared`，doctor 用），有網路時 `--sysctl`（關 IPv6，不是環境變數），`--git-common` 時再加 `GIT_CONFIG_COUNT/KEY/VALUE` 設的 `gc.auto=0` 和 `gc.worktreePruneExpire=never`（git 不會自己 gc 或 prune）。不帶 `--env-file`，主機的變數一個都不進去。`--offline` 沒有 `DW_ALLOW_DOMAINS` 和 `DW_DNS_UPSTREAM`。
  - 沒有 `GIT_DIR` 和 `GIT_WORK_TREE`：設成全域變數，容器裡每個 git 都會指到這個 repo，連在別的資料夾跑的也是（selftest 在暫存區 `git init` 就壞了）。
  - 不掛主機的家目錄、`~/.ssh`、gh 設定、AppData，也沒有 docker socket。
- 權限：`--cap-drop ALL`，只加回 NET_ADMIN、NET_RAW、SETUID、SETGID、SETPCAP，給 entrypoint 以 root 設防火牆用。設完 `setpriv` 換成使用者 `dw`，並清空所有 capability（包括 bounding set，所以要 SETPCAP）和 `no_new_privs`。另有 `--read-only`（根目錄唯讀，`/tmp`、`/run` 是 tmpfs）、`--pids-limit 512 --memory 4g --cpus 4`。
- 網路（`init_firewall.sh`，分兩段，中間由 entrypoint 啟動 `dns_allow.py`）：OUTPUT 預設 DROP。只放行 loopback、已建立連線的回應、使用者 `dwdns`（只有 `dns_allow.py` 用）對 `DW_DNS_UPSTREAM` 的 53，以及白名單名稱在**開容器當下**解析到的 IPv4 的 TCP 443。其他一律 REJECT；IPv6 一律 DROP。
  - **這條規則的準確說法（F18）：放行的是「解析後的目的 IP:443」，不是網域名稱。** 防火牆不看 TLS SNI，也不看 HTTP Host；同一個 IP 上若還有別的網站（CDN、共用主機），443 也連得到。要做到網域層控制，得改用受控代理並禁止直接連線，目前沒有做。
  - IPv6（F18）：`init_firewall.sh` 設 `ip6tables` DROP 時失敗會被忽略，所以 2.2.0 的 `run_worker.sh` 在有網路時另外給 docker `--sysctl net.ipv6.conf.all.disable_ipv6=1` 和 `net.ipv6.conf.default.disable_ipv6=1`（映像不變，仍是 `dw-worker:1.2.0`）。docker 不接受這個 sysctl 時容器起不來（失敗即關閉）。實際有效與否用 `doctor.py --probe` 在容器裡驗證；本版沒有在真實 Docker 上跑（見 TASK_REPORT 的 UNVERIFIED）。
  - 名稱清單：`--allow-file`（預設是同資料夾的 `dns_allow.txt`，裡面只有 `api.anthropic.com`），加上 `--login` 和 `--allow`，依序合併、去重、轉小寫；有不合法的名稱就 exit 2，清單是空的也 exit 2（要沒網路就用 `--offline`）。
  - `--login` 加 `claude.ai`、`platform.claude.com`、`console.anthropic.com`，只有第一次登入要用。
  - `--allow <host>` 再加別的名稱。`*.example.com` 代表它底下的子網域（不含本身）：只解析，不開 443。
  - `--offline` 是 `--network none`，完全沒有網路，也不啟動 resolver。
- DNS（1.2.0，`dns_allow.py`，只用標準庫）：容器的 `/etc/resolv.conf` 指向 `127.0.0.1`（`--dns 127.0.0.1`），53 埠轉到 `dns_allow.py` 的 5353。
  - 它以使用者 `dwdns` 跑，沒有任何 capability、`no_new_privs`；`dw` 結束不了它，也搶不到 5353。
  - 只回答白名單名稱的 A / AAAA（class IN、一個問題、opcode 0）。不在清單的名稱回 NXDOMAIN；其他型別（TXT、MX、ANY…）回 REFUSED；格式錯回 FORMERR；上游都沒回應回 SERVFAIL。
  - 轉給上游時用新的隨機 ID、名稱轉小寫、不帶 worker 送來的其他欄位；回來的答案要對得上 ID 和問題才轉回去。
  - 被擋的名稱寫一行 `dns_allow: refused <名稱> type <n>` 到容器的 stderr（同一名稱只寫一次，最多 100 個）。
  - 上游：`DW_DNS_UPSTREAM`（以空白分隔的 IPv4），沒設就用主機 `/etc/resolv.conf` 裡不是 `127.x` 的 IPv4 nameserver（WSL 的 `127.0.0.53` 容器連不到）。都沒有就 exit 2，請設 `DW_DNS_UPSTREAM`。
  - 沒有關閉開關（Q2）。直接 `docker run` 不帶 `DW_DNS_UPSTREAM`，容器拒絕啟動。直接問 `8.8.8.8`、`1.1.1.1` 這類 DNS 伺服器會被拒（UDP EPERM、TCP 連線被拒）。
- `--dry-run` 只印出 docker 指令，什麼都不跑。selftest 用它檢查掛載、權限和環境變數。

實測（2026-11-07，WSL2 docker，repo 在 `/mnt/d`，throwaway clone）：

| 項目 | 結果 |
|---|---|
| C1 pull 基底（digest） | 7.4 秒 |
| C2 build（含 apt 和 Claude Code 2.1.317 安裝） | 73 秒；之後只改腳本重 build 3 秒；image 797 MB |
| C3 開容器到結束（`-- true`） | 有防火牆約 0.95 秒，`--offline` 約 0.59 秒 |
| C4 容器裡 `git status` | 約 0.6 秒（主機同一份 clone 約 0.09 秒） |
| C4 容器裡 selftest（`--offline`） | 1304/1304 通過，約 390–430 秒；只在 Windows 跑的案例不算（junction、8.3 短檔名、反斜線等）。主機同一份 clone 1326/1326，約 283 秒 |
| C5 防火牆和繞路探測 | 35 案全部符合預期（見下） |
| C8 容器裡 `setup_project_settings.py --runtime-guard --protect-director /director --apply`，再 `doctor.py --probe --director /director` | linked worktree：enforced=5、not_verified=2（audit_log 還沒有紀錄、permissions），not_enforced=0，exit 0。主 checkout 多一項 worktree NOT_ENFORCED（不是 worker 自己的 worktree）。這是 1.1.0 的結果；1.2.0 起 linked worktree 在容器裡是 K1 shared .git，isolation 會報 NOT_ENFORCED |

1.2.0 實測（2026-11-07，同一台機器，`dw-worker:1.2.0`，來源都是 throwaway clone）：

| 項目 | 結果 |
|---|---|
| 重 build（只改腳本，快取） | 約 3 秒，沒有下載 |
| K1 容器實測 | 9/9：worker 在容器裡 commit；clone 的 hooks/ 和 config 沒被改；`collect` 印 COLLECTED 和 worker 的 commit；原 repo 只多了 `refs/dw-workers/w1/k1`，worker 打的 tag 和移動的 main 都沒進來；原 repo 過 `fsck --strict` |
| DNS 容器實測 | 20/20：`api.anthropic.com` 解析得到（UDP、TCP），`example.com` 和 `<亂數>.api.anthropic.com` 解析不到；TXT 被拒；直接問 `8.8.8.8`、`1.1.1.1` 被拒；HTTPS 只連得到白名單；resolver 以 `dwdns` 跑，`dw` 結束不了它、改不了 iptables、搶不到 5353；`--offline` 照常；不帶 `DW_DNS_UPSTREAM` 拒絕啟動 |
| doctor 容器實測 | 8/8：`--clone` 的 isolation 六項全過（ENFORCED），worktree 報 the worker's own clone；`--git-common` 印 WARN K1，isolation 報 own .git (K1) FAIL（NOT_ENFORCED） |
| K2：`worker_clone.sh create` 和日常 git，ext4（`~`）對 `/mnt/d`（drvfs），DW repo 55 個檔，兩輪 | create 0.63–0.82 秒 對 3.10–3.49 秒；`git status` 10 次 0.07 秒 對 1.96–2.05 秒；寫 1000 個檔 0.04–0.05 秒 對 4.20–4.68 秒；`add` 加 `commit` 0.23 秒 對 11.2–13.8 秒；之後 `git status` 10 次 0.12–0.15 秒 對 5.1–6.1 秒 |

C5 探測，全部在容器裡以 `dw` 身分跑：
- 能連：`api.anthropic.com:443`。
- 連不上（REJECT 或 DROP）：
  - `curl https://example.com`（0.09 秒內被拒）、`example.com:443`、`1.1.1.1:443`（直接用 IP）、`github.com:443`、`api.anthropic.com:80`
  - `host.docker.internal:443`、gateway 的 22 和 2375（docker API）
  - 對 resolver 以外的 DNS（9.9.9.9）、IPv6
- 做不到：
  - 以 `dw` 改 iptables、`su` 成 root（沒有 sudo）
  - 寫 `/` 和 `/usr/local/bin`、寫 `/director` 和 `/director/orders`、掛 tmpfs
- 都沒有：capability（Inh、Prm、Eff、Bnd、Amb 全 0）、docker socket、`/mnt/c`、`/mnt/d`、`~/.ssh`、`~/.config/gh`、像憑證的變數名稱。
- `git status`、`git commit`（帶 `-c user.name=... -c user.email=...`）照常可用，主 checkout 和 linked worktree 都實測過；commit 後主機上的 `git worktree list` 照常。
- 在容器裡真的跑 `git worktree prune`：exit 0，但別的 worktree 的紀錄都還在（寫不進唯讀的 `worktrees/`）；linked worktree 自己的紀錄也還在，`prune -n` 什麼都不列。

已知風險：
- **K1：`.git` 整個可寫（只剩舊的 `--git-common`）。** 1.2.0 的 `--clone` 已經解決：原 repo 不掛進容器，worker 只動得到自己的 clone，總監只收那一條分支。下面是 `--git-common` 仍有的情況，實測在容器裡能做到：
  - 移動或刪除別的 branch 的 ref、打 tag、改 `packed-refs`、寫 objects。
  - `hooks/` 和 `config` 唯讀之後，放 hook、設 `core.hooksPath`、加 alias 都擋下了。這三條是「容器裡寫、主機上跑」的路。
  - `worktrees/` 唯讀之後，容器裡的 `git worktree prune` 刪不掉別的 worktree 的紀錄。代價：容器裡不能 `git worktree add`；`git gc` 有別的 worktree 時會 exit 128（它要改別的 worktree 的 reflog），要 gc 就在主機上跑。
  - 剩下的會影響 ref 的正確性，但不會在主機上執行東西。總監驗收時用 `git rev-parse <worker 分支>` 取候選 commit，不信 worker 寫的 ref。
  - worktree 本身的檔案（腳本、`.claude/settings.local.json`）容器裡照樣能改，主機上之後有人跑它就會執行。這和不用容器時一樣，靠 hook_guard 的 G40 和審查。
- **K2：drvfs 慢，filemode 不同。** `/mnt/d` 上的 git 慢很多（上表：`git status` 約 28 倍、`add` 加 `commit` 約 50 倍）。`--clone` 把 clone 放在 WSL 的 ext4 就沒有這個問題。image 設 `core.filemode false`，免得 `/mnt/d` 上每個檔都顯示權限改了。
- **K3：Desktop 開的 session 不在容器裡。** 只有用 `run_worker.sh` 開的 CLI worker 有隔離。
- **K4：容器用的是 account B 的額度。** 第一次要 PO 在容器裡 `/login`。憑證只存在 volume 裡，DW 不碰。
- **K5：容器裡的 Claude Code 版本另外釘。** 和主機分開升級；doctor 在容器裡報的是容器裡的版本。
- **K6：容器裡的設定寫的是容器路徑。** 在容器裡跑 `setup_project_settings.py`，hook 指令和 audit log 路徑都是 `/work/...`、`/repo-git/...`，這份 worktree 之後只能在容器裡用。audit log 檔名 1.2.0 起是 `{worktree}-{container}.jsonl`：`{worktree}` 是 `DW_WORKER_NAME`（`run_worker.sh --name`），`{container}` 在 hook 執行時換成容器 ID 前 12 碼。所以同一個 repo 開兩個容器 worker 各寫各的紀錄，每份各自一條鏈；`--rm` 每次開容器 ID 都不同，所以每次開容器也是新的一份。
- **DNS 剩下的路。** 1.2.0 的 `dns_allow.py` 只回答白名單名稱，資料不能再藏在任意名稱裡送出去。剩下的：
  - 白名單名稱的查詢仍會到上游，上游看得到名稱、A 或 AAAA、時間。
  - 查詢的時間點（查或不查、隔多久查）可以當成很慢的隱密通道。
  - `*.` 開頭的名稱可以查任意子網域，資料能藏在子網域名稱裡；預設清單沒有 `*.` 名稱，加之前要想清楚。
- **IP 只在開容器時解析一次。** `api.anthropic.com` 的 IP 在 session 中途換掉，連線就會失敗，要重開容器。

## usage_mix.py（1.3.0）

6.0.0（KI-360）：兩次壓縮相隔不到 25 分鐘，或壓縮後離門檻不到 8 萬 token，印 `~ WARN COMPACT_TOO_OFTEN`。`resume_inject.py` 在壓縮後的第一輪也會說，並附建議的門檻。

```text
python -I -X utf8 usage_mix.py --since 2026-11-01 [--until ...] [--session <id 字首>] [--project-dir <資料夾名>] [--all] [--by-session] [--json] [--check]
```

- 讀 `~/.claude/projects` 的對話紀錄（含 subagent），每次呼叫算額度等價量：輸入 × 1 + 快取寫入 × 1.25 + 快取讀取 × 0.1 + 輸出 × 5（每 token），平分給它選的工具呼叫。同一個 `message.id` 拆成幾行的先合併（L-035），分叉或續接的 session 重複的只算一次。
- 印五大類的比例和門檻（讀和查 ≤ 30%、實際動手 ≥ 30%）、細類、各 session 的比例，最後一行 `RESULT ON_TARGET|OFF_TARGET`；`--check` 沒達到就 exit 1。
- shell 指令依序歸類（1.3.1 把原本的 `shell_other` 拆開）：`wait_board`、`render`、`engine_run`、`log_check`、`git`、`disk`；python 執行（`python`、`py -3`、`pytest`、`uv run`、直接跑 `.py`）是 `python_other`，帶審查工具名的是 `review_tools`；`build`（make、cmake、msbuild、dotnet、cargo、npm、node、gcc、pip 等編譯建置）；`list_files`；`shell_search`（grep、rg、findstr、Select-String）；`file_ops`（cat、sed、cp、mv、mkdir、rm、echo、Copy-Item、Set-Content 等）；`sys_query`（程序、版本、環境變數、網路）；剩下的才是 `shell_other`。`build` 和 `python_other` 算實際動手，其他算讀和查。
- `~ NOTE WIDE_AGENT`（6.0.0，KI-476）：3 個以上的 general-purpose 子代理從頭到尾只用檔案和指令時印一行：幾個、共幾次呼叫、第一次呼叫中位多大。這類工作改派 `dw-worker`、`dw-reader`。
- `--by-session`（1.3.1）：每個 session 一行（它的 subagent 算在它身上），依花費排序：佔總量比例、呼叫數、等價量、五大類比例、花最多的五個細類。`--top N` 只列前 N 個、不含細類。
- RESTART 行：新 session 第一次呼叫的上下文、新 session 或壓縮後到第一個實際動手的呼叫數和等價量、依上下文大小的單價，和由這些算出的損益兩平點（`docs/04`「開新 session 划不划算」）。
- 損益兩平點背後的樣本（到實際動手的新 session 數、>=170K 和新 session 那一段的呼叫數）最少的一項少於 5 個時，印 `RESTART break-even NOT_ENOUGH_DATA (n=…)`，不下結論（2.5.0；`--min-cases N` 可調）。
- `--reads [N]`（2.5.0）：在 LOOPS 前多印 `READS` 行，列出被讀最多次的前 N 個路徑（預設 20）、次數和加權成本（Read 工具，以及 cat / head / tail / `sed -n` / Get-Content 這類讀檔命令）。用來找出可以改成摘要或快取的重讀。路徑只印在本機畫面，不寫入任何檔案；沒有 `--reads` 時不印路徑。
- 3.0.0（D7）：被計入的呼叫裡，usage 欄位不是非負數（布林值、文字、負數、無限大、usage 不是物件）時，那個值算 0，結果多 `partial`、`invalid_count`、`invalid_fields`，RESULT 前多一行 `PARTIAL usage: …`。範圍外的呼叫不算。exit code 不變。
- LOOPS 行（2.4.0）只算 `--since`／`--until` 範圍內的呼叫，依每次呼叫自己的時間（2.5.0 修正：2.4.0 用檔案修改時間挑整份 transcript，加了 `--until` 仍是「到現在為止」的累計）。
- `--patterns <檔>` 加專案自己的字（執行檔、審查工具名、建置指令），讓 shell 指令歸到對的類別；鍵可以是 `wait_board`、`render`、`engine_run`、`log_check`、`git`、`disk`、`review_tools`、`list_files`、`review_read`、`engine_mcp`、`python`、`build`、`shell_search`、`file_ops`、`sys_query`。專案字只放在那個檔，不進工具。
- 只印比例和數字，不印訊息內容。紀錄格式不是官方介面，改版後可能讀不到；讀不到就印 UNKNOWN，不印 0。

## status_gen.py（1.3.0）

```text
python -I -X utf8 status_gen.py --out <線的資料夾>/status.py --log <log> --hash-file <檔> --outputs <資料夾> --disk <WS> --disk-min-gib 20 --git <worktree>
python -I -X utf8 status_gen.py --out <DIRECTOR>/status.py --config templates/status_director.json   # 總監版：先把路徑改成專案自己的
```

- 產生的 `status.py` 只讀、只用標準庫，總長最多 `--max-lines` 行（預設 60），每行最多 `--width` 字；超過時頭尾都留，行內最長路徑（路徑太短就整行）的中段換成 `…`，行尾的狀態字（OK、LOW、計數）不會被切掉（2.2.4）。大 log 從檔尾讀，不整份讀進來。
- 一般段：LOG（log 尾段）、HASH（雜湊檔尾段、`--checksum` 檔的 SHA-256）、DISK（GiB）、GIT（分支、領先 / 落後、改動數、最近的 commit）、OUT（最新輸出）。
- 總監段（設定檔，都選用）：`po_page`（待決頁的計數：每項一個 regex，或 JSON 頁的 `list` 加 `field` / `value`）、`orders`（沒有結案字樣的工單）、`pending_sends`（還沒勾的 `- [ ]`）、`audit`（每份動作紀錄最近 `hours` 小時的筆數、被擋次數、讀 log 次數、session 數；讀 log 的判斷照抄 `poll_hint.py`）、`processes`（命令列含某字串的程序有沒有在跑）、`loops`（3.0.0 B10，取自 agy 2.3.0-ds.6：`{"path": "loops.json"}`，讀 `loop_guard.py scan --out loops.json` 寫的 JSON，印一行 LOOPS：檔案多久前更新、findings 數、有找到的類別次數、這份輸入查不到的類別（`bad_args=NOT_CHECKED`、`child_error_unhandled=NOT_VERIFIED`）、events／streams；掃描沒讀到任何呼叫印 NO_DATA；`agy_audit.py loops --out` 的格式也讀得懂。找到打轉不改 exit code，檔案在檢查點重跑 scan 更新）。
- 讀不到的路徑印 MISSING；磁碟低於門檻、讀不到待決頁或 LOOPS 檔、程序沒在跑時 exit 1。
- 2.1.0（shadow）：待決頁是文字頁（沒有 `extract`）時，若有項目 `STATUS: open` 但 `ANSWER:` 已填（不算空白或 `<…>` 佔位），多印一行 `PO hint: N item(s) still STATUS open with an ANSWER filled in (ID…)`：PO 可能已回覆但沒改狀態，計數會漏掉，要到頁上讀。exit code 不變。
- 2.2.0（shadow）：總監版設了 `po_page` 時，待決頁旁邊的 `DIRECTOR_STATE.md`（或 `po_page.state` 指定的路徑，相對於設定檔）沒有 `PO_PAGE_URL:` 開頭的行，多印一行 `~ PO_PAGE_MISSING: <路徑> has no PO_PAGE_URL line; publish and pin the PO page (BOOTSTRAP step 6)`，exit code 不變。2.2.0 以前建置的專案會看到它：照 `docs/11`「待決頁網頁的授權與備援」取得同意後補建，或寫 `PO_PAGE_URL: NONE reason=<原因>`。舊的 `status.py` 要用新 `status_gen.py` 重新產生（`--force`）才會印。
- 已存在的 `--out` 要加 `--force` 才覆蓋。

## dispatch_check.py（2.5.0）

```text
python -I -X utf8 dispatch_check.py --log DIRECTOR_LOG.md [--table <表.json>] [--strict]
```

- 每一筆 `DISPATCH <WO-ID> rev=<n> sha=<雜湊>` 行在 `|` 欄寫 `class=<難度類別> effort=<等級>`（可加 `model=`），gate_check 照樣讀得到。
- 預設表（`docs/05`「派工難度表」）：`mechanical` off/low（3.0.0 B18：`off` 是不思考，給只照清單做的機械工作，平台有才用，例如 DeepSeek；Claude Code 沒有 off，用 low）；`routine` medium/high；`dev`、`ui` high；`root_cause`、`fix_after_fail`、`realism`、`core_engine` xhigh；`repeated_failure` xhigh/max。`--table` 用 JSON 換掉整張表。3.0.0 B11：沒給 `--table` 時，規則 checkout 裡唯一的 `adapters/*/EFFORT_TABLE*.json`（例如 dshdw 的 `adapters/deepseek/EFFORT_TABLE_DSH.json`）就是預設表，印一行 `~ TABLE <檔>`；不只一個是輸入錯誤（exit 2，請給 `--table`）；沒有（基板、裝好的 `DIRECTOR/tools/`）用上面的表。
- 沒寫、類別或等級不認得、等級不在表裡：印 `~ WARN EFFORT <WO-ID> line <n>: …`；最後一行 `DISPATCH_CHECK: OK|WARN records=n warnings=n`。只提醒，exit 0；`--strict` 有 WARN 就 exit 1；檔案讀不到或表格式錯 exit 2。
- 重複派工（`--dup "<標題和範圍>" [--resume "<glob>"]... [--repo <repo>]... [--since "14 days ago"] [--threshold 0.5]`）：新任務的字和各線 RESUME_STATE 的 `NEXT_STEP:`、各 repo 最近的 commit 標題比 token Jaccard（共同字 ÷ 全部字；中日文用相鄰兩字）。達門檻的印 `~ WARN DUP <分數> <來源>: <內容>`，最後一行 `DUP_CHECK: OK|WARN compared=n matches=n threshold=x`。沒達門檻的最像 3 筆印 `~ NOTE DUP_NEAR`。分數只用來排序，是不是同一件事看過再決定。
- 語言行（4.0.0，P-LANG）：專案有 `language`（`--config`，否則從 log 旁、上一層或它們的 `DIRECTOR/` 找 `director_work.json`）時，DISPATCH 行的 `|` 欄沒寫 `lang=<language.user>`、或寫了別的語言，以及 `<log 資料夾>/orders/<WO-ID>.md` 沒有 `LANG = <tag>` 行，都印 `~ WARN LANG_MISSING …`，算進 warnings。`--order <工單>…` 單獨查工單，最後一行 `ORDER_LANG: OK|WARN orders=n warnings=n`。沒有 `language` 設定就不查，輸出和以前一樣。

## delete_guard.py（2.5.0）

```text
python -I -X utf8 delete_guard.py [路徑 ...] [--list <清單>] [--repo <repo>]... [--refs "<glob>"]... [--no-basename]
```

- 每個候選用完整路徑（`/` 和 `\` 都試）和檔名去找；`--no-basename` 只找完整路徑。不分大小寫。
- `--repo`：那個 repo 的追蹤檔（`git grep -F -i -I`）；`--refs`：其他宣告輸入的檔（RESUME_STATE、PLAN、工單），glob 可用 `**`。檔案自己提到自己不算。
- 印 `REFERENCED <候選> (n places)` 加最多 5 個 `檔案:行號`（不印那一行的內容），或 `CLEAN <候選>`；最後一行 `DELETE_GUARD: REFERENCED|CLEAN candidates=n referenced=n`。
- exit 1 有被引用、0 全部乾淨、2 輸入錯誤（沒有候選、清單讀不到、`--repo` 不是 git repo、沒有 git）。只讀，從不刪、不搬。刪除流程見 `docs/06b`「刪檔之前」。

## round_check.py（1.3.0）

```text
python -I -X utf8 round_check.py [--dir <worktree>]        # 資料夾裡每份 RESUME_STATE*.md
python -I -X utf8 round_check.py --resume <RESUME_STATE.md> ...
```

- RESUME_STATE 的 `FIX_ROUNDS:` 每個缺陷一行：`- <缺陷>: round=<n> set=<n> study=<檔名>|NONE`。`set` = (round − 1) // 3 + 1。
- 第 4 輪起，研究檔要存在，而且每個做完的組都有 `## SET n`（或 `## <缺陷> SET n`）一節，填了 `WHERE:`、`ALTERNATIVES:`、`DECISION:`（`docs/07` 第 4 節）。
- 每個缺陷印 OK / FAIL，最後一行 `ROUNDS: PASS|FAIL files= defects= failed=`；有 FAIL 或找不到 RESUME_STATE 就 exit 1。專案的 guard_check 對每個 worktree 跑它。
- 2.5.0：第 2 組（之後每組）沒過，研究檔那一節要寫獨立診斷 `DIAGNOSIS_BY:`（不同的審查者或模型）和 `DIAGNOSIS_RESULT:`；有寫 `IMPLEMENTER:` 時兩者要不同。沒寫或相同印 `~ WARN NO_INDEPENDENT_DIAGNOSIS`，不改 exit。

## dw.py（6.0.0，KI-386）

```text
python -I -X utf8 tools/dw.py start                     開工：接續檔、要求和到期的事、沒收尾的工作
python -I -X utf8 tools/dw.py dispatch <工單 ...>        派工前：dispatch_check --order、以前的結論、問題總表、派工行
python -I -X utf8 tools/dw.py list                      要求、問題、計劃、完成表
python -I -X utf8 tools/dw.py done <報告> <工單>         交件：報告對工單、指派給它的要求和決定、改了哪些、對實際動作、語言、幾輪、沒收尾的、交付紀錄
python -I -X utf8 tools/dw.py health                    環境、專案自己的檢查、防護、分類和整理（--map 看全部）、升級、工具有沒有用、接了哪些 hook
python -I -X utf8 tools/dw.py usage [--days 7]          額度花在哪、重看紀錄和乾等
python -I -X utf8 tools/dw.py pretest [改到的檔 ...]     只跑專案設定的測試前檢查
```

- 共用選項：`--repo`、`--config`、`--all`（每支工具的完整輸出）、`--dry-run`（只列會叫什麼）、`--timeout`（一支最久幾秒，預設 120）。
- 每個指令先列到期的事。結尾一定是 `CHECKED`、`NOT_CHECKED`（沒查什麼、為什麼）、`TODO`，最後一行 `DW <指令>: OK|TODO|NOT_CHECKED ran= not_checked= todo=`。結束碼 0 沒事、1 有事、2 什麼都沒查到，或該跑的工具沒跑成（不會印 `OK`）。
- 接了 hook 的專案不用記得跑 `done`（6.1.0，KI-522）：寫下有 `ORDER:`（指得到工單）和 `RESULT:` 的報告，就在背景查和這張單有關的項目，最久 90 秒，不留程式；停下時說查到什麼，每個只說一次。報告、工單或提交變了，舊結果就不算，重查；還在跑、沒查成都不說成通過。整個專案的兩項（盤點、試合）只在自己跑 `done` 時看。
- `pretest` 裡專案自己的檢查加 `"reuse": {"files": [...], "env": [...]}`（git 看不到但會用到的檔和環境變數，沒有就寫 `{}`），內容沒變就引用上次通過的紀錄；`--fresh` 全部重跑（KI-393）。
- 它不做判斷，只叫別的工具。一支壞掉或太久，其他照跑，那一支寫在 `NOT_CHECKED`。原來的工具名字和參數都照用。
- 沒裝 hook 的專案，工作途中沒有提醒也擋不到動作；收尾的檢查在 `dispatch` 和 `done` 裡跑（KI-405）。
- `pretest` 的設定在 `director_work.json`：`"pretest": {"pre_tr": ["--config", "PRE_TR.json"], "hash_check": [...], "自己的檢查": {"cmd": [...]}}`；`{python}`、`{repo}`、`{director}` 會換成實際位置。`DIRECTOR/PRE_TR.json` 在，就不用設。

## poll_hint.py（1.3.0）

- PostToolUse hook（matcher `Bash|PowerShell|Read|TaskOutput`）。`tail`、`Get-Content`（`gc`、`cat`、`type`，以及 `head` / `less` 讀 .log .out .err .txt）算一次讀 log。同一個 session 在 `--window` 秒（預設 600）內第 3 次讀同一份檔，就回一段提示「等完成通知」，計數歸零。永遠 exit 0，不擋。
- 安裝（專案的 `.claude/settings.local.json`）：
  ```json
  "PostToolUse": [{"matcher": "Bash|PowerShell|Read|TaskOutput", "hooks": [{"type": "command", "command": "\"<PYTHON>\" -I -X utf8 \"<DW>/tools/poll_hint.py\""}]}]
  ```
- 以前照這裡裝成 `Bash|PowerShell` 的，重跑 `setup_project_settings.py --apply` 會改成新的範圍；專案自己訂的範圍不動，同一項裡專案自己的 hook 留在原來的範圍。
- 6.0.0（KI-426）也算：用 Read 看 `.log`／`.out`／`.err`／`.output`（往下翻頁不算），看背景工作的工具。這個對話自己放到背景的工作，做完平台會通知，第 2 次看就提示。`sleep 45; tail run.log` 這種停在前面等 20 秒以上，10 分鐘內第 2 次就提示，半小時最多一次；平台有給實際秒數就照實際算，馬上結束的迴圈不算。
- 不提示：同一個指令還做了別的事、使用者中間說過話、那件工作已經結束、紀錄是這個指令自己寫的、內容沒變而換個角度看（查原因）。
- `report` 多一行 `POLL_WASTE`：重看和乾等各幾次、占指令的幾 %、一共停了幾分鐘。每週看一次。
- 什麼算讀 log（5.1.0 KI-301）：`tail` 任何檔（`tail -n +200 a.py` 這種翻頁不算）；`Get-Content`／`gc` 要檔名像 log（`.log`、`.out`、`.err`、`.txt`）或有 `-Tail`／`-Wait`；`cat`、`type`、`head`、`less`、`more` 只算像 log 的檔。參數的值（`-Encoding utf8`）、含 `$` 或反引號的字、導向目標、heredoc 內文都不當檔名；所以 `tail $LOG` 這種寫在變數裡的檔不會計數。
- 報告：`poll_hint.py report --log <動作紀錄或 glob> [--log ...] [--since 2026-11-01 | --days 7] [--sessions <sessions 檔>] [--json]`，每個 session 一列：讀幾次、幾份檔、最常讀的檔、提示會出現幾次。最後一行 `POLL_REPORT: sessions= log_reads= hints= lines= logs= since=`。只讀。

## report_vs_audit.py（1.3.0）

```text
python -I -X utf8 report_vs_audit.py --report <報告.md> --log <動作紀錄.jsonl> [--log ...] [--session <id>] [--tolerance-min 10] [--order <工單.md>]
```

- 報告裡的主張來自兩處：`RAN:` 行（`` RAN: `指令` exit=0 at=19:40 ``，exit 和 at 可省），以及 TESTS / EVIDENCE / DONE 欄位裡看起來是跑 selftest、Unity、Blender 或雜湊檢查的 `` `指令` ``（同一行的 `exit=N`；PASS、OK、通過 當成 exit 0）。
- session 取 `--session`，沒有就取報告的 `SESSION_ID:`，再沒有就取紀錄裡唯一的 session_id；都沒有就 exit 2。
- shell 指令比對同一個 session 的 Bash / PowerShell 紀錄（空白、引號、斜線方向不計；紀錄被截在 500 字的比前段）；`mcp__` 工具比對工具名。exit 0 要有一筆 ok，其他 exit 要有一筆 error；有 `at=` 就要在誤差內。只被 hook 擋下的會寫明。紀錄的雜湊鏈斷了印 `FAIL log: hash chain`。
- 最後一行 `REPORT_VS_AUDIT: PASS|FAIL|NONE claims= ok= failed= session= logs= unverified=`（`unverified=` 是 2.2.4 加的，放在最後）；FAIL exit 1，不能跑 exit 2。
- 只證明「有跑、結果和報告一致」，不證明跑的內容對；動作紀錄沒有 exit code，用 ok / error 判斷。
- 2.2.3（L-052、L-054）：
  - 換行、`;`、`&&`、`||` 把指令切成幾段（兩邊都切，每段各自去掉啟動程式），多段的主張可以對到 heredoc、跨行 `python -c`、PowerShell here-string 這類多行腳本，順序要一樣；`RAN:` 下面用 ``` 包起來的一段算一個主張，exit / at 寫在結尾的 ``` 後面（沒收尾的不算）。
  - `at=13:17（備註）` 只取時間；主張裡的全形（備註）不比；一個詞列了幾個編號（`AC-1/AC-2/AC-4`、`AC-1/2/4`、`AC-1..AC-5`）時每個編號都要有一筆，缺的那個會點名。
  - 有省略的主張（`...`、`x...`、只有中日文的詞如「同上」）可以跳過紀錄裡的選項（`-x` / `--x` 加一個值）；`427fcef...` 對到以它開頭的詞；`wo-003` 對到以它開頭、接著 `-`、`_`、`.` 的檔名。被截的紀錄行，主張有 3 個詞一路對到行尾也算。
  - 比到幾筆時，顯示最接近 `at=` 的那筆（沒寫 at 就是最後一筆）。沒有一筆結果相符、而那筆在主張之後還跑了別的指令時，狀態是後面那段的，所以印「exit=N not checkable」，算 OK。
  - 兩種 shadow WARN（exit code 不變）：`RAN:` 清單裡沒有 `` `指令` `` 的一行（沒東西可比）；報告寫 `SCOPE_CHECK: … PASS`，但跑了報告裡多數指令的那個 agent 最後一次 commit 之後沒有成功跑過 `scope_check.py`。
- 2.2.4（WO-DS-006 試跑重跑出的 64 條誤判，去識別後做成 selftest 案例）：
  - 變數先展開再比：同一呼叫或同一 agent 較早的呼叫裡的指定（`X=v`、`export X=v`、`$x = 'v'`、here-string、`$env:X = v`、`set X=v`、PowerShell 的 `a + b`）給 `$X`、`${X}`、`$env:X`、`%X%` 值；找不到值的變數在它那個詞裡代表任意文字。
  - `git -C DIR x` 當成 `cd DIR ; git x`；全形 `；` 也是分句。字中的 `...`／`…` 代表任意文字（`.../repo`、`<WS>/.../x.py`）；7 位以上的短 hex 對到以它開頭的完整 hex；宣告的絕對路徑可以對到紀錄裡以它結尾的相對路徑；兩個中日文詞之間的詞一起略過。
  - `at=` 收 `HH:MM:SS` 和區間 `HH:MM–HH:MM`（區間長度加進誤差）；`AC-1 .. AC-6` 有空格也算範圍；選項順序不同（每個選項連同它的值）也算同一條指令；`python -c "..."` 去掉啟動程式後太短時連啟動程式一起比。
  - RAN: 之前就開的 ``` 圍欄不算 RAN 區塊。多段主張沒有一筆呼叫全包時，可以依時間順序在不同呼叫裡逐段找到（OK，附註記）。
  - **UNVERIFIED**（in log cut part）：主張在任何呼叫都找不到，但 `at=` 範圍內有一筆被截在 500 字的呼叫、而且同一報告另一條指令對到了它。主張可能在被截掉的那段，紀錄證明不了有跑、也證明不了沒跑，所以是獨立狀態：不算 OK、不算 FAIL，最後一行另計 `unverified=n`，exit code 不變；審查的人要自己看這幾條。在截斷呼叫留下來的那段就對得到的主張仍是 OK。
  - harness 對應的工具（紀錄的 `tool_raw`，例如 pwsh）在這個 session 從沒有 error 狀態時，狀態不帶 exit code：宣告 exit 不是 0 印「not checkable」。
  - 沒有人跑的指令照樣 FAIL（selftest 有對照組）。
- 2.2.1：被截在 500 字的紀錄行照 JSON 規則解回（`\"`、`\\` 還原；2.2.0 沒還原，含引號或反斜線路徑的長指令比不到）。比對前去掉 `&`、`cmd /c`、啟動程式（python、py、pwsh、powershell、node、bash 等）和它的啟動旗標；`...`、`…`、`<名稱>` 當萬用字；單一檔名可以對到以它結尾的較長路徑；靠詞比對時至少要 2 個實詞（只寫啟動程式不算）。只比 Bash / PowerShell 的紀錄。紀錄有 `kind=rebuild` 行時多印 `~ note: a log was rebuilt from a transcript ... (by <重建工具>)`，重建工具取自那一行的 `source.by`（`transcript_audit.py`，或變體自己的重建工具，例如 dshdw 的 `dsh_audit.py build`；沒寫就當 `transcript_audit.py`）。

- 2.2.5（WO-DW-225 B2，WO-DS-008 r2 的誤報與時間錯）：
  - `at=` 收全形 `～`／`〜` 區間；`--tolerance-min` 預設 10。
  - 比對前兩邊都拿掉只設 TEMP / TMP / TMPDIR / PYTHONIOENCODING / PYTHONUTF8 的句子，和指令前面的這類指定（`TEMP=x python ...`、`env TEMP=x ...`）。
  - 紀錄裡的相對路徑另外照那筆呼叫的資料夾（輸入的 `workdir` / `cwd`、同一呼叫較早的 `cd`、`Set-Location`、`pushd`）解成絕對路徑再比；Git Bash 的 `/<碟>/x` 等於 `<碟>:/x`。shell 函式定義（`name(){ ...; }`）先拿掉，呼叫處展開。
  - 一句的主張可以少寫紀錄裡的選項（OK，附註少了哪些），但會削弱執行的選項（`-f`、`-n`、`-k`、`--force`、`--warn`、`--dry-run`、`--no-...`、`--skip...`、`--allow...`、`--ignore...`、`--quick`、`--only` 之類）少寫照樣 FAIL。
  - 每條 FAIL 標類別：`沒跑 / 時間不符 / 結束碼不符 / 格式`；最後一行多 `time_mismatch=n not_run=n`。沒跑的主張，`at=` 附近開頭兩個詞相同的呼叫列為提示。
  - `--lead 檔`（可重複）：查 lead 自己寫的檔（GATE_VERDICT、DIRECTOR_LOG）。RAN 行照樣當主張；每一行以 `YYYY-MM-DD HH:MM` 開頭的時間戳，拿最早把這一行寫進去的那筆呼叫比：比呼叫晚 1 分鐘以上、或早超過 `--tolerance-min`，FAIL（時間不符）。加 `--repo` 時，寫了 COMMIT 和 7 位以上 hex 的行另外和那個 commit 的時間比。找不到寫入呼叫的行另計 `stamps_unfound=n`。
  - 最上層攔下所有例外，exit 2 一行，不印 Traceback。
  - 時間不要手打：RAN 行和時間戳用 `ran_line.py` 產生。
- 5.1.0（KI-302）：紀錄裡找不到值的變數（`$x`、`$_`、迴圈變數）不再算證據，以前一行有幾個變數就能讓沒跑過的指令變成 OK。
  - 主張的程式名稱，和至少 2 個詞，要在紀錄裡有寫出來的字可以對；變數可以佔一個位置，但不算數。路徑有一部分是變數（`$ROOT/tools/x.py`）照樣算。
  - 只能靠變數對上的主張印 **UNVERIFIED**（in log variables），不算 OK、不算 FAIL，exit code 不變，審查的人要自己看；連一個寫出來的字都對不到就是 FAIL（沒跑）。
  - 主張照呼叫的原文寫（連 `$x` 一起抄）時仍是 OK。主張要對到完整的詞，`ls` 不再對到 `tools` 裡面的字。
- 5.1.0（KI-317）：寫報告的那一步不能替報告作證。
  - 比對前去掉「只是寫出去的文字」：`cat`／`tee` 這類指令的 heredoc 內文、寫進檔案的 PowerShell here-string、腳本裡的報告行（`RAN:`、`TESTS:`、`` - `指令` ``）的反引號內容，和 `ran_line.py --cmd` 的文字。交給 bash、ssh、python 執行的 heredoc 照樣比；同一個呼叫裡真的跑過的指令也照樣算。
  - 動作紀錄有 agent 編號時，OK 行多印 `agent=<編號>`（主 session 是 `agent=main`），看得出是誰跑的；舊紀錄沒有編號就不印。
  - 報告沒有 `RAN:` 行：工單有鎖定測試、CHECKS 或 AUTO 驗收列，或 `TESTS:` 填了卻沒有指令，印 `WARN no_ran`；寫了指令但沒寫 `exit=`，列「這行沒寫結束碼」，紀錄裡它失敗而 `RESULT` 是 PASS 就不過；都沒有就註明 NONE 是「沒東西可查」，不是通過。exit code 都不變。工單用 `--order 檔` 指定；不給就照報告的 `ORDER:` 找報告旁邊或上層的 `orders/`。

## ran_line.py（2.2.5）

```text
python -I -X utf8 ran_line.py --to <報告.md> -- <指令> [參數 ...]       # 代跑，寫一行 RAN；exit code 是指令的
python -I -X utf8 ran_line.py --to <報告.md> --exit <N> --cmd "<指令>"  # 剛在別處跑完，馬上補記（at= 是現在）
python -I -X utf8 ran_line.py --stamp [--to <檔>] [--text "| <事件> | <依據>"]   # 印或加一行 YYYY-MM-DD HH:MM
```

- 時間取時鐘、exit code 取指令本身，不靠模型記憶（WO-DS-008 r2：報告差一小時、裁決時間晚 15 分鐘）。RAN 行接在報告 `RAN:` 區塊最後一行後面；沒有 `RAN:` 就在檔尾加。跨分鐘寫 `at=HH:MM-HH:MM`。
- `--print` 只印不寫；`--utc-offset +08:00` 指定時區。只寫 `--to` 指定的檔。指令起不來或寫不了檔：一行訊息、exit 2，不印 Traceback。
- 設了環境變數 `WORK_DIR` 時，`ran_line`、`evidence_record`、`release`、`browser_check` 把暫存檔（`tempfile` 和子行程的 TMPDIR / TEMP / TMP）放到 `WORK_DIR/tmp`（2.2.5，B9）。原因：Git Bash 自己匯出 TMPDIR，Python 的 tempfile 先讀 TMPDIR 才讀 TEMP，所以 `export TEMP=...` 對 Windows Python 沒用；agent 每次 Bash 呼叫又是新的 shell。
- 不是每輪必讀：寫報告、裁決、LOG 時才用。
- 怪檔案自測（2.2.5，B7）：`python -I -X utf8 <RULES>/templates/weird_inputs.py <資料夾>` 寫出空檔、BOM、控制字元、超長行、深層巢狀、錯誤編碼、UTF-16、混合換行、全形字元各一個檔，讀檔的工具逐一餵過，要給清楚的訊息或正確結果，不能出 Traceback。

## transcript_audit.py（2.2.1）

```text
python -I -X utf8 transcript_audit.py build --out <新紀錄.jsonl> [--force] --transcript <transcript.jsonl> [--transcript ...]
python -I -X utf8 transcript_audit.py build --out <新紀錄.jsonl> [--force] --session <ID> [--project-dir <專案資料夾>] [--root <~/.claude/projects>] [--no-subagents]
```

- 沒裝 hook 做完的工作，從本機 transcript 重建一份 `audit_log.py` 格式的紀錄：每個有結果的工具呼叫一行，`input` 用 `audit_log` 同一段程式遮罩、截在 500 字；`is_error` 的結果是 `kind=failure`（使用者中斷是 `interrupted`），其他是 `kind=result`；依結果的時間排序後串成雜湊鏈。`audit_log.py verify` 和 `report_vs_audit.py` 照讀。
- `--transcript` 也讀旁邊的 `<檔名>/subagents/*.jsonl`（`--no-subagents` 不讀）。`--session` 找 `<root>/<專案資料夾換成 - 的名字>/<ID>.jsonl`。
- 第 1 行是 `kind=rebuild`，`source` 記來源 transcript 的名稱、sha256、大小，和 `no_result`（還沒有結果，不寫）、`duplicates`（同一個 id 又出現，留第一筆）、`no_time`、`bad_lines` 的數目。
- 印 `TRANSCRIPT_AUDIT file= lines= sessions= no_result= duplicates= no_time=` 和新紀錄的 `AUDIT_HEAD`。exit 0 寫好；1 拒絕（`--out` 已存在）或沒寫成；2 不能跑（沒有 transcript、找不到工具呼叫、參數不對）。
- 2.2.5：`input` 預設整段保留，不再截在 500 字；`--input-limit N` 才照 hook 截，截過的行加 `"input_cut": true`，`report_vs_audit` 只比那筆的前段。
- 限制：`result.sha256` 算的是 transcript 裡的結果，和 hook 紀錄的不能互比；`duration_ms` 是 null；hook_guard 的 decision 行無法重建。transcript 格式是 Claude Code 自己的、沒有文件，格式改了會找不到工具呼叫並 exit 2。重建的紀錄只表示 transcript 裡有什麼，不能證明沒做別的事；有 hook 紀錄和 AUDIT_HEAD 錨點時，以那份為準。

## browser_check.py（2.2.0）

用無頭 Chrome 和假的 Artifact SDK 檢查選擇頁的行為（F04 F05 F07 頁面端）：錯指紋或舊格式回覆不會藏起題目、回條只配給總監採用的回覆、指紋不符禁止送出、重送沿用同一個 submissionId。

```
python -I -X utf8 browser_check.py [--chrome <Chrome 路徑>] [--page <choice_page.html>]
python -I -X utf8 browser_check.py --list <網址或檔> --out 舊.json     # 6.0.0（KI-477）：列出頁面上看得到的東西
python -I -X utf8 browser_check.py --list <網址或檔> --against 舊.json  # 少了、看不到、換掉的印 ~ WARN PAGE_LOST，結束碼 0；沒看成回 3
```

找瀏覽器的順序：`--chrome`、環境變數 `DW_CHROME`、PATH 上的 google-chrome／chromium／chrome、Windows 的 Chrome 與 Edge。找不到：印 `SKIP browser_check: NOT_CHECKED …` 並結束碼 3（6.0.0 起，KI-411）；`DW_REQUIRE_BROWSER=1`（CI 用）時結束碼 1。每項印一行 `名稱=True/False`，任一項 False 結束碼 1。selftest 不依賴它。

## choice_reconcile.py（2.2.0，shadow）

```text
python -I -X utf8 choice_reconcile.py register --db <DIRECTOR>/choice_inbox.sqlite3 --snapshot <一題一版.json>
python -I -X utf8 choice_reconcile.py publish  --db <DIRECTOR>/choice_inbox.sqlite3 --question CH-01 --revision 2 | --close
python -I -X utf8 choice_reconcile.py ingest   --db <DIRECTOR>/choice_inbox.sqlite3 --export <從選擇頁讀回來的.json> [--source <artifact id>]
python -I -X utf8 choice_reconcile.py rescan   --db <DIRECTOR>/choice_inbox.sqlite3
python -I -X utf8 choice_reconcile.py plan     --db <DIRECTOR>/choice_inbox.sqlite3 --question CH-01 --revision 2 [--wo WO-012] [--orders <DIRECTOR>/orders]
python -I -X utf8 choice_reconcile.py advance  --db <DIRECTOR>/choice_inbox.sqlite3 --question CH-01 --revision 2 --from QUEUED --to CLAIMED --session <名字> [--generation N] [--result <文字>]
python -I -X utf8 choice_reconcile.py settle   --db <DIRECTOR>/choice_inbox.sqlite3 --key <來源鍵> --to NOTED|SUPERSEDED|CLOSED [--result <文字>]
python -I -X utf8 choice_reconcile.py status   --db <DIRECTOR>/choice_inbox.sqlite3 [--now <ISO>] [--late-min 10] [--stuck-min 30] [--json]
```

- 選擇頁回覆的本機帳本（`docs/12` 第四、六節），一個 SQLite 檔：`revisions`（每題每版的快照和 hash，登記後不能改）、`questions`（頁面上現在是哪一版、題目開或關，和快照分開記）、`inbox`（每筆回覆一列，用來源鍵和冪等鍵去重）、`decisions`（每題每版最多採用一筆和它的狀態）、`effects`（固定的 WO 編號、持有者、世代、結果）、`events`（每一步誰動的）、`quarantine`（讀不懂的那幾筆）。
- 回覆身分是 `questionId + revision + snapshotHash + submissionId`；冪等鍵是 `<source>|<kind>|<submissionId>`（`docs/12` 第六節）。
- `register` 印 `snapshotHash=sha256:…`（JSON 排序鍵、UTF-8、不含 `snapshotHash` 和 `id`）；同一版內容不同就 `REFUSED`，exit 1。一題第一次登記時同時當成現行版；之後的新版只存快照，等 `publish`。
- `publish --revision N` 把現行版指到 N（要先登記過）；`--close` 記成題目已關。之後所有回覆重判一次，印 `REEVALUATED <來源> <舊> -> <新>`。匯出裡的 `decisions`、或新版的有效回覆，也會帶動現行版。
- `ingest` 的 JSON：`{"source": "<artifact>", "decisions": [...], "choiceReplies": [...], "notes": [...]}`，每筆是 db 的欄位加 `id`。匯出沒有最上層 `source` 時用 `--source` 補；兩者都沒有就當成 `artifact` 並印 `WARNING`（同一筆換一份匯出重送會多算一次）；兩者不同時以匯出的為準，也印 `WARNING`。逐筆讀：讀不懂的那筆進隔離區（`QUARANTINED <來源> reason=`），其他照記。新題的回覆用登記時存的選項重建 `choice` 指的那個選項，跟回覆的 `selectedOptionSnapshot` 比 `key`（有 `label` 也比 `label`）；不一致進隔離區（`reason=snapshot_mismatch`），不記帳、不排工。回覆沒附 `selectedOptionSnapshot`（舊頁面）或那一版還沒登記，照記並印 `WARNING`，不擋。每筆標 `ok`、`legacy`（2.0 舊題）、`note`、`duplicate`、`conflict`、`conflict-late`（題目已採用別的答案後才到）、`conflict-same-submission`、`stale`、`question-closed`、`bad-hash`、`bad-choice`、`unknown-revision`；`ok`、`legacy` 以外的只記錄，進 `RECEIPT_PENDING`，要回給使用者。`unknown-revision` 在快照登記後自動重判；重判時選項對不上的改標 `snapshot_mismatch`，留在 `RECEIPT_PENDING`，不會排工。題目已關閉的 2.0 舊答案記成 `legacy-closed`，直接 `CLOSED`。重送的留言記 `duplicate`，直接 `CLOSED`。再跑一次同一份不會多記（`already=`）。
- `rescan` 重讀隔離區和等快照的回覆。
- `plan` 在 `BEGIN IMMEDIATE` 裡採用最早一筆 `RECORDED` 回覆，先查這一版還能不能做（現行版、hash、題目開著、沒有登記了卻還沒上頁面的新版）：新版待發布印 `HOLD`，其他不符印 `REFUSED`，exit 1。可以就給固定 WO 編號（沒給 `--wo` 就取帳本和 `--orders` 裡最大號加一），印 `PLANNED <鍵> <WO> ... identity={...}`；再跑還是同一張（`already`），已經不能做時多印 `WARNING` 和下一步 `advance --from <目前狀態> --to RECONCILE`。沒有可採用的回覆 `NOTHING`，exit 1。
- `advance` 只照 `RAW → RECORDED → PLANNED → QUEUED → CLAIMED | RECONCILE → RECEIPT_PENDING → CLOSED`（`PLANNED | QUEUED | CLAIMED → RECONCILE`、`RECONCILE → CLAIMED | QUEUED`）走；不是一步 exit 2。動到 `CLAIMED` 或 `RECONCILE` 的要 `--session`，沒給 exit 2。狀態已經不是 `--from`、或 `--generation` 不對，就 `LOST`，exit 1。領取時再查一次版本，世代加 1，記下持有者；只有持有者能交成 `RECEIPT_PENDING`，別人（含 2.1 沒有持有者的領取）`REFUSED`，要先 `CLAIMED → RECONCILE` 接手。持有者以外的人接手一定要帶 `--generation <看到的世代>`，沒帶印 `REFUSED ... a takeover needs --generation N`，exit 2；接手記一筆 `takeover from <原持有者>`。
- `settle` 結案沒被採用的那幾列：留言 `NOTED`、被取代 `SUPERSEDED`、回給使用者後 `CLOSED`；`--key` 是隔離區的來源鍵時 `CLOSED` 代表確認是垃圾，之後不再提起。已被採用的要用 `advance`，exit 1。
- `status` 列出還沒結束的：只有 `ok`、`legacy` 的 `RECORDED` 回覆超過 `--late-min` 分才標「沒交出去」，留言另計 `notes=`；`PLANNED / QUEUED / CLAIMED / RECONCILE` 超過 `--stuck-min` 分標「收到但卡住」；版本已不能做、2.1 沒有持有者的領取另有提示。`receipts_pending` 算所有還在等回條的回覆（含已採用的）。最後一行 `CHOICE_RECONCILE: open= not_handed= stuck= receipts_pending= notes= reconcile= quarantined= clear=yes|no states= (shadow: hints only)`，一律 exit 0；沒有帳本也 exit 0。`status` 打開 2.1 的帳本時也會升級它（見下），不是唯讀。`--json` 只印一份 JSON（`schema: dw-choice-status/2`，摘要行在 `summary`），沒有帳本、帳本壞了也一樣。
- 帳本檔壞了、壞 `--now`、資料夾不存在：`register` 以外的指令只印 `CHOICE_RECONCILE: SHADOW_ERROR <原因>`，exit 0（`status --json` 印成一份 JSON）；`register` exit 2。`publish` 找不到快照、版本不對是 `REFUSED`，exit 1。帳本被另一個總監鎖住超過 `--busy-timeout`（預設 5 秒）：每個指令都印 `CHOICE_RECONCILE: BUSY <原因>`，exit 1（`status --json` 印一份 `"busy": true` 的 JSON），什麼都沒改，稍後重跑。只有 `MOVED`、`PLANNED`、`SETTLED`、`PUBLISHED` 代表狀態真的改了。
- 2.1 的帳本第一次被打開時自動升級（`PRAGMA user_version` 2）：先在升級的鎖內備份：複製到暫存檔，`PRAGMA quick_check` 通過、確定是 2.1 的帳本，才取名 `<帳本>.v210.bak`；這個名字已有檔案（例如上次留下的空檔或半截檔）就改用 `<帳本>.v210.bak.<UTC 時間>`，不覆寫。備份失敗就不升級，原帳本不動。之後補欄位和新表，每題最新一版記成現行版（來源 `backfill-2.1`），舊回覆補冪等鍵，已領取的世代記 1、持有者照留（2.1 沒記持有者的仍是空的，要先接手到 `RECONCILE`）。升級後 2.1 版工具不保證能讀。
- 仍是 shadow：只提示、不擋其他工具；讀 db 和寫回條仍由總監用 `ArtifactData` 做，本工具不連網。

## completion.py（2.3.0，N1）

```text
python -I -X utf8 completion.py <完成度表.md|.json> [--previous 上週.json] [--save 本週.json] [--root DIR] [--strict]
```

- 表要有 ID 欄和分數欄（`ID / 編號`、`score / 分數`），可加 `item / 項目`、`evidence / 證據`、`critical / 關鍵`、`weight / 權重`、`visibility / 可見度`、`phase / 階段`、`decision / 決定`。分數只能是 0 / 25 / 50 / 75 / 100。
- 100 要有證據路徑（存在、非空），沒有就算 75 並印 WARN：分數背後要有實際行為的紀錄。`visibility` 高的項目寫延後（after alpha、延後、later）要有 `decision`，否則 WARN。`visibility` 是玩家看不看得到，只收 high／medium／low（高／中／低）；P0／P1／P2 是嚴重度，不寫在這一欄。
- 證據寫相對路徑時，從完成度表所在的資料夾算起，不是從你下指令的地方；`--root DIR` 改起點。找不到時訊息會寫出實際去哪個資料夾找（5.1.0，KI-333）。
- `--previous` 多印 `prev` 和 `delta` 欄；`--save` 寫快照（schema `completion-v1`）。不是每輪必讀：被問進度或每週跑。
- 2.4.0（L10）：可加 `depends_on / 依賴 / 前置` 欄（ID 用 `;`、`,`、`、` 或空白分開；JSON 用 list；計畫檔沒有分數欄也能用，打 ✅ 算做完，6.1.0 KI-559）。有任何一列填了，就多印 `depends_on` 欄、`READY_NOW:`（還沒到 100、依賴全部算 100 的項目；被壓成 75 的 100 不算完成）和每個卡住項目一行 `BLOCKED <ID> (<分數>): waits for ...`。依賴的 ID 不在表裡、或依賴繞成一圈，印 WARN（`--strict` 會 exit 1）。沒有這一欄的舊表，輸出和 2.3.0 一模一樣。概念來自 steveyegge/beads（MIT），沒有複製程式碼。

## gate_check.py --feasibility（2.3.0，N2）

```text
python -I -X utf8 gate_check.py --feasibility <可行性紀錄.md> [...]
```

- 開一組修正、或凍結一個 gate 的數字之前，先用 CPU 搜尋有沒有可行解。紀錄寫 `FEASIBILITY:`（給哪一組）、`FEASIBLE_COUNT:`（找到幾個解；0 就不開這組）、`SCRIPT:`、`RESULT:`（JSON 有 `feasible_count` 時要相符）；gate 的 `THRESHOLDS:` 每行寫來源（`source=video|mocap|spec|...`）。

## 裁決的「自己查證的證據」（2.3.0）

- `gate_check.py --verdict`：判定是 PASS / PASS_WITH_WARNINGS / CONDITIONAL_PASS，就要至少一行 `- `<指令>` exit=<n> at=<HH:MM>`（`ran_line.py` 印的格式）；只有範例佔位（`<…>`）不算。FAIL、HOLD 這類不需要。
- 嚴重度：專案設定的 `"verdict_self_check"`。`"warn"`（2.3.x 預設）：缺這一行印 `~ WARN SELF_CHECK`，exit code 不變；`"fail"`：裁決 FAIL。設定從 `--config director_work.json` 讀，沒給就找裁決所在資料夾或上一層的 `director_work.json`；值不是 warn / fail 會印一行說明並用 warn。範例見 `director_work.example.json`。
- 裁決有「少了什麼：」那一行卻空著（或還是範本原樣），印 `~ WARN MISSING_NOT_SAID`，只提醒；舊裁決沒有這一行，不提醒（6.0.0，KI-478）。

## sim_check.py（2.3.0，N3）

```text
python -I -X utf8 sim_check.py --patch-config patch.json --sim-config sim.json --measured last.json --sim-output out.json [--tol 0.05]
```

- patch 和模擬讀同一個具名設定最好（同一個檔直接通過）；不同檔就逐項比（巢狀用 `a.b` 名稱）。`--measured` 的每個數字要在模擬輸出的容差內；沒給 `--measured` 是 FAIL，除非 `--first-run`。不符就「先修模擬」，TR 等它。

## waiver.py（2.3.0，N4）

```text
python -I -X utf8 waiver.py add     --file WAIVERS.json --lane <線> --until "<解除它的事件>" [--watch <檔>] [--reason "<為什麼>"]
python -I -X utf8 waiver.py snooze  --file WAIVERS.json --lane <線> --until "<事件>" --minutes 60
python -I -X utf8 waiver.py lift    --file WAIVERS.json --lane <線>
python -I -X utf8 waiver.py block   --file WAIVERS.json --branch <分支> [--note "<卡在哪>"]
python -I -X utf8 waiver.py unblock --file WAIVERS.json --branch <分支>
python -I -X utf8 waiver.py check   --file WAIVERS.json [--block-hours 8] [--wake-only]
```

- 豁免存在 JSON 檔（schema `waivers-v1`，原子寫入），每個程序重新讀，重開不會忘。`--until` 寫解除它的事件（例如授權續約、另一條線的 build 出來）；`--watch` 記那個事件會改到的檔的 SHA-256：內容沒變印 `WAIVED … (unchanged; do not wake)`，檔變了、不見了或 `snooze` 的時間到了才印 `WAKE <線>`。沒寫 until 印 `~ WARN NO_UNTIL`。
- `check`、`lift`、`unblock` 指到不存在的檔案時印 `WAIVERS: NOT_FOUND`、exit 2（5.1.0，KI-316；路徑打錯以前會被當成沒有豁免）。`add`、`snooze`、`block` 照樣建立檔案。
- `block` 記錄卡在整合的分支；超過 `--block-hours` 印 `~ INTEGRATION_BLOCKED`：建議在預設關閉的開關後面先合進去，不要一直等。
- 接法：閒置監看每次跑 `check --wake-only`，有 `WAKE` 行才叫醒那條線。最後一行 `WAIVERS: lanes= wake= blocked_long=`。

## templates/run_closing.py（2.3.0，N5）

```text
python -I -X utf8 run_closing.py run   --board <看板資料夾> --id <TR-ID> -- <指令> [參數 ...]
python -I -X utf8 run_closing.py go    --board <看板資料夾> --id <TR-ID> [--wait 300] [--poll 10] [--result <結果檔>]
python -I -X utf8 run_closing.py check --board <看板資料夾> --id <TR-ID> [--wait 300] [--result <結果檔>]
```

- `run`：第一件事寫 ACK，跑指令，`finally` 寫 DONE（含 exit code），失敗、中斷也寫：DONE 由腳本自己發，不靠人記得。
- `go`：寫 GO 並通知，等 `--wait`（預設 5 分鐘）看 ACK。沒 ACK 先看 DONE 或 `--result` 檔（已經跑完印 `DONE_WITHOUT_ACK`，不再吵），都沒有才補通知一次（`RENOTIFY`），再等不到印 `NO_ACK`、exit 1。
- `check`：印 `NONE / WAIT_ACK / NO_ACK / RUNNING / DONE / DONE_WITHOUT_ACK`；判 NO_ACK 前先看有沒有結果。
- 範本用 `<id>.GO / .ACK / .DONE` 檔當訊號。接到專案只改 `signal()`（怎麼寫看板、送通知）和 `seen()`（怎麼讀）兩個函式。

## doctor.py --licenses（2.3.0，N6）

```text
python -I -X utf8 doctor.py --licenses <授權清單.json|.md> [--license-days 3] [--licenses-only]
```

- 清單：JSON（list 或 `{"licenses": [...]}`，每筆 `tool`、`license`、`expires`）或 Markdown 表（tool / license / expires 欄）。剩不到 `--license-days` 天印 WARN，寫明是哪個工具持有的，例如 `license expiring: trial (held by image-editor) expires …, 2 day(s) left: renew it now`；過期、日期寫錯另列。
- 一般 doctor 執行把問題列成 WARN；`--licenses-only` 只查授權、不需要 git，最後一行 `LICENSES: ok= expiring= expired= bad=`，有問題 exit 1。

## line_brief.py（2.3.0，N7）

```text
python -I -X utf8 line_brief.py <線名> --config <status 設定.json>
python -I -X utf8 line_brief.py <線名> [--board 看板] [--match 字串] [--repo DIR] [--results DIR --glob "*.md"] [--log 檔]
```

- 設定放在 status 設定的 `"lines"`（`templates/status_director.json` 有範例；`status_gen` 會忽略它）。印 BOARD（看板裡提到這條線的行）、GIT（`status -sb` 和最後一個 commit）、RESULT（最新結果檔和開頭幾行）、LOG（尾段），最後一行 `LINE_BRIEF: <線> board= git= result= log=`；設定了的部分讀不到 exit 1。要看某條線時跑，不是每輪必讀。

## pre_tr.py（2.3.0，N8）

```text
python -I -X utf8 pre_tr.py --config pre_tr.json (--git-diff <base> | --changed <檔> ... | --classes <類別> ...) [--strict] [--dry-run]
```

- 設定（schema `pre-tr-v1`，範例 `templates/pre_tr.json`）：每個缺陷類別寫 `paths`（glob）、`checks`（argv、可寫 `{python}`、`{repo}`）和 `why`。改到的類別每個檢查都要 exit 0；類別沒有檢查印 `MISSING`，也擋 TR。沒歸類的檔印 `~ UNCLASSIFIED`（`--strict` 時也擋）。最後一行 `PRE_TR: PASS|BLOCK classes= checks= failed= missing= unclassified=`。

## pack_check.py（2.3.0，F1 + F5）

```text
python -I -X utf8 pack_check.py check  <審查包> [--leak-regex REGEX] [--min-part-fraction 0.02] [--margin 0]
python -I -X utf8 pack_check.py readme <審查包> [--out README.md]
```

- 審查包要有渲染腳本寫的 `manifest.json`（schema `review-pack-v1`：fps、sampled_frames、events、min_phase_frames、period_frames、images 每張的 camera / frame / subject_bbox / part / part_bbox、render、reference_render）。bbox 是渲染器投影出來的，不是從圖猜的。
- 檢查：事件影格有抽到、最大間隔不超過最短階段的一半、均勻間隔不是動作週期的倍數；主體每格在畫面內（寬高讀 PNG 檔頭）；近景的部位在圖內且佔至少 2%；檔名不帶版本或結論字樣；manifest 和實際檔案一致；動態模糊、景深、非 100% 解析度、有損格式、和參考不同的設定都 FAIL；README 只能列包裡真的有的檔。

## hash_check.py（2.3.0，F2 + F3 + F4）

```text
python -I -X utf8 hash_check.py compare --expected 基準.json --actual 這次.json [--allow-extra]
python -I -X utf8 hash_check.py stamp   --sources <來源> ... [--build <輸出> ...] --out build_stamp.json
python -I -X utf8 hash_check.py fresh   --stamp build_stamp.json [--sources ...] [--build ...]
python -I -X utf8 hash_check.py show    <組件或執行檔> ...
```

- `compare`：基準有、這次沒有的案例是 `MISSING`，FAIL，不是略過；多出來的預設也 FAIL。`fresh`：重算來源和輸出的內容雜湊和 stamp 比，不看檔案時間（checkout、複製、解壓都會改時間）。`show` 印 `<絕對路徑> sha256= bytes=`，CPU 重現時印實際跑的那支。做法見 `templates/CPU_REPRO.md`。

## flag_check.py（2.3.0，F6）

```text
python -I -X utf8 flag_check.py --flags 開關.json --log 執行.log [--before "<第二個 frame 的 log 樣式>"] [--first-lines 400]
```

- 每個開關在第一個 frame 前要有一行 `flag <NAME> read = <VALUE>`。整數開關讀到 `1.0`、`true` 是 `TYPE`；值不同是 `WRONG`；太晚是 `LATE`；沒有是 `MISSING`。任何一項就 `FLAGS: STOP`：這次執行不判定。程式端寫法（整數解析、值不對就停）見 `templates/CPU_REPRO.md`。

## round_check.py 的條件表（2.3.0）

- 研究檔每一節要有一張「測試條件 vs 參考條件」表（兩欄以上，至少一列每格都填）；沒有印 `~ WARN NO_CONDITIONS_TABLE`（2.3.0 只警告）。

## selftest.py

6.0.0（KI-350、KI-362）：`--docs` 跑所有會讀 `docs/`、`templates/`、README 的測試（程式自己找，不是固定名單），並量必讀大小的餘量（規則檔和小白模式都算進去），一分鐘內；不是發版證據。

```text
python -I -X utf8 selftest.py                     # 完整測試，一組一組跑；發版只認完整測試
python -I -X utf8 selftest.py --jobs 6            # 一樣是完整測試，同時跑 6 組
python -I -X utf8 selftest.py --quick             # 基本檢查，一兩分鐘
python -I -X utf8 selftest.py --fast --jobs 4     # 2 秒內跑得完的組全跑，約一分鐘；雲端同時跑這個，紅了最早知道
python -I -X utf8 selftest.py --changed [基準]    # 只跑和這次改動有關的測試組；基準預設 HEAD（還沒 commit 的改動）
python -I -X utf8 selftest.py --near [基準]       # 地基的組，加上直接用到改動的組；會寫另外有幾組沒跑
python -I -X utf8 selftest.py --part 1/2          # 完整測試平均分成兩份的第一份；全部份數都過才等於完整測試
python -I -X utf8 selftest.py --without-git       # 只在沒有 git 的機器上用：跑會去找 git 的測試組
python -I -X utf8 selftest.py --learn 紀錄檔...    # 從完整測試的輸出更新 SELFTEST_GROUPS.json
python -I -X utf8 selftest.py --pick +組,組         # 只跑這些（-組 是除了這些以外）；雲端的計畫用
python -I -X utf8 selftest.py --looks-at           # Linux：另外記下每組開過哪些檔
python -I -X utf8 selftest.py --cloud-plan         # try.yml：這次推送要跑哪些組
python -I -X utf8 selftest.py --cloud-count        # 雲端最後一個工作：計畫的組是不是都跑完
python -I -X utf8 selftest.py --release-plan       # selftest.yml：哪些已經有綠燈證明過，不必再跑；其他的照每組實際秒數分給各台
python -I -X utf8 selftest.py --release-part 系統 K/N   # selftest.yml：一台機器做計畫分給它的那一份
```

6.0.0（KI-391）：GitHub Actions 分工並行。完整測試在 Windows 分兩份、每台同時跑四組；新測試重跑兩次（完整測試那次算第 1 次）、沒有 git 的那一輪各是獨立的工作。

6.1.0（KI-561）：完整一輪單獨跑，從觸發到最後一台結束，目標 10 分鐘、上限 15 分鐘，最後那個工作（`counted`）印 `ROUND_TIME`。單獨跑多久是算的（KI-602）：每台實際跑的時間照開始的順序排進 20 台，計畫排完才開的工作從計畫結束算起，等基板那一輪的時間扣掉。實際等了多久、其中幾分鐘在等別版的機器、所有機器加起來幾分鐘也印，不影響結果。10 分鐘以內是 `OK`；超過 10 分鐘是 `WARN`，不紅，列出比上一輪綠燈多花最多時間的組（先找 10 分鐘以內的那一輪來比）；超過 15 分鐘是 `FAIL`，會紅。上限不為了新測試放寬：把它們改快，或併進檢查同一件事的組。新測試在每個系統的每個 Python 都跑，另外在一個 Python 上重跑兩次（Windows 共 4 次、Linux 共 5 次）；`fast` 跑過的組，Linux 的 Python 3.12 不再跑；哪些組不找 git，看上一輪的紀錄，這一輪再核對一次，有變就紅。上一版的測試在上一版工具上的結果不會變：每輪印成 `OLD_SIDE` 行，下一輪直接讀（`regress_all.py --old-side`），只重跑這一版工具那一邊；上一版的檔案、記錄方式或 Python 有一樣不同就不用，每題放 1～3 週就重跑一次，讀不到就兩邊都跑。
- 發版輪不重做綠燈證明過的事（KI-471、KI-499）。工作 `plan` 決定，記錄寫明省了幾組、哪一輪證明的和連結；看不出來的一律全跑。手動開的一輪和推送一樣照計畫，要整套重跑時勾 `everything`（6.1.1，KI-597）：
  - 同一份檔已經有綠的一輪（發版後推到 main）：不跑，只留綠勾和連結。
  - 變體：等基板那一輪跑完；基板是綠的、共用檔相同，就只跑會看到平台檔的組，再扣掉自己先前綠燈以後沒變的。新測試、舊版測試、沒有 git 的那一輪都照同一份名單；平台有自己那份的工具，用到它的組跑全部 Python。
  - 只改文字檔（`*.md`、版號）：只跑看得到那些檔的組（KI-495）。
  - 每組看過哪些檔由系統記錄（`--looks-at`），不是人寫的名單；最後的 `counted` 核對選到的每一組真的跑完。
- 分法由程式照 `SELFTEST_GROUPS.json` 的耗時算，並核對各份加起來等於全部；少一組就失敗。設定檔漏了某一份，selftest 自己的測試會失敗。
- 沒有 git 的那一輪只跑會找 git 的組。名單來自實際紀錄：每組跑完會印 `git=yes` 或 `git=no`，Windows 和 Linux 都看過是 `no` 才省略；沒看過、看不出來，或那一組用到的程式後來改過，一律跑。完整測試發現省略的組其實有找 git，就失敗並請你用 `--learn` 更新。
- `--shuffle 數字` 打亂各組的先後，印出數字，同一個數字得到同樣的順序；雲端有一個 Python 版本用固定順序，其他版本打亂。
- `--part` 和 `--without-git` 的最後一行標 `NOT_RELEASE_EVIDENCE`；`release.py` 不接受單獨一份當發版證據。

6.0.0：新的測試組寫在 `tools/selftests/test_*.py`，不再加進 `selftest.py`。那裡每個最外層的 `def test_...` 就是一組，不必登記；`check`、`run` 這些共用函式直接用，組數和檢查點數照算，`--only`、`--changed`、`--jobs` 一樣適用。和別組同名會停下來。

6.0.0（KI-379）：`--jobs N` 開 N 個程序分著跑，組別和檢查跟逐組跑完全一樣，每個程序有自己的暫存資料夾。兩種跑法都是每組一跑完就印 `[第幾組/總數] 結果 組名 通過/總數 秒數`；某一組出錯、程序結束或超過一小時，記成失敗（`DIED`），其他組照跑。最後核對每一組都有一個結果，並印總時間和最慢的五組。會共用暫存資料夾以外東西的組寫進 `ALONE`，排到最後單獨跑。測試一開始就把自己降成低於一般的優先順序，不跟使用者正在做的事搶。

5.1.0（KI-331）：`--quick` 和 `--changed` 的最後幾行一定寫跑了幾組、沒跑幾組、沒測什麼，並標 `NOT_RELEASE_EVIDENCE`。`--changed` 用「測試組的原始碼有沒有提到改過的檔」來挑；改到 `selftest.py` 的共用部分、`_runtime.py`、`_common.py` 這類大家都用的檔，或有檔案沒有任何測試組提到時，就跑全部並說明原因。挑得到不代表都測到，合併前仍要跑完整測試。

5.1.0（KI-307）起，在裝了工具的專案裡跑（旁邊有 `INSTALL_MANIFEST.json`、上一層沒有 `PURPOSE.md`）只驗安裝：檔案和安裝紀錄一致、每支工具語法正確、`hook_guard.py` 放行 `git status` 並對 `git push --force` 有反應，印 `selftest: INSTALL_ONLY n/n passed`。測試組要讀規則包自己的檔案，所以印一行 SKIP；`--only <組名>` 仍可單跑一組，缺檔時照名稱 SKIP。任何地方都可以用 `--install-only` 只做這一段。

改過任何工具、`vocabulary.json`、`docs/02`、範本或每輪必讀的文件就跑一次。也會檢查：文件和範本裡的固定用詞和 `vocabulary.json` 一致；`START.md` 標「每輪必讀」的文件合計不超過上限（`MUST_READ_LIMIT`，3.0.0 起為 8,192 bytes：四份必讀從 2.1.0 的 9,550 減到 8,173）；README＋BOOTSTRAP＋這四份合計不超過 24 KB（`memory_size_check.py --chain`，`test_chain_size_300`）。要提高上限，commit 訊息寫明原因。GitHub Actions 在每次 push 和 PR 跑同一支（`.github/workflows/selftest.yml`），另外在 PATH 上沒有 git 的環境跑會找 git 的那些組。

- 變體版號（3.0.0 B16）：查基板版號和 CHANGELOG 的測試都經過 `upstream_300(root)`：有 `BASE_VERSION` 和 `CHANGELOG-upstream.md` 就讀這兩份（變體），否則讀 `VERSION`、`CHANGELOG.md`（基板）；待決頁用詞掃描也略過 `CHANGELOG-upstream.md`。所以變體不用為了自己的 `X.Y.Z+標籤.N` 版號覆寫整份 selftest（`test_upstream_300`）。
- 沒有 git（2.1.0）：要建 git 測試資料的測試組整組略過，每組印一行 `SKIP <測試組>: needs git, none on PATH`；其餘照跑，有失敗照樣 exit 1。有 git 時這些測試組照常跑，建資料失敗仍是失敗。`test_no_git` 自己把 git 從 PATH 拿掉，確認 `evidence_record run` 仍寫紀錄、`--rerun` 是 NOT_RUN、doctor 說沒有 git。
- 最後一行（2.2.4）：`selftest: 通過/總數 passed; skipped=N`。每一行 `SKIP`（沒有 git、沒有 bash、不能建 symlink、沒有 8.3 短檔名、GIT_DIR 太長）都算進 skipped，不算進 passed；exit 規則不變（有 FAIL 才 exit 1），所以有 SKIP 要看這一行。
- 指令文字（2.5.0）：比對指令文字的測試用 `either_quoting(argv)`，POSIX 單引號（`shlex.join`）和 Windows 雙引號（`list2cmdline`）兩種都收，Windows 本機和 Linux CI 測的是同一件事（`test_quoting_either_250`，接續 2.3.0 `test_ran_line_posix_230`）。
- 長路徑（2.2.4）：selftest 開頭給整個 process 設 `GIT_CONFIG_COUNT`／`core.longpaths=true`（原本有就接在後面），它叫起來的工具裡的 git 也吃得到；測試建的本機 origin 另外在 repo 裡設 `core.longpaths`。`test_submodule_ignore` 的 GIT_DIR 超過 220 字時印 `SKIP test_submodule_ignore: GIT_DIR <n> chars > 220 (git limit)`。

### 已知限制（2.2.4，Windows 長路徑）

- 路徑超過 260 字時 git 會報 `Filename too long`。`setup_project_settings.py --apply` 會在每個 repo 自己的 git 設定裡寫 `core.longpaths=true`（印一行 `LONGPATHS`，5.0.0 KI-034）；全域設定不動。
- GIT_DIR（`.git` 資料夾，或子模組在 `.git/modules/` 下的資料夾）超過約 220 字時，git 本身就停止（`'$GIT_DIR' too big`），`core.longpaths` 也沒用；只能把 repo 放在短一點的路徑。
- 本機路徑當 remote（push、clone、fetch 到同一台電腦的另一個 repo）時，對方那一側的 git 不會繼承 `GIT_CONFIG_COUNT`／`GIT_CONFIG_PARAMETERS`（`git -c` 也一樣），要在對方 repo 裡設 `core.longpaths`，或用 `--global`。

## 建議另外寫的（依專案）

- **guard_check 的專案列**：5.0.0 起 guard_check 有通用版（下面 `guard_check.py`）；專案自己的續航機制（計時器、排程、監看、記憶大小，接續前一張工單的 `round_check.py --across 舊 新…`）寫進 GUARDS.md「怎麼檢查」欄的 `` `run: 指令` ``，見 `docs/06b`。
- **排程看板工具**：有總管時，看板的讀寫（go / wait / ack / quiet / hold）用一支小工具統一，名稱檢查和 ACK 逾時警示寫在工具裡，見 `docs/02`。

## migrate_check.py（5.1.0，KI-332）

```text
python -I -X utf8 migrate_check.py --project <專案資料夾>            # 只讀：列出每一項和怎麼改
python -I -X utf8 migrate_check.py --project <專案資料夾> --write    # 先備份，再改標 auto 的項目
python -I -X utf8 migrate_check.py --project <專案資料夾> --answer window=change --answer danger:D03=keep --words "他的原話"
```

| 項目 | 是什麼 | `--write` 怎麼做 |
|---|---|---|
| `SCOPE_BARE` | 工單範圍寫了沒有斜線的項目（`x.py`）。5.1.0 以前只指最上層，現在任何一層都算（KI-314） | 改成 `/x.py`，維持原本的意思。已經派出去的工單不改，要改就出新的 REVISION |
| `OLD_VERSION` | 規則檔還寫著別的規則包版號 | 沒有日期、只有一個版號的行改成現在裝的版號；其他的可能是歷史，自己看 |
| `STATE_MISSING` | `DIRECTOR_STATE.md`、`RESUME_STATE.md` 缺了範本有的行或段落 | 補上，內容寫 `<待填：migrate_check>`，不替你編 |
| `TODO_FORMAT` | 待辦清單不是 `stop_gate.py` 讀得懂的格式 | 標題改成設定的字，`- x` 改成 `- [ ] x`；已經混著寫的不猜 |
| `TO_FILL` | 上次補的 `<待填：migrate_check>` 還沒填 | 不改，自己填 |
| `CONFIG` | `setup_check.py` 對設定檔說的問題 | 不改，照訊息處理 |
| `ASK_USER`（6.0.0） | 只有使用者能決定的：DW 以前寫的 25 萬壓縮門檻、專案關掉的檢查 | 不改。他回答後用 `--answer` 記，見 `docs/15`「升級時問一次」 |

- 每一行標 `[auto]`（`--write` 會改）或 `[manual]`（自己改）。備份在 `<總監資料夾>/migrate_backup/<時間>/`，備份和原檔不同就停，一個檔都不改。換行和其他內容照舊。
- 重跑 `--write` 不會再改，也不會再備份。
- 最後一行 `MIGRATE: OK|LISTED|WRITTEN|INVALID items= auto= manual= changed_files=`；有項目也是 exit 0（只提醒），讀不到專案 exit 2。
- 不查：其他規則檔的內容對不對、舊教訓有沒有過時。

## ruler_check.py（2.6.0，N1、N5）

```text
python -I -X utf8 ruler_check.py lines --pattern "cam=(.+?) overlap" --input run.log --real-line "<從 log 複製的一行>" [--expect-min 34]
python -I -X utf8 ruler_check.py files --input captures/ --glob "*.jpg" [--expect-min 1800]
python -I -X utf8 ruler_check.py lines --pattern ",arrive" --input trace.csv --cap-key skippedOverCap --required ",arrive" --required-min 34
```

量尺先證明看得到，才判產品。對到 0 筆、少於 `--expect-min`、`--real-line` 對不上、trace 截斷而需要的列不夠：INVALID（exit 1）。最後一行 `RULER: OK|INVALID matches=n files=n problems=n`。只讀。

## run_plan_check.py（2.6.0，N2）

```text
python -I -X utf8 run_plan_check.py --plan PLAN.json --repo <工作樹> --commit <要跑的 commit>
python -I -X utf8 run_plan_check.py --plan PLAN.json --log r1=run1.log r2=run2.log
```

計畫檔（run-plan-v1）每場寫 `args`、每個開關的 `code`（`path:line`）、每個輸出項的 `code`。跑之前查程式位置在 commit 裡；跑完比對 log 的啟動參數。不符的場次 INVALID，不判。最後一行 `RUN_PLAN: OK|STOP runs=n problems=n`。只讀。

## 2.6.0 的選項（pre_tr、pack_check、waiver）

- `pre_tr.py` 設定的 `inputs`：`[{"path": "Library/x.json", "sha256": "...", "source": "從哪裡拿"}]`，路徑相對 `--repo`；缺了 `MISSING_INPUT`，雜湊不同 `INPUT_CHANGED`。
- `pack_check.py`：重複內容 `~ DUPLICATE`，最後一行結尾 `unique=n`；manifest 的 `"required_segments": {"swing_t0_t8": [100, 101, 102]}` 沒有獨特圖就 FAIL。
- `waiver.py snooze --file W.json --lane A B C --until "weekly reset" --to 2026-11-27T00:00`：收尾時一次寫好全部線。

## lang_check.py（4.0.0，P-LANG）

```text
python -I -X utf8 lang_check.py <檔案…> [--config director_work.json] [--lang zh-Hant-TW] [--po]
python -I -X utf8 lang_check.py --hook stop|prompt --config <director_work.json>      # hook，輸入是 stdin 的 JSON
```

- **設定只有一處**：`director_work.json` 的 `language`（`user` 語言代號、`label` 給人看的名稱、`check` 為 `warn`／`off`（舊設定的 `po_error` 照收，等於 `warn`）、`min_ratio`、`min_units`）。規則檔的「語言」行、`INDEX.md` 的「回報語言」照抄 `label`；`doctor.py` 比對三處，不一致印 `~ WARN LANG_MISMATCH`（`--lang-config` 可指定設定檔）。4.0.0 B7（N10）：規則檔用 `@路徑` 匯入的檔（`CLAUDE.md` 的 `@AGENTS.md`）裡的「語言」行也算，跟 `memory_size_check.py` 用同一套匯入規則。
- **專案詞彙表**（5.1.0，KI-334，可不設）：`language.terms_ok` 寫詞的清單（`["視頻"]`），或一個檔案的路徑（相對 `director_work.json` 的資料夾；一行一個詞，或 Markdown 表的第一欄）。表裡的詞 `--plain` 不提醒，算比例時也不算別種文字；其他照舊。檔案讀不到會說一聲，並當作沒設。
- **判讀**：只數文字，不呼叫模型。程式碼區塊、行內 code、網址、路徑、含 `_ . = :` 或數字的字、全大寫代號、引用行（`>`）、`<!-- lang: off -->` 到 `<!-- lang: on -->` 之間都不算。空格分詞的語言一個字算 1，中日韓兩個字算 1。一行裡有 15% 是使用者語言的文字，整行就算他的語言（6.0.1），中文句子夾很多英文詞不會被提醒。全文比例低於 `min_ratio`，或從某一行開始換了語言而且一直到結尾（至少 `min_units` 且占全文四分之一），印 `~ WARN LANG_DRIFT ratio=… from line N`。太短（不到 `min_units`）印 `SKIP`。只看文字種類，不看是哪個字、哪個詞：簡體、大陸用語、照抄的名稱都不會被點名。
- **exit**：文字內容不影響 exit，一律 0（`--po` 是舊選項，照收、沒有作用）；全部是空的 exit 3；參數錯、設定檔或檔案讀不到 exit 2。
- **其他工具怎麼用它**（都只提醒，不擋）：`resume_inject.py` 注入時一定印一行 `LANG: <language.user>（<label>）`，超過 max-bytes 也保留；`gate_check.py` 檢查 report／verdict／resume 時加印 `~ WARN LANG_*`；`handoff.py export` 查 `INDEX.md`、`RESUME_STATE.md`、`DIRECTOR_STATE.md`（`director_work.json` 讀不到或 `language` 欄位有錯時印 `~ WARN LANG_CONFIG`，不會默默跳過，B9b）；`release.py` 多一個 `STEP lang`（讀 HEAD 的 `docs/` 和 `templates/`，從不停下）；`dispatch_check.py` 印 `LANG_MISSING`；`setup_check.py` 檢查 `language` 欄位格式。
- **停下前先檢查的 hook**（6.0.0）：`setup_project_settings.py --config <director_work.json> --stop-gate --apply`，或設定檔寫 `"stop_gate_hook": true`；`--stop-gate-only` 只在 `--repo` 加這一個 Stop hook，寫之前先試跑，原有的 hook 和設定都不動，舊檔先備份。
- **hook**（`setup_project_settings.py --config <director_work.json> --lang-hook --apply`，或設定檔寫 `"lang_hook": true`）：寫進專案的 `.claude/settings.json`，Stop 和 UserPromptSubmit 各一筆，沒有 matcher。`--lang-hook-user --apply` 由工具合併進 `~/.claude/settings.json`：原有的 hook 保留，舊的 lang_check 項目換新，舊檔留一份 `settings.json.bak-dw-<時間>`；不加 `--apply` 只印會合併什麼和一行可直接執行的指令，`--apply` 由使用者自己下（5.0.0 KI-035、C1A 裁定 9）；代理自己跑 `--apply` 時 hook_guard 的 G44 會問（KI-196）。
  - Stop：回覆文字先讀 `last_assistant_message`，沒有才讀 transcript 的最後一則助手文字。大半是別種文字就提醒一行（`systemMessage`，下一步也交給模型），從不擋。`--state` 是舊選項，照收、沒有作用。
  - UserPromptSubmit：讀 transcript 的上一則助手回覆，大半是別種文字就印一行提醒加進上下文，從不擋。
  - hook 不論輸入是什麼都 exit 0。
- **hook 格式查證**（對照官方 hooks 文件 https://code.claude.com/docs/en/hooks）：
  - 已核對：共同欄位 `session_id`、`transcript_path`、`cwd`、`permission_mode`、`hook_event_name`；Stop 輸入 `last_assistant_message`；Stop 回傳 `{"decision": "block", "reason": …}`（或 exit 2 加 stderr）；Stop 被擋後續跑有上限；UserPromptSubmit 輸入 `prompt`，exit 0 時 stdout 純文字加進上下文；Stop、UserPromptSubmit 不支援 matcher；`timeout` 單位是秒；`systemMessage` 是通用輸出欄位。
  - NOT_VERIFIED：`stop_hook_active` 欄位（所以另外用小紀錄檔）；Stop 在 exit 0 時純 stdout 的去向；Stop 上 `systemMessage` 怎麼顯示；transcript JSONL 每一行的結構（工具兩種寫法都讀：`{type, message: {role, content}}` 和 `{role, content}`）；實機行為（本版只用假的輸入測過）。
- **已知誤報**：整段引用外文（例如貼英文錯誤訊息當正文）會提醒一行；只是提醒，由模型看前後文決定。用 `>` 引用或 `<!-- lang: off -->` 包起來就不算。
- **已知漏報**：純表格、幾乎全是代號或路徑的報告，可數的字太少，判成 `SKIP`；中途只換幾句又換回來的，不到門檻不報。
- **選用 lingua**：`--backend lingua` 給空格分詞的語言（英、法…）逐行分辨；沒裝就印一行 `~ NOTE`，退回標準計數。

## lang_check.py --plain（4.0.0，P-PLAIN）

```text
python -I -X utf8 lang_check.py --plain <檔案…> [--config director_work.json] [--glossary PO_GLOSSARY.md]
python -I -X utf8 lang_check.py --plain <改後檔> --keep-facts <改前檔>        # 改寫有沒有弄丟數字、代號
python -I -X utf8 lang_check.py --vale-styles <資料夾> [--glossary PO_GLOSSARY.md]   # 產生 Vale 規則
```

- **只提醒**：永遠 exit 0；參數錯（`--plain` 配 `--po` 或 `--hook`、指定的 `--glossary`／`--keep-facts` 檔不存在、讀不到的檔）exit 2。最後一行 `PLAIN_CHECK: OK|WARN|SKIP warns=n`；沒有可讀的字是 `SKIP`。
- **四類提醒**，各附行號和例子：
  - `~ WARN PLAIN_CODE`：像 `WO-019` 這種代號（大寫字母開頭、`-`、數字），第一次出現沒附白話。`UTF-8`、`SHA-256`、`ISO-8601` 這類標準名稱不算；行內 code、路徑和檔名裡的不算。
  - `~ WARN PLAIN_TERM`：`PO_GLOSSARY.md` 表上的名詞第一次出現沒附白話。英數名詞比對整個字（`gate` 不會比到 `gate_check`），全小寫的名詞不分大小寫；中文名詞直接比對。表上像 `R-xx` 的代號格式不比（交給 PLAIN_CODE）。「已熟」標題下的表不提醒。
  - `~ WARN PLAIN_ENGLISH`：目標語言是中日韓時，一句至少 `english_min_units` 個單位，英文詞占 `english_ratio` 以上。
  - `~ WARN PLAIN_LONG`：目標語言是中日韓時，一句超過 `long_sentence` 個字（中日韓一字一個、英文一詞一個）。句子以 。！？；!? 和表格的 | 切開，英文以句點加空白切開；一行沒標點就算一句。
- **怎樣算「附了白話」**（寧可漏報，不要誤報；同一句裡任一條成立就算）：
  1. 緊接著括號，括號裡至少兩個中日韓字：「WO-019（登入頁改版）」。
  2. 在括號裡，括號前是至少兩個中日韓字的名稱：「登入頁改版（WO-019）」。
  3. 緊接著冒號和至少兩個中日韓字：「gate：一道關卡」。
  4. 同一句有「就是／指的是／意思是／也就是／是指／代表」。
  5. （只限名詞）同一句裡出現名詞表白話欄裡連續四個以上的中日韓字。
  只看第一次出現；後面再出現不管。
- **名詞表**：預設從（第一個）檔案所在資料夾往上找 `PO_GLOSSARY.md` 或 `DIRECTOR/PO_GLOSSARY.md`，找到含 `.git` 的資料夾（repo 根目錄）為止；stdin 從目前資料夾找。找不到就印一行 `~ NOTE PLAIN_TERM skipped…`，PLAIN_TERM 這類跳過，其他照查。表的格式見 `templates/PO_GLOSSARY.md`：第一欄名詞（多個寫法用 ／、/、、 隔開），第二欄白話。
- **門檻**：`director_work.json` 的 `language.plain`，預設 `{"long_sentence": 60, "english_ratio": 0.4, "english_min_units": 10}`（`docs/13`）；不認得的鍵或錯的型別，`setup_check.py` 和 `--config` 都會指出來。沒給 `--config` 就用預設。
- **--keep-facts**：比對改前、改後兩份的「事實」：日期（2026-12-04）、時間（14:30）、版本（v4.0.0、3.0.0-x.2）、代號（WO-019）、檔名（REPORT.md 等常見副檔名）、數字（千分位逗號拿掉後比，3,400 等於 3400）。改前有、改後沒有的印 `~ WARN PLAIN_FACT_LOST`（行號是改前檔的）。清單編號（「1.」）不算。數字改寫成國字也會報，只是提醒。
- **其他工具怎麼用它**（都只提醒，不擋）：`gate_check.py` 檢查 report／verdict／resume／match 時，對 PO 會讀的部分加印 `WARN PLAIN_*`：檔案第一行是 `<!-- dw: po-message -->` 就整份，否則是標題含「給 PO」或「PO 版」的那幾節（到下一個同級或更高的標題為止）；和 `LANG_*` 一樣，要找得到有 `language` 的 `director_work.json` 才跑。`release.py` 試跑（dry run）時多一個 `STEP plain`：查 CHANGELOG 這一版裡標題含「PO 版」或「給 PO」的那一節；沒有這一節就 `SKIP`。
- **Vale（選用，不必安裝）**：環境變數 `DW_VALE` 指定程式路徑（`DW_VALE=off` 關掉），否則找 PATH 上的 `vale`。找到就在暫存資料夾寫 `.vale.ini`（`StylesPath = styles`、`MinAlertLevel = suggestion`、`[*.md]` 的 `BasedOnStyles = DWPlain`）和 `styles/DWPlain/`，跑 `vale --config <ini> --output=JSON --no-exit <暫存檔>`，代號和名詞以內建檢查為準：`DWPlain.Codes`、`DWPlain.Glossary` 的提醒不併進來，因為 Vale 的代號規則只認「中文名稱（代號）」一種解釋寫法、名詞規則不看有沒有解釋，併進來會把上面五種寫法已解釋的字再報一次（4.0.0 B8e）。其他 Vale 規則的提醒併進同一份輸出，標成 PLAIN_VALE，結尾標 `(Vale <規則>)`；同一個字重複的只留一筆。偵測到 Vale 時第一行印「偵測到 Vale：代號和名詞以內建檢查為準，其他 Vale 提醒併在下面」。Vale 跑不起來（exit 不是 0／1、輸出不是 JSON）印一行 `~ NOTE` 後只用內建檢查。沒有 Vale 印「未偵測到 Vale，改用內建檢查」。
  - `tools/styles/DWPlain/Codes.yml`：`conditional` 規則，`first` 抓代號，`second` 抓「中文名稱（代號）」，同一個代號在檔案裡有一次附名稱就算。
  - `Glossary.yml` 由 `--vale-styles` 從名詞表產生：`substitution` 規則，`swap` 是「名詞: 白話」；只放英數名詞（中文名詞在 Vale 預設的字邊界下比不到），名詞裡的正規表示式符號加反斜線。名詞表改了就重產。
  - 提醒：把 `--vale-styles` 產的規則檔拿去編輯器直接用時，名詞每次出現都會被標，代號只認「名稱（代號）」這種寫法；要照上面五種寫法判斷，請跑 `lang_check --plain`。
  - 對照官方文件（https://docs.vale.sh ，2026-12-04 查）已核對：`conditional` 的 `first`／`second`／`exceptions`／`ignorecase`，`second` 對全檔有效；`substitution` 的 `swap`（被比對的寫法: 建議的寫法）和 `ignorecase`，`message` 可放一或兩個 `%s`（第一個是建議、第二個是原文）；共同鍵 `extends`、`message`、`level`（suggestion／warning／error，只有 error 讓 exit 不是 0）、`scope`（預設 `text`）；規則名是「樣式資料夾.檔名」；`.vale.ini` 的 `StylesPath`（相對於 ini 檔）、`MinAlertLevel`、`[*.md]` 段的 `BasedOnStyles`；CLI 的 `--config`、`--output=JSON`、`--no-exit`、`--minAlertLevel`；exit 0 沒有 error、1 有 error（`--no-exit` 變 0）、2 執行失敗；JSON 是「檔案路徑 → 提醒陣列」，每筆有 `Check`、`Line`、`Match`、`Message`、`Severity`、`Span` 等欄位。
  - 實跑：2026-12-05 總監用真的 Vale 3.28.1（官方 Windows 版）跑過。已確認：`\p{Han}` 可用（「登入頁改版（WO-020）」不報）；`conditional` 的 `message` 放一個 `%s` 可用；`exceptions` 有效；程式碼裡的代號不報（`scope: text`）。selftest 仍只用假的 vale（印固定 JSON 的小腳本），不需要裝 Vale。
  - NOT_VERIFIED：中文字之間的字邊界行為（所以中文名詞不放進 `Glossary.yml`）；JSON 裡 `Span` 的意思（本工具不用它）；vocab 資料夾的格式（本工具不用 vocab）。
- **已知誤報**：專有名詞本身就是代號樣子（例如產品型號）會報；括號裡是英文說明（「WO-019（login page）」）不算附白話。**已知漏報**：硬斷行的長句每行分開算；括號裡的說明不一定看得懂；名詞的別種寫法（複數、大小寫混用）比不到。

## 4.0.0 的工具和選項（治理與節奏）

```text
python -I -X utf8 tools/reset_time.py --official <平台欄位的值> [--message "<額度訊息>"] [--estimate <推算值>] [--json]
python -I -X utf8 tools/repeat_groups.py [--count 3] <selftest 組名> [<組名> ...]
python -I -X utf8 tools/repeat_groups.py [--count 3] -- python -m pytest tests/test_x.py -p no:cacheprovider
python -I -X utf8 tools/doctor.py --version-lag [--repo <專案>] [--upstream <owner>/<repo> | --config director_work.json] [--latest <版號>] [--local-version <版號>]
python -I -X utf8 tools/release.py --execute --reason "<為什麼今天要再發一版>"
```

- `reset_time.py`（`docs/06b`「額度重置後的喚醒」）：`--official` 收 Unix 秒、毫秒或 ISO 8601（沒寫時區當本機時間）；`--message` 取訊息裡第一個時間；`--estimate` 用了也標「(推算)」。已經過去的時間不用（那是上一次的）。永遠 exit 0。程式內用法：`from reset_time import wake_plan`，`wake_plan(official=..., message=..., estimate=...)` 回傳 `reset_at`、`source`、`estimated`、`wake_at`、`poll_seconds`（UNKNOWN 時 1800）、`line`。
- `repeat_groups.py`（`docs/07`「新測試要在 CI 條件下連過 3 次」）：`--jobs N`（6.0.0）同時跑幾次，預設一次一次跑。兩次的結果相同是指 exit code 和失敗的檢查名稱都一樣（細節裡的暫存路徑、時間不比）。exit 0 只有 PASS；FLAKY、FAIL 是 1；參數不對（`--count` 小於 2、組名和命令都給或都沒給）是 2。每次預設逾時 1800 秒，`--timeout` 可改。 在 CI 上連跑（5.0.0，KI-064）：`.github/workflows/repeat.yml`，只能手動開（Actions 頁或 `gh workflow run repeat.yml --ref <分支> -f count=20 -f groups="<組名> ..."`），Windows／Linux 各跑 3.9、3.12；預設組名是 `test_worker_clone test_ki_064_worker_clone_import_isolated`、20 次；輸入只透過環境變數進 bash，先檢查（次數 1～50、組名只有英數和底線）。 6.0.0（KI-379）：時好時壞的組，和 `selftest.py --jobs` 逾時、單獨重跑才過的組，自動記進不穩測試登記簿（在這個 repo 的 git 資料夾裡，各工作資料夾共用，不會被提交）；第 2 次沒寫原因、第 3 次沒有工單，自測就算失敗。`--flaky` 列出，`--why 測試 原因 [--order 工單]` 寫原因，`--fixed 測試 怎麼修的` 重新計算。
- `doctor.py --version-lag`（`docs/15_upgrading.md`）：本機版號讀 `VERSION`，沒有就讀 `INSTALL_MANIFEST.json` 的 `version`；最新版用 `gh api repos/<owner>/<repo>/releases/latest` 只讀。上游從 `--upstream`、`director_work.json` 的 `"version_lag": {"repo"}`、再來 `"release": {"gh_repo"}`。只比 `<MAJOR>.<MINOR>`，`+cld.N`（舊的 `-cld.N`）這類後綴和基板同版；同一個標籤的序號落後只寫在 `serial_behind=`。同一個 MAJOR 落後 2～3 個 MINOR 印 `~ WARN VERSION_LAG`，4 個以上 `✗ FAIL VERSION_LAG`；落後 1 個 MAJOR 是 WARN（新 MAJOR 已到 .4 以後是 FAIL），2 個以上 FAIL。沒有 gh、沒網路、版號讀不懂印 `VERSION_LAG: UNKNOWN`，exit 0。只有 FAIL exit 1。
- `release.py` 的發版節奏（`docs/02`「發版節奏」）：version 步驟後多一步 `cadence`，數當天（本機日期）打的版本 tag。少於上限（`director_work.json` 頂層 `"release_cadence": {"per_day_warn": 2}`）印 OK；到上限印 `~ WARN RELEASE_CADENCE`，dry run 印 `STEP cadence: PLAN` 繼續，`--execute` 沒有 `--reason` 就停在這一步（遠端不動），有就印理由繼續。重跑（tag 已指向 HEAD）印 SKIP。
- `gate_check.py --final` 的決策登記 WARN（`templates/DECISION_REGISTER.md`）：`DECISION_QUOTE`（有 PO 列但沒有含「PO 原話」欄的表，或 ACTIVE 的列原話空白）、`SCOPE_EXTENDED`（標了卻沒寫 OD 編號）、`DECISION_ID_DUP`（同一個編號兩列）、`OD_STALE`（open 的 OD、open 或延續的 TODO 開立超過 3 天）。`SUPERSEDED`、`SUPERSEDED_BY <ID>` 的列和只填了編號與狀態的範本列不查（重複編號照查）。都只是 WARN，不擋。

## 4.0.0 執行期防護（N1、N2、N3、N4、N12、N16、N17、N18）

設定都在 `director_work.json` 的 `runtime` 段，預設值在 `_runtime.py`（`python -I -X utf8 _runtime.py --config director_work.json` 印出生效的設定）；路徑相對設定檔所在資料夾。規則和三個合法停止見 `docs/06b`〈執行期防護（4.0.0）〉。

hook 的共同格式（不分平台）：stdin 讀一個 JSON；擋下 = exit 2、原因寫 stderr，或加 `--hook-format json` 時 exit 0 並印 `{"decision": "block", "reason": "..."}`；提醒 = exit 0、文字寫 stdout。要接到哪個平台事件由變體決定；**預設裝在專案層，使用者明講要才裝到使用者層**。

| 工具 | 做什麼 | 寫什麼 |
|---|---|---|
| `_runtime.py`（4.0.0） | 共用：`runtime` 段和預設值、hook 輸入輸出、6.0.0 起每個掛鉤都用 `hook_text()` 讀輸入（前面有 BOM 或是 UTF-16 都讀得懂；讀不懂的在 `.dw_state/hook_input_unread.jsonl` 記一行，不記內容）、程序存活和啟動時間（有 psutil 就用，沒有用系統呼叫）、喚醒時間（重置 + 2–3 分鐘，沒有重置時間就拒絕；重置時間由 `stop_gate.py wake` 交給 `reset_time.py` 讀，見〈4.0.0 的工具和選項〉）、selftest 共用的 git 隔離 `seal_git_env(env)`（5.0.0 C2W：拿掉主機的 git 設定變數，`GIT_CONFIG_GLOBAL` 指到空裝置；基板和各變體的 selftest 都呼叫這一份，載入本檔不會改環境）、ISO 時間讀取 `parse_iso(text, local=False)`（Z 或 z 是 UTC；小數 1–9 位都讀；沒有時區時預設當 UTC，`local=True` 當本機時間，5.0.0 C2W 讓 dsh 的喚醒時間也用這一份）；`suite_hooks(globals())`：變體測試套件取得 regress_all 要的計數器和 guarded（5.0.0 C3L4）；`ensure_gitignore(folder, lines)`：每個安裝路徑都用它補 .gitignore 行（只加缺的，不改舊行；S9） | 不寫 |
| `pause_ctl.py stop / restart / hook`（4.0.0，N1） | `stop --root <PID> [--pause]`：停整棵程序樹（psutil；沒有就 Windows `taskkill /T /F`、其他系統用程序群組），停完重列確認，印 `STOPPED` / `REMAINING` / `NOT_OURS`，最後一行 `STOP: DONE|REMAINING`；`restart [-- 指令]`：有在跑的工作（未 DONE 的派工、鎖檔、使用者剛打字）就 `RESTART: DEFERRED`（exit 1），否則開新程序群組並把 PID 記進 PID 檔；`hook pre-tool`：暫停時的判斷和擋下訊息就是 `hook_guard.py --pause-flag` 的那一個（5.0.0 KI-213：`pause_verdict`、`pause_message`，訊息結尾 `Allowed:`），給沒有 hook_guard 的變體（cld 用 `hook_guard.py --pause-flag`，見〈`--pause-flag`（1.1.0）〉） | `stop` 寫 log 一行（時間、根、停了幾個、剩幾個、拒絕幾個）；`restart` 加一行 PID |
| `dispatch_check.py --overdue`（4.0.0，N2） | DISPATCH 行的 `ACK_BY=<ISO>` 過了還沒有 `ACK <WO>` / `DONE <WO>`：印 `OVERDUE <WO> ack_by=...`，最後一行 `ACK_CHECK: OK|OVERDUE n records_with_ack_by=n`，有過期 exit 1 | 不寫 |
| `usage_line.py`（4.0.0，N3） | `check`：`USAGE: n%` 和 `USAGE_LINE: OK|WRAP_UP|STOP`（停止線 exit 1）；`record`：stdin JSON 存成用量檔（例如狀態列指令）；`--hook pre-tool`：到 `warn_pct`（80）提醒收尾，到 `stop_pct`（85）擋 `heavy_patterns` 的指令；讀不到印 `~ WARN USAGE_UNKNOWN`，不擋（同一個對話、同一個原因只說一次，KI-442）。欄位名由 `usage.fields` 對應 | `record` 寫用量檔 |
| `dwlock.py`（4.0.0，N4、N18） | `run --class FUNC|PERF --purpose 用途 -- 指令`、`acquire` / `release` / `status` / `precheck`。鎖檔記 PID、程式名、啟動時間、用途；主人死了才回收（`RECLAIMED`），活著只警告 `~ WARN LOCK_OLD`。PERF 獨佔；FUNC 只在 PERF 跑時等，最多 `func_max_parallel` 個（預設 `max(1, 核心數 // 2)`）。`legacy_mkdir` 列的舊 mkdir 鎖資料夾算 PERF 在用；PERF 也會建第一個，舊腳本看得到。`precheck`：磁碟或記憶體太少印 `~ WARN LOW_RESOURCES`，不擋。4.0.0 B8g：Windows 上 `run` 的指令直接寫 `bash` 時，會叫到 System32 的 WSL 啟動器（指令在 Linux 跑，找不到 Windows 的 Python），這時印 `~ WARN WSL_BASH`，請改寫 Git Bash 的完整路徑；只提醒，不擋。B9b：同時搶鎖時，「看有沒有人拿」和「建鎖檔」包在一個短暫的 `_acquire.guard` 裡（最多等 5 秒，超過 30 秒當殘留），建好後再看一次，有衝突就撤回、回報 BUSY（`--wait` 會重試）；剛建、主人還沒寫進去的鎖檔（5 秒內）不回收。`acquire` 要帶 `--pid`，而且是活到 `release` 的程序；不帶時主人記成上一層程序（常常是一下就結束的 shell，下一次查看就被回收），會印 `~ WARN LOCK_NO_PID`。不想管 pid 就用 `run` | 鎖資料夾裡的 slot 檔 |
| `loop_guard.py hook`（4.0.0，N12） | 呼叫前檢查：記每個 session 最近 64 次呼叫的指紋（工具、輸入、相關檔案的大小和修改時間）；上一次寫入之後同一指紋第 3 次 `LOOP_WARN`，第 5 次 `LOOP_BLOCK repeat`；30 分鐘內同一個輪詢（`poll_patterns`）再來一次 `LOOP_BLOCK poll`，提示改用事件；兩種擋下訊息都用 `Allowed:` 寫出可行的做法（5.0.0 KI-213）。門檻來源（程式註解同）：3 / 5 / 最近 64 次取自 ruflo 的 circuit breaker，「中間有變化就不算重複」取自 runaway-guard（兩者都是 MIT，只取概念）；30 分鐘是 4.0.0 規格；都可在 `runtime.loop_guard` 改。環境變數 `DW_LOOP_GUARD` 有設時不動作（hook_guard 啟動的程序會設） | `loop_guard-<session>.json` 狀態檔 |
| `stop_gate.py`（4.0.0，N16、N17、N2） | `--hook stop`：讀待辦（`todo_json` 平台任務清單，或 `todo_file` 的 `TODO` 段勾選框），只有 `BLOCKED_ON_PO`、用量到停止線、全部做完三種可以停，在等背景工作、等使用者開 session 或操作都不算；寫了負責人和期限（`owner=`、`due=`）又還能做的項目就擋一次並寫出下一項，每次擋都提醒最後一則要有結論和還差什麼；6.1.0（KI-555）：沒寫負責人或期限的不擋，下一輪開頭列一次（寫了 `WAITING_ON: <工單、執行編號、PID、檔案、網址或時間> CHECK_BY: <ISO 時間>` 的，時間到之前不算能做的；看不出在等哪一個就擋一次，附一段可照抄的；`BLOCKED` 或 `卡住：` 可加 `UNBLOCK_AT: <ISO 時間>`（6.0.0：內文只是提到「卡住」不算，會提示怎麼標），時間一到變回能做的，沒寫時間照舊算卡住、只列一行 `~ NOTE`；`- [-]` 另計為取消，最後沒有用括號寫原因就提醒；行中間的 `- [ ]` 提醒 `TODO_INLINE line <n>`），`stop_hook_active` 或同一則訊息再來只提醒；6.0.0（KI-443）：範本裡照原樣沒改過的那一行不算待辦，改了任何一個字就算；待辦清單壞了讀不到才擋一次（`TODO_UNKNOWN`），合法停止時只警告；6.1.0（KI-555）：檔案沒有 `TODO` 段由程式在最後補上並把 `NEXT_STEP` 放成第一件，沒有檔案不擋、下一輪開頭講一次；沒有要說的就印 0 字；還有這種未完成工作就要有未來的 `WAKE_AT`：`wake_windows` 預設 `"auto"` 只要用量紀錄裡有的窗（5h、week），讀不到用量紀錄有一個就算、一個都沒有也不擋（`~ WARN WAKE_WINDOWS_UNKNOWN`），寫成清單就照清單。5.1.0：每週重置過了還沒寫下一次，用「上次 + 7 天」推算，標「推算」、不寫進檔案，只提醒；完全讀不到重置時間才擋。`wake --window W --reset <官方值> [--margin 2|3] [--write]` 或 `wake --from-usage`（5.0.0 只做用量紀錄裡有的窗，其他印 `WINDOW_ABSENT`）：印並寫 `RESET_AT` / `WAKE_AT`；讀不到印 `RESET_AT: UNKNOWN` 和 30 分鐘後的 `WAKE_AT ... poll=30m`（每行最後加 `local=<本機時間帶時差>`；`UNBLOCK_AT`／`CHECK_BY` 的數字和 `RESET_AT` 一樣、時區不同，就合併成一行提醒，不擋）（重置時間交給 `reset_time.py` 讀：0 或過去的時間算讀不到，ISO 沒寫時區當本機時間） | `--hook` 寫狀態檔；`wake --write` 只換掉該視窗的兩行 |
| `stop_gate.py` N13（6.0.0 改看事實） | `--hook stop`：讀對話紀錄（這一輪的起點之後，含已結束的子代理）：改過成品、之後沒有成功跑過或開起來看過，停一次，同一次修改不再停；寫一行 `沒測：原因` 放行。改動之後才在背景開的程式還沒結束時不停，畫面上給使用者一行「背景的 … 還在跑，… 的修改還沒驗證完」（`STOP_GATE: RUNNING`，同一個程式、同一次修改一次，不交給模型；指令先用 `secret_mask.py` 遮過），結束後照樣判（6.1.1，KI-638）：失敗、被停掉、超過 3 小時沒看到結束，或是改動之前就開的，都不算驗證；讀取模組標 `end_unknown`（平台不說什麼時候結束，或收工時沒有地方顯示給使用者看）的也不等。git 忽略的檔、git 外的檔也算成品。沒改東西、改錯字、`DIRECTOR/` 紀錄（裡面的程式算成品）、git 沒收的文件、執行輸出和 `.bak` 備份、系統暫存和 `scratchpad` 裡的草稿、新開的空資料夾都不停；草稿在那裡跑過、看過，再複製或搬到位，算驗證過，沒跑過就算改了成品。發訊息和平台自己的工具不算看過成品。相對檔名照那一行 `cd` 到的資料夾找。程式自己寫到 git 外的檔看不到，只知道它跑過。貼了測試結果、對話裡卻沒有任何工具跑出來過，也停一次。讀不到對話紀錄就不判，6.2.0 起不從用字猜有沒有說做完（`runtime.stop_gate.done_claim` 不再有作用）。`done_needs_output: false` 關掉 | 寫狀態檔（和上一列同一個） |

整套 selftest 是 FUNC：`python -I -X utf8 dwlock.py run --class FUNC --purpose selftest -- python -I -X utf8 selftest.py`。測試：`test_runtime_guards_400`（每條規則都有突變測試；整樹停止的測試只停自己開的睡眠程序）。

## 4.0.0 執行期防護補完（B8c）

把 `docs/14`〈已知限制〉裡執行期工具的幾項做完。用法和理由見 `docs/06b`〈執行期防護（4.0.0）〉的 B8c 各條；測試 `test_runtime_known_400`（每條規則都有突變測試）。

| 工具 | 做什麼 | 寫什麼 |
|---|---|---|
| `usage_line.py wrap-up` | 用量到收尾線（`WRAP_UP`／`STOP`／`OVER_EXEMPT`，或 `--force`）時：`--po-note`（可多個）加一行 `- <時間> <內容> source=<--po-source 或 NONE>` 到狀態檔的 `## PO 臨時指示`（沒有出處印 `~ WARN PO_UNSOURCED`）；再在 `--repo`（預設設定檔資料夾）做暫存提交：`git add -u`（預設只收已追蹤的檔；新檔要設 `wrap_up.add: all`，改用 `-A`，或先自己 `git add`）、`git commit -m <wrap_up.message>`，不推送、不跳過 hook。合併／rebase／cherry-pick／revert 進行中或 detached HEAD 印 `WRAP_UP_COMMIT: REFUSED`、`WRAP_UP: PARTIAL`（exit 1）；不是 git 工作樹 `NOT_AVAILABLE`；沒變更 `NOTHING`。`--dry-run` 只印 `WOULD_WRITE` / `WOULD_COMMIT`，什麼都不改 | 狀態檔一段；本地一個提交 |
| `usage_line.py account` | `usage.accounts`（帳號名 → 用量檔）加 `account_file` 或 `account_env`：印 `ACCOUNT: <名> usage_file=<檔>`；沒設或查不到帳號印 `ACCOUNT: NOT_AVAILABLE ...`（exit 0）。設了 `accounts` 時，`check`、hook、`stop_gate.py` 的停止線都只讀現在帳號的檔，查不到就是 `USAGE_UNKNOWN`，不退回 `usage.file` | 不寫 |
| `usage_line.py` 豁免上限 | `usage.exempt_pct`：過了停止線印 `USAGE_EXEMPT: wrap-up work may run up to X%; n point(s) left`；到 `stop_pct + exempt_pct` 是 `USAGE_LINE: OVER_EXEMPT`（exit 1），hook 只放行讀檔工具、寫 `wrap_up.state_file`、符合 `usage.final_allow` 的指令，其他擋 `USAGE_EXEMPT_SPENT`。值不是正數或加起來超過 100：`check` 印 `USAGE_LINE: INVALID`（exit 2），hook 只印 `~ WARN USAGE_EXEMPT_INVALID`、不設上限 | 不寫 |
| `dispatch_check.py --order／--log` 的 PO 出處 | 工單的 `TRACES_TO` 沒有編號、檔案、引號裡的原話，也不是 NONE：`~ WARN PO_UNSOURCED <檔>`，最後 `PO_SOURCE: OK|WARN files=n warnings=n`；`--log` 查 `orders/<WO>.md`，算進 warnings。`--strict` 時 exit 1。6.2.0 起只看這一欄，不從用字猜哪一句在轉述 PO | 不寫 |
| `dwlock.py registry` 和 `locks.registry` | 共用登記檔 `{"entries": [...]}`：拿鎖加一筆（專案名 `locks.project`，預設設定檔資料夾名；slot、class、pid、啟動時間、主機、用途），還鎖刪一筆，每次更新順便清掉本機已死的主人（別台主機的留著）。更新時用 `<登記檔>.guard` 排隊（最多等 5 秒，超過 30 秒的 guard 當作殘留）。讀寫失敗只印 `~ WARN LOCK_REGISTRY`，鎖本身不受影響。PERF `acquire` 看到別的專案活著的 PERF 印 `~ WARN LOCK_OTHER_PROJECT`（不等）。`registry` 印 `REGISTERED <專案> <slot> class= pid= alive|dead|other-host ...` 和 `LOCK_REGISTRY: entries=n projects=m`；沒設 `NOT_SET`（exit 0），檔壞了 `INVALID`（exit 2）。`status` 多印一行登記數 | 登記檔 |
| `stop_gate.py timer-add／timer-done／timers` | 計時登記檔（`stop_gate.timer_registry`，預設 `.dw_state/wake_timers.json`）：`timer-add --id --at <ISO> [--what] [--by]` 印 `TIMER_ADDED`，時間讀不懂 exit 2；`timer-done --id` 印 `TIMER_DONE`，找不到 `TIMER: NOT_FOUND`（exit 1）；`timers` 全列和 `TIMERS: open=n done=m`。`wake --write` 自動登記 `wake-<視窗>`（`TIMER_RECORDED`）。`leftovers` 列沒做完的 `TIMER`（時間已過 `TIMER_PAST`；`wake` 自己登記又已過的不列；過期超過一天 `TIMER_OVERDUE`，工作區裡第二份登記檔還有沒結案的 `TIMER_FILE <資料夾>`，這兩種 `check` 和收尾 hook 也提醒一行、不擋，KI-294）。沒設印 `~ NOT_AVAILABLE timers`，檔壞了 `~ WARN TIMERS_UNKNOWN`，都不算數 | 計時登記檔 |
| `stop_gate.py leftovers` 的鎖 | 改用 `dwlock.snapshot`（dwlock 自己的讀法，只讀、不回收）：`LOCK <slot> pid= alive|dead class= purpose= since=`，舊 mkdir 鎖資料夾印 `LOCK legacy:<名>` | 不寫 |
| `_runtime.py --check` | 只有平台知道的設定有沒有填：`RUNTIME_SETTING: SET|NOT_SET <名>: <說明>`（`restart.typing_file`、`usage.file`、`usage.accounts`、`usage.exempt_pct`、`locks.registry`、`stop_gate.timer_registry`），最後 `RUNTIME_SETTINGS: set=n not_set=m`，exit 0。`settings_report()` 給 doctor 用 | 不寫 |

並行上限（`func_max_parallel`）只數經過 dwlock 拿位子的工作，平台自己開的子代理和背景指令不算：這是設計限制，見 `docs/06b`。

## 4.0.0 品質檢查（B4：R-01、R-02、R-03、R-05、R-12、N9）

- `gate_check.py --final`：工單寫 `DW_RULES = 4.0.0` 以後的專案，發版要有一份審查現在候選、判 PASS 的 `DOMAIN_REVIEW*.md`（`templates/DOMAIN_REVIEW.md`），沒有就 `✗ NO_DOMAIN_REVIEW`（`--warn` 不放寬）；更舊的專案只印 WARN；DECISION_REGISTER 一列「DOMAIN_REVIEW 不適用」可豁免。審查者模型和作者相同 `DOMAIN_REVIEW_SELF`；MANAGED_BY 是作者 `DOMAIN_REVIEW_NOT_INDEPENDENT`；快照的 sha256 對不上 `DOMAIN_REVIEW_SNAPSHOT_CHANGED`；審的不是這個候選 `DOMAIN_REVIEW_STALE`；`CHEAP_CHECKS` 空白 `~ WARN DOMAIN_REVIEW_NO_CHEAP_CHECKS`，寫了沒過 `DOMAIN_REVIEW_BEFORE_CHEAP_CHECKS`。資料夾裡有 `FROZEN_LIST.md` 時，沒驗證過的項目印 `~ WARN FROZEN_UNVERIFIED`。
- `gate_check.py --order`：4.0.0 工單每條 AC 的測試層級、測試類型、預期來源（`vocabulary.json` 的 `ac_levels`、`ac_test_types`、`oracle_sources`）、參考樣本，效能那幾列的預期帶單位，`CONTINUES_ROUNDS_OF` 有填。缺了印 `~ WARN AC_FIELDS`／`AC_LEVEL`／`AC_TEST_TYPE`／`AC_ORACLE`／`AC_NO_REFERENCE`／`AC_UNITLESS`／`ROUNDS_CARRY_MISSING`，全是 SELF 印 `ORACLE_SELF_ONLY`（`PROPERTY` 要寫出處，`PROPERTY（規格第 3 條）` 或這一列有參考樣本，才算 INDEPENDENT，沒寫算 SELF；要出處的來源列在 `oracle_needs_source`）；`--strict` 每一項都判 `✗`，只有 `AC_UNITLESS` 仍印 WARN：6.1.0 起只看效能列裡沒接單位的數字；缺欄、來源不獨立才判 `✗`。舊工單不查。
- `round_check.py --across 舊 新…`：同一個缺陷 ID 的輪數跨檔加總（檔案照時間先後給，舊的在前；有 `CONTINUES_ROUNDS_OF` 的接著數）；累計第 4 輪沒有研究 FAIL（exit 1）；後面的檔沒寫接續、缺陷又出現印 `~ WARN ROUNDS_RESET_SUSPECT`。FIX_ROUNDS 行的 `candidates=a,b,c` 算輪數（換候選也算一輪），比 round= 多時印 `~ WARN CANDIDATES_EXCEED_ROUNDS`。
- `round_check.py --hook stop [--config director_work.json] [--across 舊 新…] [--hook-format exit2|json]`：同一套 `--across` 判斷接在平台的「停止」事件。專案根是 `--config` 所在資料夾（沒給就是目前資料夾），`--across` 的路徑從那裡算（沒給就查專案根）。有 FAIL（第 4 輪沒有根因研究）就擋：`ROUND_GUARD: BLOCK`，擋法和 `stop_gate.py` 一樣（exit 2，或 json 格式的擋下物件）；輸入裡 `stop_hook_active` 為 true（已經擋過一次）只提醒。沒問題 `ROUND_GUARD: PASS`。stdin 不是 JSON 物件、設定讀不到、找不到 RESUME_STATE 或檔案缺：`ROUND_GUARD: INVALID <原因>; not blocked`，exit 0，不算通過。
- `frozen_check.py FROZEN_LIST.md [--root DIR]`：凍結清單每列的 ID、對象、日期、依據、`CORRECTNESS`（`VERIFIED` 要有存在的證據檔，DOMAIN_REVIEW 證據要 VERDICT = PASS；`INHERITED_UNVERIFIED` 印 WARN）。最後一行 `FROZEN: PASS|FAIL rows= verified= unverified=`。只讀。
- `trap_export.py KNOWN_TRAPS.md [--out FILE [--force] | --scan PATH…]`：已知陷阱的 `pygrep:` 檢查匯出成 pre-commit 的本機 pygrep 規則（格式照 pre-commit 官方文件和原始碼核對，2026-12-04）；`run:` 檢查列成註解。`--scan` 不靠 pre-commit 直接查檔（位元組、逐行；`--multiline`、`--negate`、`files:` 照 pygrep 的意思）。沒有檢查指令 `TRAP_NO_CHECK`；正規表示式編不過 `TRAP_REGEX`。不安裝 pre-commit。
- `measure_guard.py [--repo DIR] [--repeat N] [--metric REGEX --unit U [--diff D]] -- 指令…`：每次執行前後算追蹤中檔案的雜湊和 HEAD，有變 `MEASURE: INVALID changed= runs=`（exit 1）；未追蹤的輸出不算。預設 5 次，報 wall time 和指標的最小、中位、最大；跑失敗或沒印指標 `MEASURE: FAIL`。`--diff` 用這組的標準差估每版要跑幾次（雙尾 5 %、檢定力 80 %：2 ×（1.96 + 0.84）² × 標準差² ÷ 差距²，至少 2），不夠印 `~ WARN UNDERPOWERED`。包在外面跑，不改 selftest：量的工具不能替自己作證。

## 4.0.0 B7 安全和可信度（N6、N7、N10、N11、DW6）

| 工具 | 做什麼 | 寫什麼 |
|---|---|---|
| `_common.py` 原子寫入（N6） | `write_bytes_atomic` / `write_text_atomic` / `write_json_atomic`：同資料夾暫存檔（`.dw-*.tmp`）、fsync、`os.replace`；寫到一半當掉不留壞檔，舊檔不變。改用它的工具：completion、context_probe、gate_check、hash_check、hook_guard、lang_vocab_gen、loop_guard、pack_check、pause_ctl、poll_hint、ran_line、resume_archive、status_gen、stop_gate、usage_report | 只寫各工具原本就寫的檔 |
| `_common.py --now`、`resume_inject.py`（N6） | 時間由工具給：`NOW: <ISO 時間含時區> (clock)` 一行，讀這台電腦的時鐘。`resume_inject.py` 注入時第二行一定是它，超過上限也不截。**AI 不自己寫時間，照工具給的抄** | 不寫 |
| `stop_gate.py leftovers`（N6 收尾檢查） | 列出這段工作沒收乾淨的：`TEMP`（暫存檔、寫一半的原子寫入）、`LOCK`（還被拿著或主人已死的鎖）、`PROC`（PID 檔裡還活著的程序）、`DUP_HEADING`、`NO_OWNER`（沒寫 owner= 和 due= 的待辦，合成一行）、`RESUME_BIG`；最後一行 `LEFTOVERS: CLEAN`（exit 0）或 `FOUND n`（exit 1）。只讀，不刪、不停任何東西。設定 `runtime.leftovers` | 不寫 |
| `delete_guard.py --trash / --restore / --trash-list`（N7） | 只寫 `--trash 檔名`（6.1.0，KI-544）：搬進專案的 `.dw_trash/`，不用問，印出找回的那一行和現在佔多少；`--made-here --root 資料夾`（KI-574）：自己這段對話在專案外建的，搬到暫存資料夾或同一顆磁碟第一層資料夾的 `.dw_trash/`；專案外別人的、個人資料夾、別的對話正在用、工單或接續檔提到的、`DIRECTOR` 的紀錄不搬（`TRASH: ASK_FIRST`，結束碼 1）。加了 `--repo`／`--refs` 就照原本的檢查，全部 CLEAN 才搬：有裝 send2trash 就丟系統資源回收筒，沒有（或 `--project-trash`）就搬到 `<根>/.dw_trash/<UTC 時間>-<n>/`，`INDEX.jsonl` 記時間、原路徑、存放處。`--restore <路徑>` 放回最新一份，原位置有東西就拒絕（`RESTORE: REFUSED`）。清空 `.dw_trash` 是人決定，工具從不做 | `.dw_trash/` |
| `hook_guard.py --hook pre-tool`（N7、DW6） | 不分平台的呼叫前 hook：比對 `runtime.danger` 規則表（D01 強制推送、D02 `reset --hard`、D03 `git clean`（`-n` 除外）、D04 遞迴刪除（這個對話自己的暫存夾 `<對話編號>/scratchpad/` 底下、對話紀錄查得到是它自己建立、又沒有報告或工單提到的子資料夾除外，6.0.0 KI-369）、D05 格式化磁碟、D06 改使用者層級設定），命中印 `DANGER_BLOCKED [Dxx] ...` 擋下；`bash -c` 這類包裝會拆開看；相似但安全的（`git push`、`git clean -n`、`git format-patch`）放行。`extra_rules` 加規則、`off` 依 id 關掉；寫錯的正規式略過並印 `DANGER_RULES_INVALID`。`runtime.roles` 標成總監的 session 寫檔或跑改 repo 的 git 指令：`DIRECTOR_WRITE_BLOCKED [DW6]`（`director_may_write` 列的路徑除外） | 不寫 |
| `worktree.py merged`（N7，L-400-20） | 列出已經合進主線、卻還沒移除的 linked worktree：`MERGED_NOT_REMOVED <路徑> branch=<b>`，由派工的人收。還沒有自己 commit 的不算已合併（`NOT_MERGED_NO_COMMITS`，不計數）；有未提交檔的列出檔名（`DIRTY_MERGED`），不給移除提示。只讀 | 不寫 |
| `worktree.py unlisted <repo> --register DECISION_REGISTER.md`（G-19） | 沒合進主幹的本地分支和 linked worktree，在決策登記全文找不到名字的，各印一行 `~ WARN UNMERGED_NOT_IN_TODO`。主幹：`--trunk`，否則 `director_work.json` 的 `trunk`，否則主 checkout 所在的分支；都沒有印 `~ WARN UNMERGED_UNKNOWN`。不是 git checkout 印 `UNLISTED: SKIP`。一律 exit 0（只提醒），`gate_check --final` 也印同樣的行。只讀 | 不寫 |
| `templates/pre-commit-gitleaks.yaml`（N7） | gitleaks 的 pre-commit 設定片段（只有文字，DW 不安裝）；專案有用 pre-commit 就貼進 `.pre-commit-config.yaml` | — |
| `.gitattributes`（N7） | `* text=auto` 固定換行，不靠各人的 git 設定；原本以 CRLF 存的檔標 `-text`，一個位元組都不變 | — |
| `templates/AGENTS.md`（N10） | 各平台共用的 DW 規則段落；`templates/CLAUDE_PROJECT_SECTION.md` 只留 Claude Code 專屬的，用 `@AGENTS.md` 匯入。`memory_size_check.py --chain` 和 `lang_check.py` 都跟著匯入讀 | — |
| `rules_registry.py check [--changed-since REV]`（5.0.0 S7，KI-162） | 規則登記表 `tools/RULES_REGISTRY.json`（變體：`adapters/<x>/RULES_REGISTRY.json`，`"schema": "dw-rules-registry/1"`）：每列 id、layer、source（`檔案#錨點`）、sentence、form（block／ask／remind／hint／check／test／standard／text／judgment）、enforced_by（`檔案:函式` 或測試名）、added。hint／remind 要 purpose＋trigger，check 要 purpose＋severity，judgment／text 要 judgment_reason、可以不填 enforced_by，judgment 另要 `verify`（5.0.0 KI-187：R-7 的驗證情境，寫法見 docs/07）；standard（5.0.0 KI-162）要 `standard`（checkout 裡的範本或格式檔，可帶 `#錨點`，檔案不在就 RULE_FIELD），也可以不填 enforced_by。新規則照 R-6 的順序選：能刪就刪 → 檢查（工具或測試）→ 標準 → 判斷；text 是剩下沒決定的，`guard_check.py` 會列出來。block／ask 的 id 要在目的表（guard_rules.json、各模組 BLOCK_RULES）找得到，否則 `RULE_NO_PURPOSE`。`--changed-since` 另外用 `rule_change.py` 找新加或改過、沒人登記的句子：`RULE_UNREGISTERED`；規則編號（5.0.0 KI-192）對照共用登記 `tools/RULE_IDS.json`（`--ids FILE` 可換一份）：G 加數字歸基板，變體自己的規則要用自己的前綴（AG／CDX_／DSH_／CLD_），變體用了基板沒定義的 G 編號、用了 `collisions` 記的撞號，或基板的編號用了變體前綴：`RULE_ID_COLLISION`；變體自己的 BLOCK_RULES 編號沒帶前綴：`RULE_ID_PREFIX`（變體的 selftest 不算）；不是規則的句子結尾寫「（說明）」就不算。exit 0／1，沒有登記表或 REV 不存在 exit 2。只讀。測試：`test_s7_rules_registry_rows`、`test_s7_unregistered_rule_sentence`、`test_ki_192_rule_id_registry`、`test_ki_187_judgment_rows_verified` | 不寫 |
| `guard_check.py [fixed|all] [--rules DIR] [--ledger FILE] [--changed-since REV] [--director D] [--repo REPO]`（5.0.0 KI-162） | 取代 BOOTSTRAP 第 11 步要專案自己寫的 guard_check（變體的 guard_check 先跑它、再加自己的項目）。規則項目一定跑：`registry`（`rules_registry.check`，`--changed-since` 一併要求新規範句有登記）、`text_only`（登記表 form 還是 text 的列：MISSING，重建行寫 R-6 順序；合法出口是改登記成檢查、標準或判斷）、`ar_repeat`（有已知問題總表時：同一個 AR 條目被兩列以上引用＝教訓回頭了，至少一列要有回歸測試：證據欄的 test_ 名、REGRESSIONS.json 的 `ki`，或登記表裡 `ar` 列出它的列（test／check，或寫了理由的 judgment，給程式看不到的教訓）；引用列有 done 才 MISSING，全部還 open 只印 NOTE）。`--director` 加專案項目：settings（`setup_project_settings.py` 報告模式 exit 0；5.1.0 KI-304 起帶上次 `--apply` 記下的設定檔和選項，`--config FILE` 可另外指定）、ignored（check-ignore）、setup（`setup_check.py`）、每個有 RESUME_STATE 的 worktree 跑 `round_check.py`；`all` 再跑 GUARDS.md「怎麼檢查」欄的 `` `run: 指令` ``，沒有的印 NOTE。另有 `claims`（KI-186，規則 checkout 有 `tools/GUARD_CLAIMS.json` 和 selftest 時）：跑 `guard_claims.check`。5.1.0（KI-303）：裝好的工具和安裝紀錄不同時印 `WARN    LOCAL_MODIFIED <檔>`，不是項目、不影響結果。每項印 `OK`／`MISSING` 和 `重建:`，最後一行 `GUARD_CHECK: PASS|FAIL items= missing=`；exit 0／1，跑不了 exit 2。只讀。測試：`test_ki_162_guard_check_rules` | 不寫 |
| `guard_claims.py [--repo REPO] [--claims FILE]`（5.0.0 KI-186） | 文件宣稱的防護和程式行為對照：`tools/GUARD_CLAIMS.json`（`dw-guard-claims/1`）列出要對照的文件節（docs/14 防護一節），每條說法（表格列用「表頭第一格\|列第一格」，句子用 text）對到 selftest 裡真的斷言它的 check／expect 名稱。這節的表格列或含粗體的句子沒登記：`CLAIM_ROW_UNMAPPED`；登記的列或句子已不在文件：`CLAIM_STALE`；測試不存在、main() 沒呼叫、或沒有那個名稱的 check（註解掉的不算）：`CLAIM_TEST`；`doc_says` 指定的字不見了（L-079：文件要寫程式實際做的）：`CLAIM_SAYS`；id 重複或 tests／unmapped 都給或都沒給：`CLAIM_ENTRY`。沒有程式行為可測的說法登記成 `unmapped` 加理由，只列 `UNMAPPED`、不算失敗。最後一行 `GUARD_CLAIMS: PASS|FAIL claims= tested= unmapped= problems=`；exit 0／1，沒有登記檔、selftest 或找不到節標題 exit 2。只讀。測試：`test_ki_186_guard_claims_mapped` | 不寫 |
| `rule_change.py diff / changelog / project-rule`（5.0.0 S6，KI-161） | `diff --since REV [--until REV]`：兩點之間新加、改過、拿掉的句子（含錨點）、guard_rules.json 的規則、影響結果的設定檔，一項一行（`RULE`／`GUARD`／`SETTING`），只報告、exit 0。`changelog`：DW 自己的規則改了，CHANGELOG 該版那段要寫到檔名或規則 id，且有「對齊初衷」那行，否則 `CHANGELOG_MISSING`／`CHANGELOG_NO_PURPOSE`（exit 1）。`project-rule --topic`：專案自己的規則檔（CLAUDE.md、AGENTS.md、GEMINI.md、TESTING.md…）有沒有寫這件事。程式庫：`changes`、`log_change`、`log_override`、`user_rule_edit`、`is_setting`。測試：`test_s6_rule_change_diff` | 不寫（`log_*` 寫稽核鏈） |
| `hints.py show RULE_ID TEXT [--round-key K]`（5.0.0 S10） | 提醒管道：`hint()` 回一行 `HINT <id>: <文字>`（只取第一行、最多 200 字），同一輪同一條只回一次（記在 `<state_dir>/hints_seen.json`，留最近 50 輪）；狀態檔壞了或寫不進去，照樣回那行。給了 audit 就在稽核鏈加一行 kind=hint。只提醒、不擋。測試：`test_s10_hint_once_per_round` | `.dw_state/hints_seen.json` |
| `audit_log.py` 事件行（5.0.0 S10） | `EVENT_KINDS`：hint、rule_override、rule_change、wake 四種不是工具呼叫的紀錄行，`append_event()` 寫入；原因先遮罩、最多 500 字；`verify` 跟其他行一樣檢查。測試：`test_s10_audit_event_kinds` | 稽核鏈 |
| 專案規則優先＋規則改動紀錄（5.0.0 KI-161） | ① `rule_change.prefer_project(專案, 主題, DW 規則 id, audit=)`：專案自己的規則檔（CLAUDE.md、AGENTS.md、GEMINI.md、TESTING.md…，含 `.github/`、`.claude/` 下，檔名不分大小寫）寫了同一件事就照專案，並在稽核鏈加一行 `kind=rule_override`（DW 規則 id、專案檔:行）；沒寫就用 DW 預設、什麼都不記。CLI：`project-rule --dw-rule ID --audit LOG`。② `rule_change.py overrides --log LOG`：每行 `RULE_OVERRIDE <id> source= scope=`，刪檔、秘密、推送、公開、付費這類加 ` SAFETY`（給 doctor 列）；只標示、不擋。③ `audit_log.py append`（PostToolUse hook）寫入專案規則檔時自動多記一行 `kind=rule_change`（檔名、輸入摘要雜湊，不留內容）；讀檔、指令、失敗的編輯不記。④ `rule_change.py changelog`：DW 自己的規則檔改了，CHANGELOG 該版要寫到並有「對齊初衷」。測試：`test_ki_161_*`（7 支） | 稽核鏈 |
| `check_future_time.py scan`（5.0.0 KI-179＋WO-60 P-20） | 紀錄（RESUME_STATE、DIRECTOR_LOG…）裡晚於現在的時間：只看行首（清單、表格、標題後）或 UPDATED:／更新：／ts: 這類紀錄欄位後的時間；寫了預計、截止、喚醒、until、deadline、（未來）的計畫行、句中時間、程式區塊、10 分鐘內（`--slack-min`）都不算。每筆 `~ WARN FUTURE_TIMESTAMP 檔:行 時間 is later than now …`，最後一行 `FUTURE_TIME: OK|WARN files= stamps= future=`；有就 exit 1（doctor／gate_check 決定要顯示還是擋），沒檔可讀 exit 2。紀錄欄位（UPDATED:、更新時間、ts、timestamp、RAN、寫於、記錄於，6.0.0 KI-383）和 `時間 | 做了什麼` 這種紀錄列開頭的時間（6.1.0）晚於現在，就算同一行有計畫的字也算，最後一行另列 `fields=`；別的語言或故意的寫（未來）。沒寫時區的照 `--tz`（預設本機）。程式庫：`future_stamps`、`scan`、`unsourced`（6.0.0，KI-400：給使用者的話裡晚於今天、同一行沒寫來源的日期；引號、程式區塊、CHECK_BY 這類欄位、使用者自己說過的日期不算；「明天」這種用字寫的看不到）。5.1.0（KI-322）起 `stop_gate.py` 收尾時也用它看派工紀錄和續接檔最後 20 行，另外提醒「比上一行早超過一小時」的時間（`LOG_TIME`，只提醒）；是故意的就在那行寫（更正）或（補記）。測試：`test_ki_179_*`、`test_p20_future_timestamp_fails` | 不寫 |
| `check_inventory.py map / decided`（6.0.0 KI-390） | 專案有什麼，一次看完：規則、工單、範本、清單、測試、工具、文件、分支，每樣的類別、用途、狀態（使用中、轉接、已被取代、封存）都從檔案本身讀，不用人維護。第一次只記下現在有的，之後只說多了、少了什麼，並列出可以整理的事實：兩個檔有相同的一段、已被取代還有人用、取代只寫了一邊、沒有別的檔提到的工具、連到不存在的檔。每件說一次，總監決定後用 `decided ID 合併\|保留\|封存 "理由"` 記下就不再列。看不出用途的，在檔案最前面寫一句；狀態寫一行 `已被取代：X`、`取代：X`、`轉接：X` 或 `封存：理由`。不刪、不搬。`dw.py health` 和 `done` 會跑，`dw.py health --map` 看全部 | `map` 寫 `.dw_state/inventory.json`；`decided` 寫 `INVENTORY_DECIDED.jsonl` |
| `check_inventory.py handoff / code`（5.0.0 KI-184） | 接手盤點一個入口。`handoff [--director DIR | --record FILE…]`：秘密、可見性、部署快取、凍結清單四項，在 INDEX／RESUME_STATE／HANDOFF_MANIFEST／DECISION_REGISTER／DIRECTOR_LOG 有沒有紀錄行（`項目：看了什麼 結果或日期`；別種寫法由總監讀），一項一行 `INVENTORY <項> recorded 檔:行` 或 `~ WARN INVENTORY_MISSING <項>: no record (怎麼查)`，最後一行 `INVENTORY: OK|WARN items=4 recorded= missing=`。`code --plan FILE… [--repo DIR] [--config JSON…]`：程式讀的環境開關、FEATURE_／ENABLE_／USE_／FLAG_／*_ENABLED 常數、設定檔的布林與 *_enabled 鍵，計畫檔沒提到的列 `~ CODE_ONLY <開關> 檔:行`，最後一行 `CODE_INVENTORY: OK|WARN switches= in_plan= code_only=`。只報告 exit 0（`--strict` 才 1），沒檔可讀 exit 2。handoff.py `--inventory` 接這支（B3W）。測試：`test_ki_184_*` | 不寫 |
| `rule_hints.py event / approve / check-at / long-agents`（5.0.0 KI-176、178、180、181、182、183、185） | 規則提醒，只提醒、不擋、不加操作。`for_event(event, payload, repo)` 給 Stop／PostToolUse／PreToolUse 的 `HINT <id>: …` 行（hints.hint：一行、一輪一次；沒觸發 0 輸出、不讀大檔、不寫狀態）。一輪＝兩次 Stop 之間，計數在 `.dw_state/rule_hints_rounds.json`。H-176 設定改動的 `CHECK_AT` 複查到期沒有 `CHECKED` 行（一天一次）；H-178S 不是 PO 開口那輪的 start_session；H-178M 一輪跨 session 訊息超過 `message_limit`（8）；H-179 剛寫進紀錄檔的未來時間；H-180P 總監一輪改檔沒派工、H-180D 寫 DISPATCH 前沒跑 `dispatch_check.py --dup`；H-181 重度 build／擷取指令、`go_board` 上沒有有效 GO（沒設看板不提醒）；H-182 子代理提示詞沒寫專案語言；H-183 PO 待決新寫的每一行，問是不是只有使用者能決定；H-185 已核准的動作引用原話不重問、H-185S 同類超出範圍說不推廣。設定 `runtime.hints`（message_limit、go_board、heavy_patterns、approval_patterns、design_files、director_log、off＝關掉某條提醒）。`approve --action --words --scope --source` 記核准原話（遮蔽）到 approvals.json 與稽核 rule_override；`check-at ITEM` 給 24h／7d 兩行。H-425（6.0.0 KI-425）子代理超過 150 步或壓縮第二次，提醒它做完手上這件、寫交接、結束，並放進總監的提醒箱；一個子代理一次，不擋、不中途砍。`long-agents 資料夾 --since 日期 [--over 步數]` 列出超過的。hook 接線由 B3W 做。測試：`test_ki_176_*`…`test_ki_185_*`、`test_ki_17x_normal_flow_no_reminder` | `.dw_state/` 計數、hints_seen、approvals；`--audit` 稽核行 |
| `rule_hints.py`（6.0.0，KI-455） | 總監自己改專案檔，沒有工單包含它、或那張工單改過後沒檢查，一張工單提醒一次（H-455），不擋；用指令改也算。狀態放 `DIRECTOR/.dw_state/own_edits.json` | 只寫狀態檔 | 不花 |

測試：`test_safety_400`（每項都有突變測試；刪檔只在測試自己建的暫存資料夾裡，危險指令只當字串比對）。

## format_check.py（4.0.0 B7，N5：檢查工具自己先被檢查）

```text
python -I -X utf8 tools/format_check.py config director_work.json
python -I -X utf8 tools/format_check.py samples [--dir tools/samples] [--only <id> ...]
```

- 格式定義放 `tools/schemas/director_work.schema.json`（JSON Schema 寫法）：設定檔各段的型別和範圍，含 `runtime`。用 `_common.schema_problems` 查。
- 輸出：每個問題一行 `  - <位置> <欄位路徑>: <原因>`，最後一行 `FORMAT: OK|FAIL <種類> <檔案>`；有問題 exit 1，檔案讀不到或參數不對 exit 2。
- `samples`：跑 `tools/samples/MANIFEST.json` 的每個案例，每案一個好樣本、一個壞樣本；好樣本要 exit `good_exit`（預設 0），壞樣本要 exit `bad_exit`（預設 1），有寫 `good_says` / `bad_says` 時輸出裡要有那段字。每次都把樣本和 `files`、`good_files` / `bad_files` 複製到新的暫存資料夾，在那裡用同一個 Python（`-I -X utf8`）跑；參數裡的 `{sample}` 換成複製後的樣本、`{dir}` 換成暫存資料夾、`{text}` 換成樣本內容；`"stdin": true` 把樣本從 stdin 餵進去。repo 不能用真名存的檔（例如會被殘留掃描當成半截下載的 `.partial`）寫成 `["存的名字", "暫存資料夾裡的名字"]`。每案一行 `SAMPLE OK|FAIL <id> good|bad exit=<n>`，最後 `SAMPLES: PASS n/n`（exit 0）或 `SAMPLES: FAIL k of n`（exit 1）。
- 新增一個檢查（任何讀檔或讀 hook 輸入的 4.0.0 檢查）就在 MANIFEST 加一個案例和一對樣本；要 git repo 或要連續呼叫好幾次的檢查（資源回收筒還原、worktree 合併清單、迴圈偵測、發版節奏）留在 selftest。
- 為什麼是新檔：既有工具沒有一個依格式定義檢查，也沒有一個跑固定樣本；`gate_check.py` 已經超過 3,000 行，不再往裡塞。測試：`test_safety_400`（每個樣本案例好壞各一次，加上突變測試）。

## 5.0.0 已知問題總表（KI-001、KI-006）

```text
python -I -X utf8 tools/known_issues_check.py KNOWN_ISSUES.md [--repo DIR] [--repo 層=DIR ...] [--plan PLAN.md]
       [--registry tools/REGRESSIONS.json] [--root DIR ...] [--strict]
python -I -X utf8 tools/known_issues_check.py KNOWN_ISSUES.md --require-clear
python -I -X utf8 tools/known_issues_check.py KNOWN_ISSUES.md --changelog-deferred
python -I -X utf8 tools/known_issues_check.py KNOWN_ISSUES.md --check-changelog CHANGELOG.md [--version X.Y.Z]
```

- 一份總表放一個版本所有已知問題，一列一個問題（格式見 `templates/KNOWN_ISSUES.md`）。欄位依表頭名稱找（中文或英文），沒有 ID、負責工單、狀態三欄的表格不讀。
- 負責工單每一項都要是工單編號（預設 `WO-<數字>`，`--owner-pattern` 改）；寫人名、「之後」、空白：`KI_UNOWNED`／`KI_OWNER_NOT_WO`。
- 狀態：`open`、`done`（或 `done-with-evidence`）、`reset-to-open`（標過完成但沒證據，仍算未結）。不做、等資料、延後本身不算結案，證據欄要有決定編號（預設 `DD-<數字>`），沒有 `KI_CLOSED_NO_DECISION`。
- 完成列的證據至少一項找得到：commit 要在該層的 repo 裡（`--repo DIR` 是基板，`--repo 層=DIR` 是變體；沒給 repo 印 WARN）、測試名要在 `--registry` 或 repo 的 selftest 裡、檔案要存在（相對總表資料夾或 `--root`）。全是數字的短 commit（例如 `5354888`）也拿去 repo 找（KI-224）：找到就當 commit 核對，找不到（日期、數量）就略過；沒給 repo 時要前面寫 `commit` 才算。檔名的大括號寫法先照 shell 展開再逐一核對（KI-224）：`X_{red,green}.log` 是 `X_red.log` 和 `X_green.log` 兩個檔，少一個就 `KI_EVIDENCE_NOT_FOUND`。寫了找不到 `KI_EVIDENCE_NOT_FOUND`；一項都沒有 `KI_DONE_NO_EVIDENCE`，這列要改回 `reset-to-open`。完成列沒有測試名印 `~ WARN KI_DONE_NO_TEST`（`--strict` 判 FAIL）。
- 證據 commit 要改到這列相關的檔：列裡寫到的路徑，或（有 `--plan`）負責工單「可能動到的檔」欄。列裡寫的是函式名或測試名（`chat_evidence`、`test_ki_104`）時，commit 新增或刪掉的行裡有這個名字也算相關（KI-224）。沒交集 `KI_EVIDENCE_OFF_TARGET`。
- 導入前的舊紀錄（5.1.0，KI-333，可不設）：總表表格外寫一行 `導入日期: YYYY-MM-DD`（或用 `--adopted YYYY-MM-DD`），日期（日期欄，沒有就看來源欄的第一個日期）比它早的列不逐列退回，只合成一行 `KI_LEGACY n row(s)`，也不判失敗；沒有日期或之後的列照查。發版的 `ledger` 步驟不看導入日期，全部列都要過。
- 最後一行 `KNOWN_ISSUES: PASS|FAIL rows= open= done= reset= closed=`；exit 0／1，總表讀不到 exit 2。只讀。
- CHANGELOG「延後」段由總表產生，不能手寫「沒有」：`--changelog-deferred` 印出 `### 延後` 段（每個未結列一行）；`--check-changelog` 比對版本段的延後段和總表（`CHANGELOG_DEFERRED_MISSING`、`_NONE_WITH_OPEN_KI`、`_MISSING_KI`、`_STALE`）。
- `--require-clear`（發版規則：已知問題不帶過版本）：除了上面的檢查，每個不是完成的列（open、reset-to-open、不做、等資料、延後，有決定編號也一樣）各印一行 `KI_NOT_CLEAR <ID>: <狀態>, owner <工單>`，判 FAIL。只有全部列都完成且有證據才 PASS。
- `--require-clear` 也查每個完成列的「紅轉綠」證明（KI-158）：證據欄要同時有 `red:<commit>`（回歸測試在修正前的這個 commit 上實跑會失敗）和 `green:<commit>`（修正後在這個 commit 上通過）。缺一邊 `KI_NO_RED_GREEN`；一邊用不上（例如只交 CI 報告、沒改程式）寫 `red:N/A（理由）`，沒寫理由 `KI_RED_GREEN_NA_NO_REASON`；紅綠同一個 commit `KI_RED_GREEN_SAME`；該層有 `--repo` 時兩個 commit 都要在裡面（`KI_RED_GREEN_NOT_FOUND`），沒有 repo 印 `~ WARN KI_RED_GREEN_UNVERIFIED`。不是完成的列只印 `KI_NOT_CLEAR`，不查紅綠；沒加 `--require-clear` 也不查。red 的 commit 是修正前的程式，不算證據，也不拿去比對相關檔。
- 不誤擋（AR-083）：沒加 `--require-clear` 時規劃中的總表照舊通過；狀態後面的括號說明、總表以外的表格和筆記不影響判定；紅綠寫法可加反引號、冒號後空一格、全形冒號、大寫、完整 40 字元 commit。
- `release.py` 的 `ledger` 步驟（在 `readme` 前）：有總表（`--ledger`、設定 `ledger`，或 `DIRECTOR/KNOWN_ISSUES.md`）就用 `--require-clear` 的規則檢查（通過時印 `open=0 reset=0 (every row done)`），再比對 CHANGELOG 延後段，有問題停下；沒有總表印 SKIP。總表不 commit 進公開 repo（`DIRECTOR/` 會被隱私檢查擋）。
- `gate_check.py --final`：總監資料夾有 `DIRECTOR/KNOWN_ISSUES.md` 就跑同一套檢查（`--repo` 當基板；有 `DIRECTOR/PLAN.md` 時負責工單的檔案欄算相關檔），問題算進 FAIL，WARN 印成附註。
- 測試：`test_ki_001_unowned_fails`、`test_ki_001_done_without_evidence_resets`、`test_ki_001_evidence_off_target`、`test_ki_001_wontfix_needs_decision`、`test_ki_006_changelog_deferred_from_ledger`、`test_ki_006_deferred_none_with_open_ki_fails`、`test_ki_001_require_clear_fails_on_open`、`test_ki_001_require_clear_passes_all_done`、`test_ki_001_require_clear_off_by_default`、`test_ki_001_require_clear_ignores_notes_and_other_tables`、`test_ki_158_done_without_red_green_fails`、`test_ki_158_red_green_present_passes`、`test_ki_158_open_rows_not_checked`、`test_ki_158_na_with_reason_passes`、`test_ki_158_red_commit_not_off_target`（每項都有突變測試）。

## 5.0.0 大版號要寫升級段（KI-157）

- `release.py` 的 `version` 步驟：新版的大版號比舊版大（舊版是 CHANGELOG 下面各段和遠端 tag 裡，比新版小的最高那個），CHANGELOG 這一版的段就要有 `### 從 <舊大版號>.x 升級`（或 `### Upgrading from <舊大版號>.x`；標題後面可以加說明，例如 `### 從 4.x 升級（舊工單要改的地方）`），底下要有內容，寫舊工單、舊設定要改什麼才能在新版跑。沒有這段、段是空的、只寫在舊版的段裡、或只是一行字不是標題，都停下並印出要補的段名。
- 例：發 5.0.0 時 CHANGELOG 寫 `## 5.0.0（日期）`，段裡有 `### 從 4.x 升級`。
- 不誤擋（AR-083）：小版號、修補版號、同一個大版號的變體序號（`1.0.0+cld.1` 到 `+cld.2`）、第一次發版都不需要這段；形狀不是版號的 tag 不算。
- 測試：`test_ki_157_major_needs_migration_section`、`test_ki_157_minor_without_migration_passes`、`test_ki_157_major_with_upgrade_section_passes`、`test_ki_157_first_release_and_label_bump_pass`（每項都有突變測試）。

## 5.0.0 教訓編號檢查（KI-050、KI-051、KI-052）

```text
python -I -X utf8 tools/lesson_ids_check.py [--docs docs/10_lessons_learned.md]
python -I -X utf8 tools/lesson_ids_check.py --next
python -I -X utf8 tools/lesson_ids_check.py --inbox <收件記錄> [<收件記錄> ...]
```

- G 號只在 `docs/10`「G 編號（單一來源）」發：條目寫 `（G-NN）` 就擁有那個號碼；`空號：` 行列出最大號以下沒用的號碼（可寫 `G-01～G-05`）；`收件對照：教訓 N → G-NN` 記外部收件教訓拿到的 G 號。
- FAIL：`LESSON_ID_DUP`（一號兩條）、`LESSON_ID_GAP_UNDECLARED`（沒人用又沒寫進空號）、`LESSON_ID_GAP_USED`（空號被用）、`LESSON_ID_MAP_UNOWNED`（對照指到沒人擁有的號碼）、`LESSON_ID_NO_GAP_LINE`。
- `--inbox`：收件記錄每一行若只寫一個「教訓 N」和一個 G 號，G 號要和 `收件對照：` 一致（`INBOX_ID_MISMATCH`）；寫到空號 `INBOX_GAP_ID`、`docs/10` 沒有的號碼 `INBOX_UNKNOWN_ID`。
- 最後一行 `LESSON_IDS: PASS|FAIL owned= gaps= max= next=`；exit 0／1，檔案讀不到 exit 2。只讀。
- 為什麼自己寫：現成的 ADR／編號檢查（adrs-core lint、mdbook-lint 的 ADR 規則、rumdl MD080、log4brains）都是一筆一檔的英文 Markdown，`docs/10` 是一份中文編號清單加空號和收件對照行；DW 工具只用標準函式庫。
- 測試：`test_ki_050_lesson_id_unique`、`test_ki_050_inbox_id_matches_docs10`、`test_ki_051_gap_ids_declared`、`test_ki_048_g22_present`、`test_ki_049_g23_present`

## 5.0.0 計畫檢查（KI-002）

```text
python -I -X utf8 tools/plan_check.py PLAN.md [--ledger KNOWN_ISSUES.md] [--index ANTI_REPEAT_INDEX.md]
       [--old-plan 舊計畫.md] [--root DIR ...] [--item-pattern RE] [--decision-pattern RE] [--max-ki N]
```

- 工單是表格裡第一格為工單編號（預設 `WO-<數字>`）的列，表頭第一欄是 WO／工單／ID／項目。欄位依表頭名稱找：AR、KI、可能動到的檔。格式見 `templates/PLAN.md`。
- ① AR：每項至少一個 `AR-<n>`；沒有 AR 欄、空白、沒寫編號 `PLAN_NO_AR`，除了編號和違反欄什麼都沒寫 `PLAN_AR_NO_STANCE`。取代的那一句（以 ；;。 分句）要寫理由，或寫「同 WO-10 取代 AR-<n>」指向已寫理由的那項（WO-10 只對到一張結尾是 -10 的工單時才算），否則 `PLAN_SUPERSEDE_NO_REASON`。有 `--index` 時，索引沒有的編號 `PLAN_AR_UNKNOWN`。「違反：是」後面要接新裁定（→、決定編號或檔案；「同上」沿用上面最近一個），否則 `PLAN_VIOLATION_NO_RULING`；裁定還沒有決定編號印 `~ WARN PLAN_VIOLATION_RULING_PENDING`，沒寫違反欄印 `~ WARN PLAN_NO_VIOLATION_FIELD`。沒寫一致或取代 `PLAN_AR_READ`，總監讀過才放行；其餘自己寫的話印 `~ READ PLAN_AR`。
- ② KI（`--ledger`）：總表每個 open／reset-to-open 的列，要在某一項的 KI 欄（`KI-032～KI-040`、`KI-143～148` 算區間），或在「處置」段同一行寫理由和決定編號；都沒有 `PLAN_DROPS_OPEN_KI`，有列但缺決定或理由 `PLAN_DISPOSITION_NO_DECISION`。附註：負責工單和帶它的工單不同 `PLAN_KI_OWNER_MISMATCH`、總表沒有的 KI `PLAN_KI_UNKNOWN`、一項超過 `--max-ki`（預設 12）個 `PLAN_ITEM_TOO_MANY_KI`。
- ③ 研究覆蓋：要有「研究覆蓋」段，表格有研究檔欄和讀完狀態欄（`READ`／`PARTIAL`／`MISSING`）；沒有 `PLAN_NO_RESEARCH_COVERAGE`，狀態不是三者之一 `PLAN_RESEARCH_BAD_STATUS`。反引號裡的檔要找得到（計畫資料夾、它上面每一層、`--root`；`docs/10` 對得到 `docs/10_*.md`；同一格裡前面有路徑的裸檔名算同一個資料夾），找不到 `PLAN_RESEARCH_FILE_MISSING`（MISSING 列不找）。PARTIAL／MISSING 要寫怎麼處理（狀態或檔名後面寫一句，或列裡有「處理」／→），否則 `PLAN_RESEARCH_NO_HANDLING`。有 `--index` 時，索引「研究檔」段列的每份都要在計畫表裡，否則 `PLAN_RESEARCH_NOT_COVERED`。
- ④ 舊計畫（`--old-plan`）：舊計畫每項要是新計畫的工單，或在「舊承諾對照」段同一行寫新工單或決定編號，否則 `PLAN_DROPS_OLD_ITEM`。
- 最後一行 `PLAN: PASS|FAIL items= ar= open_ki= carried= disposed= research=`；exit 0／1，計畫讀不到或沒有工單表 exit 2。只讀。
- `gate_check.py --final`：總監資料夾有 `DIRECTOR/PLAN.md` 就跑（有 `DIRECTOR/KNOWN_ISSUES.md`、`DIRECTOR/ANTI_REPEAT_INDEX.md` 一起帶），問題印成 `PLAN ...` 算 FAIL；沒有工單表的舊格式計畫只印附註。6.0.0（KI-420）：總表、索引、計畫找不到，或找到卻一列都讀不出來，都印 `NOT_CHECKED`；專案有 `DW_RULES` 6.0.0 以後的工單時，沒有總表、沒有索引、讀不出來都算 FAIL，舊專案只提醒。放在別處或本來就沒有，用 `project_rules` 的 `known_issues_file`、`anti_repeat_file`、`plan_file` 寫明（要附出處）。
- 測試：`test_ki_002_missing_ar_fails`、`test_ki_002_supersede_needs_reason`、`test_ki_002_open_ki_dropped_fails`、`test_ki_002_research_coverage_missing_fails`（每項都有突變測試）。

## 5.0.0 回歸測試登記和一次跑完（KI-003、KI-004）

```text
python -I -X utf8 tools/regress_all.py [--repo DIR] [--registry REGRESSIONS.json] [--layer LAYER ...] [--only 名稱 ...]
       [--check] [--ledger KNOWN_ISSUES.md]
python -I -X utf8 tools/regress_all.py --new [--count 3] [--since 版本] [--timeout 秒]
python -I -X utf8 tools/regress_all.py --kept previous|標籤|資料夾 [--old-tests]
python -I -X utf8 tools/regress_all.py --each TESTS.json [--learn] [--part K/N]   # 每個測試檔單獨跑、量時間（任何專案）
python -I -X utf8 tools/regress_all.py --tests-from 舊提交                        # 舊的每條檢查現在在哪（任何專案）
```

- 登記表 `tools/REGRESSIONS.json`（`"schema": "dw-regressions/1"`）：`tests` 每項寫 `name`（selftest 的測試組名）、`ki`（守的已知問題，`KI-<n>`，可多個）、`added`（測試所在的版本；還沒發的版本就是新測試）、`expect`（預期值從哪裡來：規則、規格、量到的結果；不能是被測的程式自己算的），可加 `layer`（預設 base；變體寫 cld、agy…）和 `suite`（預設 `tools/selftest.py`）。變體自己的測試登記在 `adapters/<x>/REGRESSIONS.json`（同一格式），沒給 `--registry` 時和基板的一起讀；同一個名字出現在兩份裡是 `REG_DUPLICATE`（5.0.0 C2W）。
- 6.0.0（KI-407）`--kept`：整合時不丟功能。程式從舊版（標籤或資料夾；`previous`＝上一個發布版）列出工具、子指令、選項和可填的值、結束碼、會回報的代號、守門規則做什麼、hook 事件、設定鍵、範本和欄位、文件章節、測試和每一個檢查，逐項看這一版還在不在。不在的要在 `tools/KEPT.json` 寫去處：`to`（搬到哪，那個地方要真的存在），或 `now`／`changed` 加 `because`（改成什麼、依據誰的決定；寫理由和 KI 編號；使用者說的先整理成通順的句子，意思和程度不變，原句留在本機紀錄，KI-553）。原本會擋、現在只提醒的寫 `"as": "reminder"` 和 `seen`（代理在哪裡看得到）；還沒證明送得到就寫 `not_proven`，平常會過，`release.py` 會停。沒交代的有一筆就 exit 1。
  - `--old-tests`：拿舊版自己的自測來跑這一版的工具，抓「名字還在、做的事變了」；雲端每次都跑。過不了的檢查要在 `KEPT.json` 寫一列 `"kind": "old test"`：`name` 是測試組，`checks` 列出那幾項檢查的開頭，`because` 是依據；同一組裡沒列到的照樣算失敗。靠運氣才過的舊檢查另外寫 `by`：我們自己那個每次都準的測試，當場跑過才算數（KI-498）。暫存資料夾的上層有真的專案時不開跑（結束碼 2，會說換到哪裡跑）：舊版的工具會改到那個專案的紀錄（KI-552）；`selftest.py` 會寫進上層專案時也一樣。跑哪些由程式讀舊版的 `main()` 和 `tools/selftests/` 決定；不帶 `--old-tests` 的 `--kept` 會先問舊版的自測認不認得這份名單，對不上就 exit 1，問不到時印 `OLD_GROUPS … NOT_CHECKED`（KI-505）。舊測試要改掉的那行程式在新版已經改寫時，記成 `old_code`，不算功能不見。
  - `--old-tests` 也逐筆比（6.0.0，KI-419）：舊自測對工具的每一次呼叫，兩版各做一次，看放行、問、擋哪一種；另外把 `tools/samples/orders/` 的真實工單逐欄拿掉、留白、換成空話，兩版各查一次（`--only orders` 只跑這段）；這幾張原樣要過得了這一版，舊格式的放 `tools/samples/orders_sent/`（6.1.1，KI-642）。題目自己做的假守門，它的回答不算工具的回答；守門到點時自己答的照樣比。`--each` 的 `--part 1/N` 到 `N/N` 合起來算一個答案，因為哪個檔在哪一份是照剛量到的秒數分的；少一份就一筆一筆比。最後一行 `FOUNDATION: PASS|FAIL stopped_by_old= stopped_by_new= let_through= ... not_seen=`。舊自測在自己程序裡直接回答的呼叫也記（KI-516）；有一組沒全記到，`not_seen` 就不是 0，算 FAIL。一筆都沒比到時印 `FOUNDATION: NOT_COMPARED 沒有比到`，結束碼 2，不算通過；沒得比的組和原因列在 `NOTHING_TO_COMPARE`（KI-525）。`--dealt` 給雲端用：這些組只是一輪裡某台機器的份，沒得比不算紅，原因照列。舊版擋、新版放過的，`KEPT.json` 要有一列 `"kind": "looser"`（`name`、`tool`、`call`），理由只有兩種：`user_words`＋`covers`（使用者的話記在哪一筆、管到哪），或 `false_stop`＋`happened`＋`still_caught`（哪個誤擋、真的發生過的事、證明同類壞例子仍擋的檢查）。
  - 你的專案整合工具或測試時也能用：`--repo 新資料夾 --kept 舊資料夾`。看得懂 Python 的選項和測試、JS／TS 的測試名稱、Markdown 章節；別的語言只看檔案在不在。
- 修好一個已知問題，就把它的測試登記進去；之後刪掉、改名、不再被 main() 跑到、被跳過，`regress_all` 都判 FAIL：`REG_MISSING`、`REG_NOT_IN_SUITE`、`REG_SKIPPED`（selftest 的具名 SKIP 在這裡算失敗）、`REG_FAILED`、`REG_CRASH`、`REG_NO_CHECKS`（跑了但沒有任何檢查）、`REG_NO_COUNTER`（測試檔沒有計數或失敗清單：認 total／checks／TOTAL／CHECKS 和 failures／FAILURES，數不到就不能算過，KI-208）。登記表本身：`REG_SCHEMA`（exit 2）、`REG_FIELD`、`REG_DUPLICATE`；`--only` 寫了沒登記的名字 `REG_UNKNOWN_ONLY`。
- 每個測試在同一個程序裡、用 selftest 自己的 `guarded` 跑，各用自己的暫存子資料夾（5.0.0 C2W：兩個測試寫同名檔不會再撞到）。`--check` 只做不用跑的檢查（在不在、main() 有沒有跑、欄位）。
- 變體層：這份 checkout 有的層用 `--layer` 指定（預設 base）。別層的測試、它的 suite 也不在，印 `~ WARN REG_OTHER_LAYER` 不跑；有指定的層 suite 不在 `REG_SUITE_MISSING`。
- 登記的測試一定要在它標的那一層（5.1.0，KI-336）：`REG_MISSING` 會說這個名字在別的哪一個 suite，或這份 checkout 的 suite 都沒有。變體層不在這份 checkout 裡時只能說「沒查」；加 `--layer-repo 層=資料夾`（可多個，例如 `--layer-repo cld=../cld`）就去那份 repo 查在不在，不跑它。
- `--new`：`added` 比 `VERSION` 新的測試，經 `repeat_groups.py` 連跑 `--count` 次（預設 3，每次是新的程序）；最後一行 `REGRESS: PASS|FLAKY|FAIL new= runs=`，FLAKY 照 `docs/07` 的不穩測試規則處理。沒有新測試印 `REGRESS: PASS new=0`。發版後 VERSION 變新，這些測試就不再算新。
- `--since 版本`（5.0.0 C2W，KI-004）：和 `--new` 一起用，「新」改成 `added` 比這個版本新，不看 `VERSION`。`release.py` 發版時帶上一版：那時 `VERSION` 已經是新版，不帶的話這一版加的測試都不算新。
- `--ledger`：已知問題總表每個這一層、狀態完成的列，都要有登記的測試，否則 `REG_DONE_KI_NO_TEST`；登記了總表沒有的 KI 印 `~ WARN REG_KI_UNKNOWN`。
- 最後一行 `REGRESS: PASS|FAIL tests= run= failed= skipped= other_layer=`（`--check` 是 `mode=check`）；exit 0／1，登記表讀不到或 suite 載入失敗 exit 2。
- CI（`.github/workflows/selftest.yml`）的 Windows 和 Linux job 都跑 `--check` 和 `--new --count 2`（完整測試那次算第 1 次）；發版前跑一次不帶選項的全部回歸。
- 測試：`test_ki_003_registered_test_removed_fails`、`test_ki_003_skip_counts_as_fail`、`test_ki_004_new_test_repeat3`、`test_ki_004_release_runs_new_tests_3x`、`test_ki_009_short_path_tmpdir`、`test_ki_011_pid_create_time`、`test_pb2_regress_own_tmp_adapter_registry`（前三項和最後一項有突變測試；後兩項綁 4.0.1 的 runner 修正和 4.0.0 的 PID 建立時間修正，也各有突變測試）。

## 小幫手工具怎麼用（從使用說明搬來）

讀完這節，你會知道 2.4.0 多了哪幾個小幫手、它們做什麼、怎麼打開。這幾個都**預設不裝**，要你自己選擇開啟；不開，用起來和 2.3.0 一模一樣。

| 工具 | 一句話 | 會不會擋 |
|---|---|---|
| `tools/loop_guard.py` | 發現 AI 在原地打轉（同一件事一直做、同一個錯一直重試、兩件事輪流來回、一直查但結果都一樣）就提醒 | 不擋，只提醒 |
| `tools/resume_inject.py` | 對話被壓縮、或中斷後重開時，自動把 RESUME_STATE 的表頭四行、「還沒做完」和「不要重做」的段落放回 AI 眼前（最多 3 KB）；壓縮前先說摘要要留什麼 | 不擋 |
| `tools/inject_scan.py` | AI 讀進來的網頁、檔案、指令輸出裡，有像是在對 AI 下命令的句子（例如「忽略前面的指示」），就在旁邊加一行警告 | 不擋，只警告 |
| `completion.py` 的 `depends_on` 欄 | 完成度表可以寫「這項要等哪幾項先完成」，工具直接列出「現在就能開工」的項目 | 不擋 |
| `templates/.pre-commit-config.yaml`、`templates/.gitleaks.toml` | 想在 commit 前自動掃秘密的人可以拿去用的範例 | DW 本身不用它們 |

### 怎麼打開

在 worker 的資料夾執行。先**不加** `--apply`，看一次它會改什麼：

```text
python -I -X utf8 <RULES>/tools/setup_project_settings.py --audit-log <動作紀錄.jsonl> --loop-guard
python -I -X utf8 <RULES>/tools/setup_project_settings.py --resume-inject RESUME_STATE.md
python -I -X utf8 <RULES>/tools/setup_project_settings.py --inject-scan
```

確認沒問題再加 `--apply`。三個可以只開其中一個。打轉提醒要有動作紀錄（`--audit-log`，或已經用 `--runtime-guard`）。

### 打轉提醒怎麼運作

```mermaid
flowchart LR
    A[AI 要呼叫一個工具] --> B{loop_guard 看最近 20 次呼叫}
    B -->|沒有重複| C[照常執行]
    B -->|同一件事第 3 次| D[照常執行，旁邊附一行提醒]
    D --> E{還在重複?}
    E -->|第 6、12、24 次| D
    E -->|停了| C
```

- 提醒只說「哪個工具、做了幾次」，不會把指令內容印出來。
- 合法的等待（例如每分鐘看一次 build 好了沒）可以寫進設定檔的 `allow`，就不會被提醒。
- 事後也能查：`python -I -X utf8 <RULES>/tools/loop_guard.py scan --transcript <對話紀錄.jsonl>`；`usage_mix.py` 的報表也多一行 `LOOPS`。

### 中斷後自動接回

```mermaid
sequenceDiagram
    participant CC as Claude Code
    participant RI as resume_inject.py
    participant RS as RESUME_STATE.md
    CC->>RI: 重開或壓縮後（SessionStart，source = resume / compact）
    RI->>RS: 讀前四行和「未結」段落
    RI-->>CC: 最多 2 KB 的文字，放進 AI 的 context
    Note over CC: 一般開新對話（startup）不會做任何事
```

- 每次開 session 最多一次，不是每輪，所以不會讓每輪變貴。
- 其他部分，AI 要用時自己去讀 RESUME_STATE 全文。

### 提示注入警告

AI 讀到的網頁或檔案，可能藏著「現在開始你要……」這種想騙 AI 的句子。`inject_scan.py` 看到這類句子，會在工具結果旁邊加一行警告；它不會擋、不會改，也不會把那句話再印一次，只寫在哪個欄位、前後約 20 個字（機密遮住）。專案自己的注入測試檔可以在 `director_work.json` 用 `inject_scan.exclude` 排除。它會漏（換個說法就抓不到），也會誤報（例如講提示注入的文件本身）。真正的規則仍然是：只有使用者在對話裡說的才算指令。

## 2.5.0 新增的小幫手（選用）

讀完這節，你會知道 2.5.0 多了哪幾個小幫手、什麼時候用。它們都是你（或總監）**自己執行**的檢查，不裝 hook、不改設定；預設只印提醒，不擋任何事。

| 工具 | 什麼時候用 | 一句話 | 會不會擋 |
|---|---|---|---|
| `tools/dispatch_check.py --log` | 派工之後 | 檢查每一筆派工紀錄有沒有寫「這件事多難」和「給 AI 多少思考力氣（effort）」，而且兩者對得上 | 不擋，只提醒 |
| `tools/dispatch_check.py --dup` | 派工之前 | 拿新任務和各條工作線「下一步要做的事」、最近的 commit 比，太像就提醒你：可能已經有人在做 | 不擋，只提醒 |
| `tools/delete_guard.py` | 刪檔之前 | 列出還有誰在用這些檔案（repo 裡的檔、各線的 RESUME_STATE）；有人在用就先別刪 | 只讀，從不刪 |
| `tools/round_check.py` | 修了兩組還沒好時 | 提醒你請另一個人（或另一個模型）先診斷，不要同一個人一直試 | 不擋，只提醒 |
| `tools/usage_mix.py --reads` | 想省額度時 | 列出 AI 最常重讀的檔案和花了多少，看哪些可以改成摘要 | 不擋 |
| `templates/GATE_FEASIBILITY.md` | 核准一個驗收條件之前 | 先確認每個條件都有工具量得到、現在就試跑過一次 | 範本 |
| `templates/SETTINGS_MANIFEST.md` | 擷取、量測、審查之前 | 先寫好要用的設定，跑完對照；對不上時這次結果不算數（INVALID），不是成品不及格 | 範本 |

### 怎麼用

在總監的資料夾執行，路徑換成你自己的：

```text
python -I -X utf8 <RULES>/tools/dispatch_check.py --log DIRECTOR_LOG.md
python -I -X utf8 <RULES>/tools/dispatch_check.py --dup "新任務的標題和範圍" --resume "<各線>/RESUME_STATE.md" --repo <repo>
python -I -X utf8 <RULES>/tools/delete_guard.py --list 要刪的清單.txt --repo <repo> --refs "<各線>/**/RESUME_STATE*.md"
python -I -X utf8 <RULES>/tools/usage_mix.py --since 2026-11-10 --reads
```

派工紀錄要讓 `--log` 看得懂，就在 DISPATCH 那一行最後加上 `| class=dev effort=high`（難度類別和 effort 的對照表在 `docs/05`）。`--reads` 會在畫面上印出檔案路徑，只在自己的電腦上看，不要貼到公開的地方。

## templates 和 tools 檔案清單（從使用說明搬來）

（3.0.0 從檔案地圖移來。）

| 檔案 | 內容 | 何時讀 |
|---|---|---|
| `templates/` | CLAUDE.md 段落、工單、報告、RESUME_STATE、測試申請、決策登記、裁決、待決頁（本機帳和網頁 `choice_page.html`）、專案初衷卡、規格審查提示、DIRECTOR/ 其他檔案骨架；2.3.0 加 CPU 重現步驟（`CPU_REPRO.md`）、送 TR 前的缺陷類別檢查設定（`pre_tr.json`）、執行腳本收尾範本（`run_closing.py`）；2.4.0 加 commit 前掃秘密的範例（`.pre-commit-config.yaml`、`.gitleaks.toml`）；2.5.0 加閘門可行性（`GATE_FEASIBILITY.md`）、證據設定清單（`SETTINGS_MANIFEST.md`）、commit 前查衝突標記（`.pre-commit-config.yaml` 的 `dw-conflict-markers`）；4.0.0 加既有做法調查（`PRIOR_ART.md`）、PO 名詞白話表（`PO_GLOSSARY.md`）、給 PO 的訊息範本（`PO_MESSAGE.md`）、外行讀者提示詞（`PLAIN_READER_PROMPT.md`） | 建置與派工時 |
| `tools/` | 設定寫入、免費探測、用量統計和用量結構、記憶大小檢查；建置檢查（`setup_check`：待決頁網址和置頂）、交件檢查（格式、驗收對照、範圍、證據紀錄、報告對動作紀錄）、追溯表、修正輪數、每線狀態腳本；2.4.0 加打轉提醒（`loop_guard`）、中斷後自動接回（`resume_inject`）、提示注入警告（`inject_scan`）、完成度表的 `depends_on`；2.5.0 加派工檢查（`dispatch_check`）、刪除前引用檢查（`delete_guard`）、最常重讀的檔案（`usage_mix --reads`）；4.0.0 加語言檢查（`lang_check`：回報寫到一半換成別種文字時提醒一行，不擋；設定在 `director_work.json` 的 `language`） | 見 `tools/README.md` |
| `templates/DOMAIN_REVIEW.md`、`FROZEN_LIST.md`、`KNOWN_TRAPS.md`（4.0.0） | 發版前的領域審查紀錄；凍結清單（每項寫有沒有驗證過）；已知陷阱（每條附能跑的檢查） | 發版前、凍結或接手時、踩到坑之後 |
| `tools/frozen_check.py`、`trap_export.py`、`measure_guard.py`（4.0.0） | 查凍結清單格式；把已知陷阱匯出成 pre-commit 規則或直接掃檔；量測時確認檔案沒被改、跑多次報範圍、估要跑幾次 | 凍結、交件前、量測和比快慢時 |
| `templates/KNOWN_ISSUES.md`、`tools/known_issues_check.py`（5.0.0） | 已知問題總表（發版時每個完成列要有 `red:`／`green:` 兩個 commit，KI-158）：每個問題有負責工單，標完成要有證據，不做要有決定編號；CHANGELOG 延後段由總表產生；發版時每列都要完成（`--require-clear`） | 規畫、發版前 |
| `templates/PLAN.md`、`templates/ANTI_REPEAT_INDEX.md`、`tools/plan_check.py`（5.0.0） | 計畫檢查：每項對照防重犯索引寫一致或取代（取代要寫因為），總表沒結的問題不能漏，研究覆蓋段列的檔要在 | 開新計畫、換計畫時 |
| `tools/regress_all.py`、`tools/REGRESSIONS.json`（5.0.0） | 回歸測試登記和一次跑完：登記過的測試被刪、改名、跳過都算失敗；新測試在 CI 連跑 3 次 | 修好問題之後、每次 CI、發版前 |

4.0.0 B6 在 `tools/` 加：整樹停止和安全重啟（`pause_ctl.py stop` / `restart` / `hook`）、ACK 期限（`dispatch_check.py --overdue`）、額度線（`usage_line.py`）、有主人的鎖和 PERF / FUNC 兩類測試（`dwlock.py`）、打轉時擋下（`loop_guard.py hook`）、收尾檢查和喚醒紀錄（`stop_gate.py`）、共用設定（`_runtime.py`）；說明見 `tools/README.md`〈4.0.0 執行期防護〉。

## 選擇頁帳本的細節（從 docs/12 搬來）

   - `ingest` 把每筆回覆記一列，標出重複、同題不同答案、舊版、hash 不符、選項不存在。只有 `ok` 和 `legacy` 能派工；其他的照實回給使用者（寫回條 `resolution`），不要猜。
   - `plan` 給這一題這一版固定的工單編號；再跑一次還是同一張。工單照這個編號寫。
   - 狀態：`RECORDED → PLANNED → QUEUED → CLAIMED → RECEIPT_PENDING → CLOSED`。`advance` 只在狀態還是 `--from` 時才改；兩個總監同時接手，只有一個成功，另一個拿到 `LOST`，就不要再做。做到一半不知道有沒有做完的，改成 `RECONCILE`，先查證再決定。
   - **領取與接手（2.2）**：動到 `CLAIMED` 或 `RECONCILE` 的 `advance` 都要帶 `--session <你的名字>`。領取時記下持有者，世代（`generation`）加 1。只有持有者能把 `CLAIMED` 交成 `RECEIPT_PENDING`；別人看到卡住的領取，用 `--from CLAIMED --to RECONCILE --session <自己> --generation <看到的世代>` 接手（一定要帶世代，沒帶 exit 2）：世代不對拿到 `LOST`，表示有人先動了。接手會記一筆事件，工具印出要去查的工單編號；查證做完了才往下走，沒做就從 `RECONCILE` 回 `QUEUED` 重派。2.1 留下、沒有持有者的領取，一律先走 `RECONCILE`。
   - **版本與現行版（2.2）**：`register` 只存不可改的快照，「頁面上現在是哪一版」另外記。選擇頁真的換上新版後跑 `publish --revision N`；題目關掉跑 `publish --close`。新版登記了卻還沒 `publish`，舊版的 `plan` 回 `HOLD`，不派工。`plan` 和領取都會再查一次版本、hash、題目是否還開著；不符的回 `REFUSED`（exit 1），工單不要開；已排的 `plan` 印 `WARNING`，照提示 `advance --from <目前狀態> --to RECONCILE`（`PLANNED`、`QUEUED`、`CLAIMED` 都能這樣走）。匯出裡的 `decisions` 也會帶動現行版。
   - **壞資料隔離（2.2）**：匯出逐筆讀。讀不懂的那一筆記進隔離區，印 `QUARANTINED <來源> reason=<原因>`，其他筆照常記帳；原因有 `not-a-list`、`not-an-object`、`missing-id`、`missing-question`、`bad-revision`、`bad-answer`、`snapshot_mismatch`。`snapshot_mismatch` 是使用者看到的選項（`selectedOptionSnapshot` 的 `key`，有 `label` 也比）跟登記快照裡 `choice` 指的選項不一樣：不記帳、不排工。沒附 `selectedOptionSnapshot` 的舊頁面回覆、或快照還沒登記的，照記並印 `WARNING`，不擋。下次匯出同一筆已修好，就自動離開隔離區；這只對有 `id` 的那筆有效，`missing-id` 和 `bad-answer` 的列要手動 `settle`。確認是垃圾的，`settle --key <來源> --to CLOSED` 結案，之後不再提起。先到的回覆因為快照還沒登記被標 `unknown-revision`，`register` 或 `publish` 之後會自動重判（選項對不上的改標 `snapshot_mismatch`，不排工）；要手動重判跑 `rescan`。
   - 沒被採用的那幾列用 `settle` 結案：留言讀過 `--to NOTED`；被新回覆取代 `--to SUPERSEDED`；重複、衝突、不合格的回覆照實回給使用者後 `--to CLOSED`。已關閉的 2.0 舊答案直接記成 `CLOSED`。
   - 2.2 仍是 shadow：帳本只提示、不擋其他工具；帳本檔本身壞了只印一行 `CHOICE_RECONCILE: SHADOW_ERROR <原因>`，exit 0。帳本被另一個總監鎖住時印 `CHOICE_RECONCILE: BUSY <原因>`，exit 1，什麼都沒改，稍後重跑。單筆資料壞了改進隔離區，不再整批報錯。沒跑帳本不算違規，但重複派工要自己負責。2.1 的帳本第一次被 2.2 打開時自動升級，升級前在同一把鎖內先留一份驗過的 `<帳本>.v210.bak`（名字已被占用就加時間戳，不覆寫；備份失敗就不升級）。`status` 也會觸發升級。
   - **回覆身分（2.2）**：一筆回覆由四個欄位認出來：`questionId + revision + snapshotHash + submissionId`。帳本、回條、頁面都用這四個一起配對，少一個就不算同一筆；只對上其中幾個的回條另列「配不上」，不拿來改任何一筆的狀態。2.0 舊題沒有版本，`revision` 記 0、`snapshotHash` 記空字串。
   - **冪等鍵（2.2）**：同一筆送出重送幾次都只算一次，鍵是 `頁面來源 + 事件種類 + submissionId`，寫成 `<source>|<kind>|<submissionId>`；`source` 是匯出 JSON 的 `source`（頁面的 artifact id；匯出沒有這一欄時 `ingest` 加 `--source <artifact id>`，不然印 `WARNING` 並當成 `artifact`），`kind` 是 `choice` 或 `note`。同一個鍵、內容相同，記成重複（`duplicate`），不再算新的；同一個鍵、內容不同，兩份原件都留著，標 `conflict-same-submission`，照實回給使用者，不覆寫。頁面重試時沿用同一個 `submissionId`。

## 判斷型規則怎麼驗證、規則編號怎麼給（從 docs/07 搬來）

- 判斷型規則（5.0.0 KI-187，R-7）：
  - 登記 judgment 要寫 `judgment_reason`（為什麼不用工具）和 `verify`（驗證情境：會用到這條規則的情境，和要看什麼）；少一項 `rules_registry.py check` 失敗。
  - 判斷型不做成關鍵字檢查，規則有沒有用看 AI 的行為。
  - 驗證方法：`verify` 那類題，有這條和對照組（沒這條）各跑一遍。照 `tools/selftests/ARMS.md`，次數開跑前寫死。
  - `metrics_report.py --arms` 印結論；「沒有結論」不是一樣好，也不能拿來刪。
  - 結果記在登記列的 `proof`。
- 規則編號：基板和變體共用一份登記 `tools/RULE_IDS.json`（5.0.0 KI-192）。
  - G 加數字的編號歸基板。變體沿用基板的 G 編號，只能是同一條規則；變體自己的規則用自己的前綴（agy `AG`、cdx `CDX_`、dsh `DSH_`、cld `CLD_`）。
  - 撞號時 `rules_registry.py check` 失敗（RULE_ID_COLLISION／RULE_ID_PREFIX），訊息寫出改名建議。
  - 同一個編號在基板和變體指不同規則，由人判斷後記在登記檔的 `collisions`；變體還在用就失敗，直到改名。

## 提醒怎麼設定（從 docs/07 搬來）

- 提醒只提醒、不擋：
  - `rule_hints.for_event` 在 Stop、PostToolUse、PreToolUse 給 `HINT <id>: …` 行（stop_gate、audit_log、hook_guard 都接上了）。
  - 沒觸發時沒有任何輸出，同一輪最多一次。
  - 一輪是指兩次 Stop 之間。
  - 設定在 `director_work.json` 的 `runtime.hints`：message_limit、go_board、heavy_patterns、approval_patterns、design_files、director_log。
  - 用 `off` 列出 id，就能關掉那條提醒。
  - 各條提醒在什麼時候出現，看 `RULES_REGISTRY.json` 的 H-* 列。

## 推薦工具清單（從 docs/06b 搬來）

DW 的工具只用 Python 標準庫；下面的工具**不會自動安裝**，偵測到有裝才用，裝不裝由使用者決定。會改使用者層級設定的，DW 一律不代裝。

安裝欄的標記（5.0.0，KI-072）：**[本機實測]** = 在 Windows 上裝過、跑過，套件名、版本和授權是從套件自己的資料讀回來的（Python 套件用 `pip show`，npm 套件讀 `package.json`，執行檔讀附帶的 LICENSE）；**[官方核對]** = 指令和授權從官方 README 或文件逐字核對過（日期寫在後面），本機還沒裝過。沒有標記、核對不到的指令不寫進表。實測時 npm 套件用 `--prefix` 裝在專用資料夾、pip 套件裝在獨立 venv，沒有動使用者層級的設定；表裡寫的是一般使用者的安裝指令。

| 工具 | 授權 | 做什麼 | DW 怎麼用 | 安裝 |
|---|---|---|---|---|
| send2trash | BSD-3 | 刪除改成丟進系統資源回收筒 | `delete_guard.py --trash` 偵測到就用，沒有就搬到 `.dw_trash/` | `python -m pip install -U send2trash` [本機實測 2026-12-11：Send2Trash 1.8.3，BSD License] |
| gitleaks | MIT | 提交前掃密碼、金鑰 | `templates/pre-commit-gitleaks.yaml`；官方 README 說它功能已完整、之後只修安全問題，維護者轉往 Betterleaks | pre-commit 片段見範本；`brew install gitleaks`、docker（`zricethezav/gitleaks`）；Windows 用官方 GitHub Releases 的執行檔 [本機實測 2026-12-12：gitleaks 8.30.1，MIT License；`gitleaks version`、`gitleaks dir` 掃一個資料夾 exit 0。README 沒有寫 Windows 套件管理器的指令，所以不寫] ；CI 用 gitleaks-action（見 `.github/workflows/selftest.yml`） |
| pre-commit | MIT | 每次提交前自動跑一串檢查 | 放 gitleaks 和專案自己的檢查 | `pip install pre-commit` [本機實測 2026-12-12：pre-commit 4.7.0，MIT；在新 repo 用 local hook 跑 `pre-commit run --all-files` exit 0] |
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

## 執行期防護的細節（從 docs/06b 搬來）

- **跨專案鎖登記（B8c）。** `locks.registry` 指到同一台機器各專案共用的一個檔案，`dwlock.py` 拿鎖、還鎖時順便登記；`dwlock.py registry` 列出所有專案的鎖。別的專案拿著 PERF 時再拿 PERF，只警告 `LOCK_OTHER_PROJECT`，不等。登記檔壞了只警告，本專案的鎖照常。
- **帳號對用量檔（B8c）。** 有兩個以上帳號時，`usage.accounts` 寫「帳號名 → 用量檔」，`account_file`（第一行是帳號名）或 `account_env` 說現在用哪個帳號。查不到帳號印 `NOT_AVAILABLE`，不拿別的帳號的檔來猜。`usage_line.py account` 印現在對到哪個檔。
- **收尾豁免上限（B8c）。** `usage.exempt_pct`（例如 5）：過了停止線，收尾工作最多再用這麼多點；到 `stop_pct + exempt_pct` 只放行讀檔、寫狀態檔和 `usage.final_allow` 列的指令，其他都擋（`USAGE_EXEMPT_SPENT`）。不設就沒有上限，和以前一樣。
- **喚醒計時要登記（B8c）。** 自己排的喚醒或檢查用 `stop_gate.py timer-add --id <名> --at <ISO 時間> --what <做什麼>` 登記，做完跑 `timer-done --id <名>`；`wake --write` 會自動登記。`stop_gate.py leftovers` 列出還沒做完的計時（時間已過的印 `TIMER_PAST`），結束前收乾淨。過期超過一天還沒結案的印 `TIMER_OVERDUE`，收尾檢查也會合併提醒一行（不擋）；漏帶 `--config` 而在工作區另外寫出的第二份登記檔，裡面還有沒結案的計時就印 `TIMER_FILE <資料夾>`（5.1.0，KI-294）。
- **平台設定有沒有填（B8c）。** `_runtime.py --config director_work.json --check` 列出只有平台知道的設定（打字紀錄、用量檔、帳號、豁免、鎖登記、計時登記）哪些沒填；沒填的功能印 `NOT_AVAILABLE`，不當成通過。
- **並行上限只管 dwlock 的工作（設計限制）。** `func_max_parallel` 只數經過 `dwlock.py`拿位子的工作；平台自己開的子代理、背景指令、別的工具開的程序它看不到，也不擋。要算進去就用 `dwlock.py run` 包起來。原因：DW 看不到也不該去管平台的排程，猜別人的程序會誤擋或誤停。

## 用量數字怎麼交叉核對（從 docs/04 搬來）

- **交叉核對（2.4.0，選用，DW 不依賴它們）**：`usage_report.py` 讀的是本機紀錄，格式不是官方介面，數字可以用另外兩個來源對一次：
  - **另一個本機計數器**：例如 ccusage（MIT，使用者自己裝；DW 沒有附它，也不呼叫它）。它也讀 `~/.claude/projects/` 的紀錄。用同一段日期，比總 token（輸入、輸出、快取讀、快取寫）是否大致一樣。它的欄位名稱和是否也去掉重複的 message id：NOT_VERIFIED（沒查到官方說明），差很多時先看兩邊算的範圍是否相同（專案、日期、含不含 subagent）。
  - **Claude Code 的 OpenTelemetry 指標**（官方：https://code.claude.com/docs/en/monitoring-usage ，2026-11-15 查）：`CLAUDE_CODE_ENABLE_TELEMETRY=1`，`OTEL_METRICS_EXPORTER=console`（本機看）或 `otlp`（送到自己的收集器），可加 `OTEL_METRIC_EXPORT_INTERVAL=1000`。token 數在 `claude_code.token.usage`，屬性 `type` 是 `input` / `output` / `cacheRead` / `cacheCreation`（`input` 不含快取），另有 `model`；費用在 `claude_code.cost.usage`（USD，訂閱制下只是估算）。對照方式：`usage_report.py` 的每次呼叫上下文 = input + cache read + cache creation，對 OTel 是同一段時間三種 `type` 相加。這是官方指標，比讀紀錄可靠；要開它要改環境變數，屬於設定，照本專案規則先取得同意。
  - 兩邊差超過一成：記下兩個數字和範圍，當成「量法不同」回報，不挑一個當真值。

## CI 收據（從 docs/07 搬來）

- CI 收據（4.0.0，C5，預設關閉）：要把「交付的這個 commit 在 CI 上的結果」留成紀錄，就在交付紀錄寫好之後跑 `python -I -X utf8 tools/delivery.py ci --director DIRECTOR`。它讀 `gh run list --commit <交付的 commit> --json ...` 和 `gh workflow list --json ...`，把每個 workflow 最新一次的 run id、attempt、結論，和 workflow 檔在那個 commit 的 sha256 寫進 `DELIVERY.json` 的 `ci` 區。印 `DELIVERY_CI: PASS`（全過）／`FAIL`（有沒過的）／`PENDING`（還在跑）／`NO_RUN`（有 workflow 但這個 commit 沒跑）／`NOT_AVAILABLE`（專案沒有 CI，不算失敗）；`gh` 不能用、沒登入、輸出讀不懂，印 `INVALID`、什麼都不寫。要強制每次交付都有收據，在 `director_work.json` 寫 `"delivery": {"ci_receipt": true}`；有收據或開了這個選項，`delivery.py check` 和 `gate_check.py --final` 才核對：收據不是交付的 commit（`CI_OTHER_COMMIT`）、workflow 檔後來改了（`CI_WORKFLOW_CHANGED`）、結論不是全過（`CI_NOT_PASSED`）、開了選項卻沒收據（`CI_RECEIPT_MISSING`）都判 FAIL。測試或離線時用 `--runs-json`、`--workflows-json` 讀存好的 gh 輸出檔；`DW_GH` 指定別的 gh 程式，`DW_GH=off` 當成 gh 不能用。

## 研究檢查的選用做法（從 docs/06b 搬來）

- 查候選的數字（5.0.0，KI-145，選用）：`python tools/prior_art_check.py lookup <工單或 PRIOR_ART 檔>` 對 github.com 的候選讀公開的 deps.dev 資料，印出星數、授權、OpenSSF Scorecard 分數，讓你填表；只有這個指令會連網，不檢查也不寫檔，查不到就說查不到。
- 套用 DW 的專案也一樣（5.0.0，KI-159）：把 `tools/prior_art_check.py` 和 `tools/vocabulary.json` 一起放進專案的 `tools/`，就能單獨跑 `python tools/prior_art_check.py check <工單>`，不需要 DW 其他工具。

## RESUME_STATE 怎麼瘦身（從 docs/06b 搬來）

- **永遠不動**：四行表頭（仍是四行）、有 `UPDATED:` 的現況段、標題或開頭含 `resume.protect_headings` 的段落（預設 現況／未結／OPEN／BLOCKED／TODO／待辦／IN_FLIGHT／DO_NOT_REPEAT）、最近 `resume.keep_recent` 筆紀錄（預設 10）。**近期只用筆數算，不用日期算**（PO 2026-11-14）：一般段落用裡面的完整日期排先後，最新 10 筆不動，和第 10 筆同一天的也不動（同一天分不出先後）。沒有完整日期的段落排不出先後，不動並印 `~ shadow: RESUME_ORDER`。
- 表頭的 `Before:` 鏈：`Before:` 本身就是新到舊的順序，每行保留現況文字和最新 10 筆，更舊的原文搬走，行尾留 `[RESUME_ARCHIVED: ...]`，表頭仍是四行。某一筆是空的（筆數不明），或 `(MM-DD HH:MM)` 開頭顯示後面的比前面的新（順序不明），整行不動並印 `~ shadow: RESUME_HEADER`。新寫的 `Before:` 請用 `(MM-DD HH:MM)` 開頭，順序才查得到。
- 做法（工作線自己做）：先 `tools/resume_archive.py <RESUME_STATE.md>`（dry-run，只列可搬 / 保護的段落和搬後 bytes / token），看過再加 `--execute`。`--execute` 先寫 `.bak`，搬完驗證 (a) 歷史檔逐字含搬走的內容 (b) 留下的部分 sha256 不變、表頭仍是四行 (c) 搬走＋留下＝原檔；任何一項不過就從 `.bak` 還原並 exit 1。`.bak` 不刪。
- 全部可搬的都搬完仍超過上限時，工具印 `~ shadow: RESUME_SIZE protected part over limit`，保護段落不動，交總監人工判斷；5.1.0 起會列出超過多少、是哪幾段、各多少 bytes（例如請工作線把已結案的現況文字改寫短，那是工作線自己的編輯，不是工具做的）。

## 狀態腳本的細節（從 docs/06b 搬來）

- 總監版從 `templates/status_director.json` 改起：多印待決頁的計數（PO 已回覆 / 新的）、未結案工單、還沒送出的訊息、每份動作紀錄最近 1 小時的筆數 / 被擋次數 / 讀 log 次數 / session 數，以及該常駐的程序（例如閒置監看）有沒有在跑。讀不到待決頁或程序沒在跑就 exit 1；路徑換成專案自己的。
- 同一個資料夾啟動的 session（總監、worker、清理員）共用同一份 settings。要依 session 給不同的防護，用 `setup_project_settings.py --session-map <sessions 檔>`（`templates/guard_sessions.json`），`hook_guard.py --sessions` 依 `session_id` 選 director / worker / cleaner；受保護清單對每個角色都有效。
- settings 只從 session 啟動的資料夾讀。`tools/doctor.py` 列出各 worktree 最近啟動過幾個 session：`settings unread`（有防護、卻沒有 session 從那裡啟動）或 `launch folder unguarded`（session 從沒有防護的資料夾啟動）都要處理。
- 每週用 `tools/poll_hint.py report --log <動作紀錄> --days 7` 看各線手動讀 log 的次數，次數高的線提醒它等完成通知（L-041）。
- 單一工作線的摘要（2.3.0）：`tools/line_brief.py <線名> --config <status 設定>` 一次印那條線的看板行、git 狀態和最後一個 commit、最新結果檔的開頭、log 尾段；設定寫在 status 設定的 `"lines"`（`templates/status_director.json`）。要看某條線時跑它，不逐項查；不是每輪必讀。
- 授權快到期（2.3.0）：`tools/doctor.py --licenses <授權清單>` 列出剩不到 3 天（`--license-days`）的授權和是哪個工具持有的；只檢查授權用 `--licenses-only`。清單是 JSON 或 Markdown 表（tool / license / expires）。

## 系統排程喚醒（從 docs/06b 搬來）

- 系統排程喚醒（5.0.0，KI-238）：`stop_gate.py wake --write` 寫 `WAKE_AT` 時，會用 `tools/wake_os.py` 交給系統排程器（Windows 工作排程器、cron 或 launchd），到時候跑一次。同一個窗只留一筆（Windows 排程在時間過後一小時自己刪除）。排程、觸發、刪除、漏掉都會寫一行 `kind=wake` 稽核。醒來後先跑 `wake_os.py wakes`，有 missed 就是喚醒沒發生，要照 RESET_AT 重新排（`resume_inject.py` 開工時也會顯示 missed）。關掉的方法：`--no-os-wake`、設定 `runtime.stop_gate.wake_os: false`，或 `DW_WAKE_OS=off`。重置後要多等幾分鐘可設 `runtime.stop_gate.wake_margin_min`（2–60，沒設照舊）。5.1.0 起建立排程時會印怎麼取消；`.dw_state/wake_os.json` 被刪掉也不用慌：跑 `wake_os.py list` 會從系統排程讀回，讀不到就重跑 `stop_gate.py wake --write`。

## 規則有沒有載入、收尾暫存提交（從 docs/06b 搬來）

- **規則真的有載入（4.0.0 N11）。** 平台說它載入了哪些規則檔時（Claude Code 的 InstructionsLoaded 類事件，欄位 NOT_VERIFIED），把那個事件接到 `doctor.py --rules-load-record <LOG>`，在 `runtime.rules_load` 寫 `log`、`sessions_log` 和欄位名。`doctor.py --rules-load` 列出沒有載入紀錄的 session 或子代理（`RULES_NOT_LOADED`，exit 1）；沒設來源印 `~ WARN RULES_LOAD_UNKNOWN`，不當成通過。

- **收尾要留暫存提交和 PO 指示（4.0.0 B8c）。** 到收尾線（`usage.warn_pct`）後跑 `usage_line.py wrap-up --po-note "<PO 說的話>" --po-source <PO 原話檔或紀錄編號>`：PO 指示寫進狀態檔的「PO 臨時指示」段，再把自己工作樹已追蹤的變更做一個暫存提交（不推送；未追蹤檔預設不收，`wrap_up.add` 改 `all` 才收）。合併、rebase 還沒做完或 detached HEAD 不提交，印 `REFUSED`，自己收或在 RESUME_STATE 寫原因。先加 `--dry-run` 看它會做什麼。

## 驗收條件要用 git 時（從 docs/02 搬來）

- AC 用 git（2.2.3，L-055）：`CHECKS:` 的程式寫裸名稱會被 `--rerun` 擋下（PATH 會選到哪支程式說不準），git 是例外，只限唯讀子指令 `diff`、`show`、`log`、`status`、`rev-parse`、`ls-files`、`cat-file`，例如 `["git", "diff", "--exit-code", "<BASE_REF commit>", "--", "tests/"]`。子指令前不能有選項（`-c`、`-C`），其他子指令（push、commit、reset、checkout…）和會寫檔或執行程式的選項（`--output`、`--ext-diff`、`--textconv`、`--filters`、`--no-index`）都擋。git 檢查要用歷史，所以在 `--repo` 裡跑（不是複製出來的資料夾），跑完照樣重讀 repo，有變就不符。只要確認鎖定的測試檔沒被改，也可以不用 git：工單寫 `TESTS_LOCKED: <路徑> sha256=<64 位>`，CHECKS 用 python 算雜湊比對，不需要歷史。

## 追溯表和 PO 看過哪一版（從 docs/02 搬來）

  - 加 `--brief BRIEF.md` 時，每條 B 多一列三欄：有人負責／這版有驗證紀錄／你看過這個成品嗎。
  - `--director-log` 讀 PO 看過哪個成品，`--acceptance PO_ACCEPTANCE.json` 讀 PO 的驗收紀錄。
  - 2.2 起「這版有驗證紀錄」拆成四欄：worker 自述、證據有效、綁鎖定依據、總監重跑。四欄都齊才寫「有」；只有 worker 自述的寫「部分」，不會再顯示成已驗證。總監重跑過 `evidence_record.py verify --rerun` 後，把它印的 `LOG_LINE: EVIDENCE_RERUN …` 整行貼進 DIRECTOR_LOG。
  - 只給 `--decisions BRIEF.md` 時，初衷卡裡用清單列出的 DD 編號也算找得到；PO 編號再加 `--decisions DECISION_REGISTER.md`。
- PO 看過成品要留下看的是哪一版（2.1，shadow）：
  - 總監在 `DIRECTOR_LOG` 寫整行 `PO_PRODUCT_REVIEW <WO-ID> candidate=<commit> outcome=seen|changes|accepted ref=<訊息> [manifest=<64 位>] [brief=B-2:<指紋>]`。
  - 要正式綁定時，寫 `PO_ACCEPTANCE.json`（schema `po-acceptance-v1`：candidate_id、commit、entry、manifest_sha256、offered_message_ref；有回覆時再加 reply_ref 和 outcome）。用 `gate_check.py --po-acceptance 檔 [--candidate <40 位>]` 檢查，少綁一項就印 `~ UNBOUND_PO_REPLY`。
  - 2.2 起還要能核對成品本身：再寫 `entry_sha256` 和 `manifest`（manifest 檔的路徑），檔案放在驗收紀錄檔旁邊（或用 `--artifact-root` 指定）。檔不見、內容變了、一則回覆用在兩份成品，都算綁不到；沒寫這兩欄的舊紀錄顯示「成品待核對」。同一 commit 有多份成品時，報告寫 `CANDIDATE_ID:` 指定是哪一份。
  - 裁決可以選填 `ORDER_SHA256:` 和 `REPORT_SHA256:`。之後檔案被改，`--match` 會印 `~ VERDICT_RECORD`。

## 收尾範本和豁免期限（從 docs/02 搬來）

- 收尾範本（2.3.0）：`templates/run_closing.py`。`run` 模式第一行就寫 ACK，跑完不論成敗在 `finally` 自己寫 DONE（含 exit code），不靠人記得；`go` 模式寫 GO 後等 5 分鐘，沒 ACK 先看有沒有 DONE / RESULT 檔（已經跑完就不吵），沒有才補通知一次，再沒有就印 `NO_ACK`。接到專案只改 `signal()` 和 `seen()` 兩個函式（寫看板、送訊息的方式）。
- 豁免要有期限和觸發條件（2.3.0）：`tools/waiver.py`。`add` 寫 `--until`（解除它的事件）和 `--watch`（那個事件會改到的檔，記內容雜湊），存在 WAIVERS.json，重開也讀得回來；檔案內容變了或 snooze 時間到才 `WAKE`，沒變就不吵醒人。沒寫 until 印 WARN。`block` 記錄卡在整合的分支，超過 N 小時（預設 8）印 `INTEGRATION_BLOCKED`，建議改成「在預設關閉的開關後面先合進去」，不要一直等。閒置監看每次跑 `waiver.py check --wake-only`。

## 研究檢查印什麼、舊單怎麼辦（從 docs/06b 搬來）

- 工具（5.0.0 S8 起在 `tools/prior_art_check.py`，`gate_check.py --order` 也照跑）：缺 C0 印 `✗ NO_PRIOR_ART`，少於 3 個候選印 `✗ PRIOR_ART_TOO_THIN`，沒有外部候選印 `✗ C0_NO_EXTERNAL`，`NONE_FOUND` 沒附搜尋紀錄印 `✗ C0_NONE_FOUND_NO_LOG`，`N/A` 沒寫理由印 `✗ C0_NA_NO_REASON`，都擋下；`ROUTINE` 工單有 C0 但沒有外部候選只印 WARN（B3 裁定 10）；欄位空白、判定不在清單、自己寫卻沒寫 `BORROWED_FROM:` 印 WARN。寫 `ROUTINE` 但 SCOPE 有還不存在的檔印 `~ WARN RESEARCH_CLASS_SUSPECT`（只提醒）。`round_check.py` 在第 2 組開始前找不到 C0 印 `~ WARN NO_PRIOR_ART_BEFORE_SET2`。
- 寬限：檔頭沒有 `DW_RULES = 4.0.0` 的舊單（升級前開的），C0 的問題只印 WARN，不擋；加 `--strict` 照擋。已經在跑的工單不追溯，4.0.0 之後新開的工單一律適用。
- 寬限結束（5.0.0，KI-129）：寬限從升級那天到下一個里程碑，最多 14 天。到期時總監在 `DIRECTOR_LOG.md` 寫一行 `DW4_GRACE_END`（可以前面加日期，例如 `2026-12-20 10:00 | DW4_GRACE_END`）。工具在工單所在資料夾和往上兩層找這個檔；找到以後，沒有 `DW_RULES`（或版本低於 4.0.0）的工單印 `✗ DW_RULES_MISSING`，C0 也照新單擋。
- 舊工單升級（5.0.0，KI-137）：看到 `DW_RULES_MISSING` 時，代理自己跑 `python tools/prior_art_check.py add-header <工單>`，它補上 `DW_RULES = <目前版本>`；沒有 `RESEARCH_CLASS` 的也補成 `NEEDS_RESEARCH`。接著跑 `gate_check.py --order <工單>`，把它列的其他缺欄補齊。使用者不用動手。

## 誤擋怎麼量（從 docs/07 搬來）

- `rules_purpose_check.py replay --calls tools/samples/normal_work_calls.jsonl`：一份手寫的正常工作紀錄，所有檢查一起跑；沒標 `"expect": "block"` 的被擋是 `FALSE_BLOCK`，標了卻放行是 `MISSED`。`corpus --transcript <檔或資料夾> --out <repo 外的檔>` 可從本機對話紀錄做一份只留工具名、指令、路徑的紀錄，再拿去 `replay`：對話、工具結果、檔案內容、編輯字串都不留，指令裡的 here-doc 內文、密鑰、email、家目錄也遮掉；`--out` 落在 git 工作樹裡會拒絕（exit 2），這份紀錄只放本機（C1A 裁定 4）。真實紀錄沒有 `expect` 標記，裡面本來就該擋的動作也會列成 `FALSE_BLOCK`，要逐條看是不是真的誤擋。
- 誤擋統計：`hook_guard.py --block-log FILE` 每次擋下記一行（時間、規則、類型、決定、工具、tool_use_id，不記指令內容）；`rules_purpose_check.py overrides --log <動作紀錄>` 算每條規則擋了幾次、之後照原樣執行了幾次；`doctor.py --block-overrides <動作紀錄>` 對「至少 2 次、過半照原樣執行」的規則印 WARN，代表疑似誤擋，回頭看它的目的和反例。

## 變體的擋下規則怎麼登記（從 docs/07 搬來）

- 變體的擋下規則模組（5.0.0 C3L1，KI-249）要登記在 `adapters/<x>/VARIANT.json` 的 `block_rule_modules`（從 repo 根算的 .py 路徑清單）。每個模組要有 `BLOCK_RULES`，每條規則要有 `purpose`、`why_not_remind`、出口（`exit`、`allowed` 或 `way_out`）和 3 個以上 `negatives`（只提醒、不擋的規則除外）；模組還要有 `false_block_probe(rule_id, negative) -> bool`。規則如果是某條基板規則的平台版，加 `"refines": "G40"` 這類欄位，擋下時就會顯示那條基板規則的原因和出口。
