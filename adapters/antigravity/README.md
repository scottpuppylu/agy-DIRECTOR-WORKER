# Antigravity 轉接層（`adapters/antigravity/`）

本目錄是 `DIRECTOR-WORK 6.1.1`（commit 見 `VARIANT_SYNC.md`）的 Antigravity（App 2.0 / IDE / CLI）變體轉接層（版本 `6.1.1+agy.16`），與上游純規則／治理基底分工：**基底 `tools/` 原樣保留，平台適配、Hook 與外掛全部集中於 `adapters/antigravity/`**。

## 無頭 CLI（`agy -p`）實跑注意（5.0.0 實跑發現）

- 規則包放在專案外時，要加 `--add-dir <規則包資料夾>`，否則代理讀不到 README、BOOTSTRAP 和轉接層檔案。
- 無頭模式不能跳出權限詢問：需要 `command` 等權限的工具會被自動拒絕（stderr 寫 `auto-denied`，回覆是空的）。要放行時，總監先在對話裡問使用者，他答應後由總監在啟動指令加 `--dangerously-skip-permissions`，不叫他改設定檔。放寬權限的決定留給使用者，因為那等於平台不再替他把關；本套件的 Hook 照樣執行，總監寫檔和危險指令照樣擋。
- `--mode plan` 會先交計畫等核准，總監啟動的無頭對話由總監在下一輪的訊息寫核准（例如「核准，照計畫執行」），不用使用者做事。
- 初衷卡核准由 `PreInvocation` 在每一輪開始時判斷。代理在同一輪裡才把卡補齊、改成 `LOCKED` 時，要等使用者下一則訊息（一般回話即可）才會核准，這是正常流程，不算手動步驟。

## 一、與基底 `tools/` 的分工（新增／沿用上游／被取代）

| 類別 | 檔案 | 說明 |
|---|---|---|
| **新增（Antigravity 轉接層）** | `spec_gate_hook.py`、`GATE_RULES.json` | **R6 初衷卡嚴格閘門**（一般與 `--beginner` 皆安裝）；每次寫檔／建分支／非唯讀命令／動手子代理即時呼叫 `spec_gate.py`，不建快取、Fail-Closed |
| **新增** | `agy_common.py` | 轉接層共用輔助：委派 `tools/_common.py` 的原子寫檔、Git root／worktree／common dir 探索、JSONL 尾端掃描、`G2` exit code 判定與 `D7` usage 數值檢查 |
| **新增** | `agy_guard.py` | `PreToolUse` 安全帶的啟動程式：跑 `agy_guard_main.py`；它壞掉或太慢時由這裡回答（見「檢查自己壞掉時」） |
| **新增** | `agy_guard_main.py` | Antigravity `PreToolUse` 安全帶：正規化工具後載入 `tools/hook_guard.py`（`G00`–`G57`、`AG43`、`AG40`、`AG53`、`--protect`、`--hard-only`），並於啟用 `--b7-pre-tool` / `--director-no-edit` / `--usage-line` / `--pause-hook` 時轉呼叫基板 4.0.0 B7 hooks（`hook_guard --hook pre-tool`、`usage_line`、`pause_ctl`） |
| **新增** | `agy_hook_bridge.py` | **G3** 單一進程 `post-tool`（`audit_log` + `poll_hint` + `inject_scan`）、`session-start`（注入 `LANG:`/`NOW:` 與可選 **N11** `doctor --rules-load-record`）、`pre-invocation`（壓縮偵測與可選 `--lang-hook` 上一則回覆檢查去重）與 **G6** `stop-check`（串接 `--lang-hook` / `--stop-gate` / `--round-guard` 與 worktree-aware RESUME_STATE 檢查） |
| **新增** | `agy_approval.py`、`agy_consent_reader.py` | 初衷卡在對話裡核准；把 Antigravity 的對話紀錄轉成基板 `consent.py`、`heard.py` 讀得懂的副本（放 `DIRECTOR/.dw_state/agy/projects/`，每次都從宿主的紀錄重做，改副本沒有用） |
| **新增** | `agy_rules_sync.py`、`rules/director-work.md` | **N10** 單一來源規則產生器：由純 Python stdlib 從基板 `templates/AGENTS.md` 加上 `trigger: always_on` YAML frontmatter 與短附註產生工作區規則，另支援 `--split-agents-md` 多平台拆分 |
| **新增** | `agy_audit.py`、`agy_usage.py` | `transcript.jsonl`／`transcript_full.jsonl` 雜湊鏈與單遍串流 Token 統計（**G7**／**D7**）；4.0.0 新增 `--record-statusline`（Antigravity CLI `statusLine` 官方額度寫入 `usage.json`）與 `--reset-plan`（委派 `tools/reset_time.py`，App/IDE 無官方檔時 `--pacific-fallback` 推算太平洋午夜標 `(推算)`） |
| **新增** | `agy_setup.py`、`agy_setup_check.py`、`agy_doctor.py` | 一鍵在 `<REPO>/DIRECTOR/`（**R3**）初始化／升級、`--runtime-guard` 一鍵開啟 4.0.0 護欄、`--split-agents-md`、`--user-snippet` 僅印不寫、`--apply-user-snippet`（PO 在對話同意後寫使用者層，寫前備份）、`agy_rules_sync` YAML 標頭驗證、`agy_doctor.py --probe-hooks` 實跑探針 |
| **新增** | `hooks.antigravity.json`、`plugin/director-work/`、`workflows/`、`fixtures/` | Hook 範本、精簡外掛（`6.1.1+agy.16`，內建 `seatbelt_hook.py` fallback）、並行 `gate_verify_workflow.py`（保留 `af0e859` 單一 exit code 檢查） |
| **新增** | `agy_version.py`、`base_sync_check.py`、`VARIANT.json`、`BASE_SYNC.json`、`selftest_antigravity.py` | PEP 440 `+agy.N` 單調序號檢查（銜接 `3.0.0-agy.7` → `4.0.0+agy.8` → `6.1.1+agy.16`，永不歸 `1`）、委派基板 `tools/base_sync_check.py`、變體強度/必讀鏈宣告與轉接層全套自檢 |
| **沿用上游** | `tools/_common.py`、`_runtime.py`、`spec_gate.py`、`safety_gate.py`、`gate_check.py`、`scope_check.py`、`hook_guard.py`、`lang_check.py`、`stop_gate.py`、`round_check.py`、`usage_line.py`、`reset_time.py`、`pause_ctl.py`、`dwlock.py`、`doctor.py`（`--rules-load*`）、`base_sync_check.py`、`readme_check.py`、`privacy_scan.py` 等 | 全部與 `4.0.1`（`6ed4b2d`）逐位元組相同（僅 `tools/selftest.py` 調整 2 處非 Claude README 問句） |
| **平台取代（未單獨使用 CLI 入口）** | `setup_project_settings.py`、`poll_hint.py`、`transcript_audit.py`、`usage_report.py`、`browser_check.py`、`context_probe.py`、`choice_reconcile.py` | 檔案留在 `tools/` 以保持基底同步；Antigravity 由 `agy_setup.py`、`agy_hook_bridge.py`、`agy_audit.py`（盲審稽核是 `agy_audit.py blind`，5.0.0 KI-172）、`agy_usage.py`、`agy_doctor.py` 承接 |

## 二、安裝與驗證順序（R3 專案內目錄＋`.agent/rules/`）

以下指令都由總監跑，使用者只在對話裡回答問題。

1. 先預覽安裝計畫（不寫入檔案）：
   ```powershell
   python -B -I -X utf8 <RULES>/adapters/antigravity/agy_setup.py --repo <REPO> --init-director --runtime-guard
   ```
2. 確認後正式寫入（一般模式建議加 `--runtime-guard`，會啟用 4.0.0 `--lang-hook`、`--stop-gate`、`--round-guard`、`--danger-guard`、`--usage-line`、`--pause-hook`、`--rules-load-log` 與 `--director-no-edit`）：
   ```powershell
   python -B -I -X utf8 <RULES>/adapters/antigravity/agy_setup.py --repo <REPO> --init-director --runtime-guard --register-director <CID> --apply
   ```
   - **小白模式**加 `--beginner`（再加 `--guard-mode block` 沒有作用，安裝時會印 `NOTE` 說明；要連軟規則都擋請用 `--general --guard-mode block`）：強制安裝 `agydw-spec-gate`、`.agent/rules/director-work.md` 與 `agydw-guard --hard-only`；即使搭配 `--runtime-guard`，也只啟用無害的 `--lang-hook`、`--stop-gate`、`--rules-load-log`，**維持 `--hard-only` 不開軟規則警告**（除非明確另加 `--director-no-edit` / `--danger-guard`）。`--hard-only` 仍擋不可逆的 git：`G01`／`D01` 強制推送、`D02` `git reset --hard`、`D03` `git clean`。DW6（總監不改專案檔）依基板設計在小白模式預設不開；要開時由總監自己用同一行安裝指令加 `--director-no-edit --apply` 重跑，不叫使用者操作。
   - 多平台（與 Claude / Codex / DeepSeek 共用 repo）可加 `--split-agents-md`：共用段落寫到 `<REPO>/AGENTS.md`，`.agent/rules/director-work.md` 改為 `@../../AGENTS.md` 引用。
   - 使用者層 `~/.gemini/`：`--user-snippet` 只印出片段。PO 在對話同意後（開始提示詞的同意句就算），由代理自己在同一行安裝指令加 `--apply-user-snippet` 寫入，不叫使用者手動貼：
     - 寫之前先把要改的檔逐位元組備份成 `<檔名>.agydw-<時間>.bak`，備份失敗就一個字都不寫；
     - 只合併本套件、本專案的項目（`hooks.json` 的 `agydw-*` 群組、CLI `settings.json` 的 `statusLine`），其他鍵原樣保留；使用者停用過的群組（`enabled: false`）照樣停用；
     - 同名項目屬於別的專案，或 `statusLine` 是使用者自己的，就不動，印 `AGY_USER_SNIPPET: SKIPPED part=… reason=…`；檔案讀不懂就印 `FAILED`、不寫；
     - 寫完重讀核對，印 `AGY_USER_SNIPPET: APPLIED backup=<備份路徑；沒改是 none> changed=<n> skipped=<n>`；只加 `--apply-user-snippet`、不加 `--apply` 時只印計畫。
     - 可指定範圍：`statusline`（用 Antigravity CLI 時建議，R-13 額度要它）、`hooks`（使用者層 Hook 會在**所有**工作區生效，只在 `agy_doctor.py` 說工作區 Hook 沒載入時才用）、`all`（預設兩者）。
     - 要在第一次安裝那一行就加：之後 R6 初衷卡關卡會擋 BRIEF 通過前的安裝指令。
3. 嚴格檢查與實跑探針：
   ```powershell
   python -B -I -X utf8 DIRECTOR/adapters/antigravity/agy_setup_check.py --strict DIRECTOR --repo <REPO>
   python -B -I -X utf8 DIRECTOR/adapters/antigravity/agy_doctor.py --repo <REPO> --probe-hooks
   ```
   `DOCTOR_AGY` 印 `fail=0` 即安裝完成。總監接著看一次專案的開關寫在哪裡，把找得到它們的規則填進 `director_work.json` 的 `requests.switch_patterns`；真的沒有開關就填 `[]`，不用問使用者。小白模式和一般模式用同一行：doctor 讀 `agy_setup.py` 寫的 `DIRECTOR/.agydw_setup_state.json` 判斷裝的是哪一種（`INFO setup_mode`），不用另加 `--beginner`。

### 退回上一版（6.0.0 KI-422）

升級完印的 `~ BACK` 那一行就是退回的指令；先不加 `--execute` 會列出要改什麼：

```powershell
python -I -X utf8 "<新版規則包>/adapters/antigravity/agy_setup.py" rollback --to "<REPO>/DIRECTOR" --version 5.1.0+agy.12 --execute
```

它照升級時的紀錄找舊版規則包的資料夾。那個資料夾搬走了就什麼都不改，並說怎麼拿到那一版；拿到後用 `agy_setup.py --repo <REPO> --back-to <OLD> --apply`，`<OLD>` 是舊版規則包的資料夾。

舊版自己的安裝程式重寫工具和 `.agents/hooks.json`，安裝時選的開關照舊，使用者自己加的掛鉤留著；「以後都不用問」的同意會停用（紀錄留著）；專案的檔案不動。`~ BACK` 那一行弄丟了，跑新版規則包的 `tools/install.py rollback --to "<REPO>/DIRECTOR/tools"`，它不改東西，只把那一行再印一次；不要加 `--execute` 用它退回，它只換工具、不重寫 Antigravity 的掛鉤。

## 三、R6 與已知邊界（不誇大能力）

- **`spec_gate_hook.py` 原則**：讀不到或解析失敗的 stdin JSON、`GATE_RULES.json`、`spec_gate.py`，或缺少 `cwd` 的相對寫入路徑，一律回傳 `{"decision": "deny"}`（Fail-Closed）；永遠即時呼叫 `spec_gate.check()`，不寫通過快取。內容前面有位元組順序記號（BOM）或是 UTF-16 的照樣讀得懂，每個掛鉤都一樣（基板 `_runtime.hook_text()`）。
- **就算初衷卡已 PASS 仍永遠攔截**（規則 `AG_SG_SELF_APPROVE`、`AG_SG_HOST_LOG`，目的、反例和合法出口寫在 `spec_gate_hook.py` 的 `BLOCK_RULES`）：執行 `spec_gate.py approve`、`gate_check.py --snapshot`（含縮寫 `--snap`）、`agy_hook_bridge.py pre-invocation`；只是讀或搜尋這些檔（`grep approve tools/spec_gate.py`）不擋。也擋寫入 Antigravity 自己的對話紀錄 `~/.gemini/antigravity*/brain/*/.system_generated/**`，以及寫入 `DIRECTOR/tools/**`、`DIRECTOR/adapters/**`、`DIRECTOR/brief-history/**`、`.agents/hooks*.json`、`.agents/plugins.json`、`seatbelt_hook.py`。
- **LOCK 前只擋已知危險類（KI-015）**：初衷卡還沒 `LOCKED` 時，只擋 `GATE_RULES.json` 列出的五類：寫檔（`write_tools`）、shell（`shell_tools`）、派子代理（`dispatch_tools`）、對外送訊息（`send_tools`）、會改東西的 MCP（動作不是讀取字首）。其他工具一律放行並在稽核檔記 `ALLOW_UNLISTED`（`--audit`），包括 Plan Mode 的 `enter_plan_mode` / `exit_plan_mode`、`ask_question`、介面／模式工具和沒見過的工具；Plan Mode 開著也能照常寫 BRIEF、交計畫。寫 `DIRECTOR/BRIEF.md` 和 DIRECTOR 狀態檔（`director_allow`）是第一個判斷，任何模式都放行。唯讀 git（status、log、diff、show、rev-parse、`branch --list`、`tag -l` …）依指令實際做什麼判斷（基板 `git_change`），不靠指令清單。放行的唯讀指令若帶了會寫檔、叫別的程式或改狀態的選項（`sort --output`、`git grep --open-files-in-pager=sh`、`rg --pre`、`gate_check.py --out src/…`、`delete_guard.py --trash`），不論寫全名還是縮寫（`--outp`、`--op=`、`--ou=`）都等 LOCK（規則 `AG_SG_PRELOCK_OPTION`，5.0.0 KI-057／KI-058）；DIRECTOR/tools 檢查的輸出寫到 `DIRECTOR/` 或 repo 外照常放行。擋下時的訊息會寫明現在可以做什麼。
- **小修不用等初衷卡（6.0.0 KI-354）**：`edit_file`、`replace_file_content`、`multi_replace_file_content` 改已經提交過的文字檔、一次 3 行以內、還沒提交的小修合計 3 個檔 10 行以內，以及只含這種小修的 `git commit`，`LOCKED` 之前也放行（基板 `spec_gate.small_fix`）。核心檔、新檔、`write_to_file` 整份重寫、超過的照擋。只限使用者自己的對話：子代理、登記成工作者的對話、讀不到宿主紀錄的照擋。每個對話提醒一句，由下一次 `PreInvocation` 送到。
- **使用者已經同意的那一個動作不用再等初衷卡（6.0.0 KI-448）**：推送、刪除、發布這類動作，使用者的同意已經用 `consent.py grant` 記下、`agy_guard.py` 也會放行時，`spec_gate_hook.py` 不再擋同一個動作。兩邊用同一段程式核對，只算那一條指令：換分支、換遠端、同一行多寫一個檔、同意用完、使用者後來又說了話沒讀、子代理或登記成工作者的對話，照擋；寫產品檔和派工照舊先要有初衷卡。
- **外掛的讀檔工具也不讀憑證（6.0.0 KI-474）**：`read_slices`、`batch_search`、`quick_outline` 用內建讀檔工具同一套憑證檢查（`G50`、`AG53`）：`.env`、金鑰、`~/.gemini` 的登入檔照擋；其他檔照舊直接讀，不多問。整個資料夾的內容搜尋和內建搜尋一樣，不逐檔看。
- **訊息叫代理跑的指令，檢查自己不擋（6.0.0 KI-449）**：`stop_gate.py`、`wake_os.py wakes`、`pause_ctl.py status|procs|stop`、`have_it.py`、`dw.py have`、`rule_hints.py approve --action … --message …`（6.1.0）、`notices.py`、`loop_guard.py scan`、`poll_hint.py report`、`worktree.py status|cwd|same|merged`、`_runtime.py` 在 `LOCKED` 之前也能跑（`GATE_RULES.json` 的 `readonly_dw_scripts`，放行只列在這一處），任何一支的 `--help` 也可以。照設定檔做事的四支（`stop_gate.py`、`wake_os.py`、`pause_ctl.py`、`_runtime.py`）只認這個專案自己的 `DIRECTOR/director_work.json`：別的設定檔可以指定寫哪個檔、時間到開什麼，照擋。`have_it.py told`（印出使用者定過的事，KI-536）只在整行就這一個指令時放行：前後接別的指令、管線、重新導向、變數或括號都照擋。`tools/selftests/test_b20_suggested.py` 會把每一則訊息建議的指令拿去問每一個檢查。
- **使用者自己的對話可以寫總監的三份紀錄（6.0.0 KI-450、6.1.0 KI-581）**：專案沒有登記總監時（小白模式和一般安裝都是這樣），使用者自己的對話就是總監，可以用寫檔工具寫 `DIRECTOR/PO_PENDING.md`、`DIRECTOR_STATE.md`、`DIRECTOR_LOG.md`。只有這三個檔；工單、工具、設定、角色登記等其他治理檔、子代理、登記成工作者的對話、已經有登記總監的專案、用 shell 寫，照舊由 `AG_PROTECT` 擋下。使用者自己的對話被擋時，訊息會說怎麼登記成總監（`agy_setup.py --register-director`）。
- **規格核准在對話中完成（5.0.0 KI-017）**：總監在對話裡問使用者卡對不對（一般回話或 `ask_question` 都可以），把使用者的原話照抄進 BRIEF 的「使用者確認原話」、記確認時間、改成 `LOCKED`。下一次呼叫模型前，`PreInvocation` hook（`agy_hook_bridge.py pre-invocation --brief`，由 `agy_approval.py` 判斷）讀宿主給的 `transcriptPath` 對話紀錄：原話出現在使用者自己的訊息（`USER_REQUEST`）或 `ask_question` 的回答裡，而且那則訊息只有這句、之後他沒有再說話，就自動核准；他說得比較多或之後又說了話，程式不猜意思（6.0.0 KI-372），把完整原文列給總監（`READ_FIRST`），總監讀完確定是核准，就在卡上加一行「- 使用者原話讀到：<編號>」，下一次呼叫模型前核准，使用者不用多做事。核准時寫 `brief-history/<版次>-<雜湊>.md` 快照和 `.approval.json`（`source`、`transcript_sha256`、`step_index`、`message_time`），並在對話顯示 `SPEC_APPROVAL: APPROVED`；原話只出現在代理自己的文字、子代理或 `send_message` 裡算自我核准，不算（`SPEC_APPROVAL: WAITING` 寫原因和下一步）。同一句原話不能拿去核准新版次。hook 完全讀不到這個對話的紀錄（沒收到 `transcriptPath`、brain 資料夾也沒有）時，照基板 `approve --from-chat` 沒有 `--transcript` 的做法把卡上原話記成未驗證（`SPEC_APPROVAL: APPROVED_UNVERIFIED`，`.approval.json` 為 `source=brief verified=false status=UNVERIFIED`，gate 只給警告、不擋；5.0.0 C1A 裁定 11），之後讀得到紀錄會自動補對一次：對上改成已驗證（`VERIFIED`），對不上提醒一次（`STILL_UNVERIFIED`），不刪任何東西；別的對話的紀錄仍然不算。代理自己跑 `spec_gate.py approve` 或直接叫 hook 一律被擋。總監看到 `SPEC_APPROVAL: APPROVED` 或用 `spec_gate.py check` 看到 `SPEC_GATE: PASS` 再開工。全程不叫使用者開終端機、貼東西、關 Plan Mode、關 hook 或手動存檔。
- **使用者的同意由總監讀、由程式核對（6.0.0 KI-372、KI-351）**：推送、刪分支、刪工作樹、推標籤被擋時，總監讀使用者的話，用 `consent.py grant` 記下是哪一則訊息、哪一條指令，再跑一次就會放行。這裡的指令要寫完整：
  - `python -I -X utf8 DIRECTOR/tools/consent.py messages --session <對話 ID>`：列出使用者說過的話和編號（`agy-…`）；
  - `python -I -X utf8 DIRECTOR/tools/consent.py grant --session <對話 ID> --message <編號> -- git push origin main`；
  - 使用者後來又說了話，會先列出來，讀完用 `consent.py read --session <對話 ID> --upto <編號> --verdict 同意|不同意|不確定` 記一次。
  `--session` 要寫，因為 Antigravity 不把對話 ID 放進環境變數；擋下的訊息裡已經附上。已登記成工作者的對話和子代理不能記，改成把訊息轉給總監。只有宿主的紀錄算數；強制推送、`git reset --hard`、`git clean`、刪主分支照樣不能放行。
- **平台自己拒絕某一步時，那一輪沒有回覆（6.1.0 KI-582，Antigravity 的限制）**：`agy -p` 沒人在場時，Antigravity 遇到要人同意的步驟會直接結束那一輪，使用者看到空白，`Stop` 掛鉤也不會被叫到（1.6.4 實測），所以 DW 當下沒辦法補一句。使用者下一次說話時，DW 會請代理先說哪一步沒做、他可以怎麼做，只說一次。
- **提醒怎麼送到總監（6.0.0 KI-359）**：待送的提醒只由 `PreInvocation` 交出去，印出來之後才記成已送達。工具被放行時附的說明（`PreToolUse` 的 `reason`）模型讀不讀得到，官方文件沒寫、也沒實測（未確認），所以不靠它送，同一句話一定另外排進 `PreInvocation`。沒有查成的檢查也走這裡，寫成 `NOT_CHECKED`，同一個原因一個對話說一次；開工時發現提醒送不到，說一次 `REMINDERS_NOT_DELIVERED`。只有 `runtime.roles.director_sessions` 登記過的對話（安裝時的 `--register-director <CID>`）或 `DW_SESSION_ROLE=director` 會收到；工作者在自己的 worktree、有自己的登記，所以不會收到。
- **每種模式都先問使用者的事（6.0.0 KI-418）**：推送、公開或送出、刪除、花錢、放寬安全設定，沒有使用者的同意紀錄就先停，小白模式和 remind 模式也一樣。很多人開著 turbo（平台不跳詢問），靠平台的詢問框擋不住。
- **檢查自己壞掉時（6.0.0）**：Antigravity 的 hook 當掉、沒印決定、退出碼不是 0 或超過時限時，平台會照做（[官方文件](https://antigravity.google/docs/hooks)）。所以 `agy_guard.py` 只是一支不靠別的檔案的小啟動程式，規則都在 `agy_guard_main.py`：後者或 `agy_common.py`、基板工具壞掉、選項寫錯、沒查完，都由啟動程式回答。照基板 `safe_hook_guard.py` 的判斷，讀檔、存進度、修復的指令照常，其他一律擋下，總監的對話也一樣；訊息附修復的指令。
- **時限（6.0.0 KI-432）**：單位是秒，平台沒寫時是 30。會擋人的兩個（`agy_guard.py`、`spec_gate_hook.py`）和外掛的 `seatbelt_hook.py` 寫 90，其他寫 60；升級時舊設定一起改，使用者自己加的掛鉤不動，加在 `agydw-*` 那幾組裡的也留著。會擋人的兩個從程序開始算 40 秒還沒查完（6.1.0 KI-556，以前 75 秒，從 Python 跑起來才算）就自己先回答：已經查過可以做的照做，已經判定要停的照原本的理由停；還沒查出結果的，讀檔和存進度照常，其他先停，訊息寫「電腦忙，照原樣再跑一次」，動作紀錄記成 `HOOK_BUSY`（`doctor.py --block-overrides` 超過千分之一會警告，那時要查電腦在等什麼）。
- **時限做不到的**：只提醒的 hook（`agy_hook_bridge.py`）超過 60 秒會被平台直接結束，平台不會告訴對話，那一次的提醒就沒有了；`agy_guard.py`、`spec_gate_hook.py`、`seatbelt_hook.py` 這三個檔本身不見或被改壞（12-24 在真的 Antigravity 上看過：檔案有語法錯誤，平台照做），或電腦忙到 90 秒內連 Python 都起不來，平台會照做。`agy_doctor.py` 會查出檔案不見或和安裝時不同。
- **MCP 工具（6.0.0 KI-404、KI-410）**：初衷卡鎖定前，看名字分不出是不是查詢的工具先停；總監讀過說明，用 `consent.py tool <工具> 查詢 "它做什麼"` 記一次就放行。會花錢、寄出、刪除的每次都要使用者的同意。
- **在卡片（`ask_question`）上按同意，算什麼**：算使用者自己的話，下一次呼叫模型前由 `PreInvocation` 核准初衷卡，新的版次也一樣。所以這裡不需要、也不能用基板的 `spec_gate.py approve --director`：它沒有接到 Antigravity 的對話紀錄，代理執行會被 `AG_SG_SELF_APPROVE` 擋下。
- **看檢查有沒有接上（6.0.0 KI-405）**：`dw.py` 只讀 `.claude/settings*.json`，在 Antigravity 會把每個防護都說成沒接。實際有沒有接，看 `agy_doctor.py --probe-hooks`。沒接的判斷只會讓 `dw.py dispatch`、`done` 多跑幾項檢查，不會少跑。
- **擋下或要確認時附 `Allowed:`（5.0.0 KI-042）**：`agy_guard.py`、`spec_gate_hook.py` 和外掛裡的 `seatbelt_hook.py` 的每個 deny 與 ask 都寫出規則代號、原因和可以改做的事（`Allowed: …`，取自 `guard_rules.json` 的 `allowed`，agy 自己的代號 `AG53`／`AG40`／`G00`／`AG43`／`AG_PROTECT` 各有一句）；只改訊息，放行的呼叫照舊放行、不加字。
- **代理自己的 brain 檔案照常可寫（5.0.0）**：`AG43` 以前擋下 `~/.gemini/antigravity/` 底下所有寫入，連代理自己的 `task.md`、`implementation_plan.md`、`walkthrough.md`、`scratch/` 和沒開資料夾時的預設工作區 `~/.gemini/antigravity/scratch/` 都寫不了（各種模式都一樣）。現在這些照常可寫；hook、外掛、`.agent/rules/` 檔案（在 scratch 裡也一樣）和 Antigravity 自己的設定與紀錄（`mcp_config.json`、`conversations/`、`knowledge/`、brain 的 `.system_generated/`、`~/.gemini/config/`）照舊擋下。規則的目的、反例和合法出口寫在 `agy_guard.py` 的 `BLOCK_RULES`。
- **代理可以刪自己暫存夾裡的東西（6.0.0，KI-369）**：`brain/<這個對話>/scratch/` 裡、宿主紀錄看得到是這個對話建立的檔案和資料夾，代理可以自己刪，不必請清理者；還不存在的路徑也可以。裡面只要有一個檔案沒有建立紀錄（例如腳本產生的、搬進來的），就照一般刪檔先問使用者。照擋的有：`scratch/` 整個刪、別的對話、連到外面的連結、同一行還刪別的東西、刪之前同一行先搬東西進去、相對路徑加 `cd`。
- **代理不能改自己的規則檔和設定（`AG40`，5.0.0 KI-207、KI-217）**：基板 `G40` 保護 Claude Code 的設定和任何一層的 `CLAUDE.md`，`AG40` 是 Antigravity 版：任何一層的 `GEMINI.md` 和 `AGENTS.md`（`~/.gemini/`、工作區、子資料夾、`templates/`；Codex 把 `AGENTS.md` 當常駐規則檔，agy 也會讀）、`~/.gemini/settings.json`（和工作區的 `.gemini/settings.json`）、`~/.gemini/antigravity-cli/settings.json`（裡面的 `statusLine` 每一輪都會執行）。用寫檔工具或 shell 寫入、搬走、刪除都算。強度跟著基板 `G40`：一般工作者在 block 模式擋下、總監跳出確認；ask 模式跳出確認、remind 模式只提醒、新手模式（`--hard-only`）放行，和 `G40` 一樣。出口：工作者把要改的內容回報總監，由總監改，`templates/AGENTS.md` 和 `templates/CLAUDE.md` 也一樣；總監改的時候平台會跳出權限提示，同意或拒絕只能由使用者按：這些檔每次開工都會載入或執行，平台也只收他本人的決定。讀這些檔、`ls ~/.gemini`、搜尋 `GEMINI.md`／`AGENTS.md`、把它複製出去、寫 repo 裡其他 `.md` 照常放行。外掛的 `seatbelt_hook.py`（`agy_guard.py` 不在時的備援）對寫檔工具做一樣的判斷。
- **宿主與工具已知限制**：
  1. Antigravity `.agents/hooks.json` 沒有 Claude Code 的 `onFailure: "block"` 欄位；若 Python 直譯器未能啟動仍受宿主制約，總監派工時用 worktree 隔離。
  2. Antigravity `PostToolUse` 現在拿得到工具原文（輸入的 `result` 欄），也能用 `overwriteResult` 整段換掉（[官方文件](https://antigravity.google/docs/hooks)；命令列版 1.5.21 起，`result` 欄 1.5.22 修好；App 和 IDE 要哪一版，官方沒寫）。本版還沒接這個做法，也沒在真的 Antigravity 上試過，所以憑證仍靠讀取前擋下：維持 **`PreToolUse` `AG53`（憑證路徑）與基板祕密類規則阻擋讀取＋`audit_log` 寫入遮罩**為主控制。
  3. 透過腳本檔內容執行的副作用與 `send_message` 續用既有子代理仍須透過 `DIRECTOR/INDEX.md`、`RESUME_STATE.md` 與 `gate_check` 核對。
  4. **`AG53` 憑證保護（5.0.0 前叫 G53；基板 5.0.0 把 G53 給了 tag 規則）擋常見讀法，不保證全部**：
     - 擋：讀檔工具；常見 shell 讀取／複製／打包／編輯器指令（含 `iconv`、`git diff --no-index`、`git hash-object`）；`ln`／`mklink`／`New-Item` 建連結；`[IO.File]::` 等 .NET 讀法；萬用字元路徑；`$HOME`、`${HOME}`、`%USERPROFILE%` 寫法；同一行設的變數（`f=~/.gemini/oauth_creds.json; cat $f`）；`find ~/.gemini -exec cat`、`find ~/.gemini | xargs cat`、`ls ~/.gemini/* | xargs cat`；`git add -f`；根目錄是／在／包住 `~/.gemini` 的 `grep_search`、`find_by_name`、`grep -r`、`rg`。檔名：`oauth_creds.json`、`.gemini` 底下的 `credentials*`、`mcp-oauth-tokens*`。
     - 放行：`list_dir`、`ls ~/.gemini` 只列檔名；在專案裡**搜尋這些字**不算讀憑證（5.0.0 KI-120）：`grep -rn "oauth_creds.json" adapters/`、`rg oauth_creds`、`git grep`、`git log -S`／`--grep=`、`Select-String -Pattern`、`findstr /c:`、`grep_search` 的 Query。`grep -f <檔>` 的 `-f` 值和被搜尋的路徑照樣當路徑比對。
     - 擋不到（照字面比對的先天限制，3.0.0 複審 P2-3）：寫進腳本檔再執行、編碼或拼接出的路徑（`'oauth_' + 'creds.json'`）、從檔案清單讀檔名（`cat list.txt | xargs cat`）、上一個指令設的變數、`ls ~/.gemini | xargs cat` 這類只給檔名的管線（在別的資料夾讀不到檔）。`google_accounts.json` 只有帳號 email、沒有權杖，不擋。憑證本身要靠使用者層權限保護。
  5. **LOCK 前唯讀白名單（`AG_SG_PRELOCK_OPTION`）只認得寫進去的旗標**：`sort`、`tree`（`-o`、`-R`）、`less`／`more`（`-o`、`-O`、`--log-file` 縮寫，以及啟動時跑 shell、編輯器或存檔的 `+` 指令：`less "+|sh"`、`+!`、`+v`、`+s`；搜尋 `+/字串` 和 `+G`、`+F`、`+100` 照常放行）、`git` 子命令和 `rg --pre` 等。白名單外的新旗標或新版程式多出的寫檔選項，要等複審發現再補；初衷卡 LOCK 後這層就不管了，危險指令改由 `agy_guard` 判斷。
  6. **外掛 `seatbelt_hook.py`**：有完整 `agy_guard.py` 時全交給它，小白模式（讀 `.agydw_setup_state.json`）一樣只擋硬規則。只有外掛單獨裝、找不到 `agy_guard.py` 時才用內建的簡化判斷：憑證路徑用一條正則比對，搜尋憑證檔名的字串（`grep -rn "oauth_creds.json" adapters/`）會被擋，`find ~/.gemini -exec cat`、`xargs` 這類間接讀法擋不到，總監要照第二節第 2 步把完整套件裝進 `DIRECTOR/`。
  7. **反引號**：命令含反引號時，`spec_gate_hook.py` 與 `agy_guard.py` 同時用 bash 與 PowerShell 規則判斷並取較嚴結果（實際執行的 shell 不一定是作業系統預設那個）。

### 基板的提醒怎麼送到（6.0.0 KI-405）

「只用模擬輸入」：用真的 hook 輸入格式在假專案跑過，沒有在 6.0.0 的 App、CLI、IDE 裡看過。模型讀得到 `PreInvocation` 和 `SessionStart` 注入的文字，是從舊版留下的對話紀錄確認的。

| 基板的提醒 | 基板什麼時候說 | 這裡怎麼送 | 狀態 |
|---|---|---|---|
| 接續檔開頭、待辦、語言、時間、開頭過期、等使用者決定的事、沒響的鬧鐘 | 開新對話、壓縮後 | `SessionStart`；壓縮後由 `PreInvocation` 重新注入 | 只用模擬輸入 |
| 換手清單對不起來（B14） | 開新對話 | 使用者說第一句話時由 `PreInvocation` 說一次（`SessionStart` 分不出子代理） | 只用模擬輸入 |
| 保管的提醒（要求清單、專案檢查、額度等，`notices.py`） | 工具呼叫前後 | `PreInvocation`，只給登記過的總監對話；壓縮後還沒處理的再送一次 | 只用模擬輸入 |
| 使用者說過、要求清單沒記到的話 | 回合結束 | 使用者說新的話時由 `PreInvocation` 說 | 只用模擬輸入 |
| 派工前、寄訊息、子代理提示、重工作的提醒、引用以前的同意（H-178M、H-181、H-182、H-185、H-185S、H-186、H-344、H-403） | 工具呼叫前 | `agy_guard.py` 排進提醒，下一次 `PreInvocation` 送出 | 只用模擬輸入 |
| 寫檔後的提醒、工作中途語言跑掉、日期沒依據、總監自己改了專案的檔（H-179、H-180D、H-183、H-355、H-400、H-420、H-455）、重複看 log（`poll_hint.py`）、外來文字像指令（`inject_scan.py`） | 工具呼叫後 | `agy_hook_bridge.py post-tool` 排進提醒，下一次 `PreInvocation` 送出；看背景工作是 `manage_task` | 只用模擬輸入 |
| 回合結束的提醒（H-176、H-177、H-180P、H-386、H-405、H-522、`stop_gate.py`、`round_check.py`、`lang_check.py`） | 回合結束 | 要擋的當場擋；只提醒的排到下一次 `PreInvocation`，也就是使用者下次說話或背景工作叫醒時 | 只用模擬輸入 |
| 使用者定過的事、他以前怎麼說這件事、像糾正過的事（`notices.told`、H-343、H-544，6.1.0） | 開新對話、使用者說話、壓縮後 | 使用者說話時和壓縮後由 `PreInvocation` 說；已經有什麼（H-544）動作前也會說，下一次 `PreInvocation` 送出 | 只用模擬輸入 |
| 動手前先看一眼：他說過同一件事、已經有很像的、一樣的工作交辦過、有沒有更好的做法（H-540、H-542、H-543、H-545，6.1.0） | 工具呼叫前 | `agy_guard.py` 第一次停下，理由就是要看的東西；同一件事再做一次就照跑 | 只用模擬輸入 |
| 開始做新東西前先看「現成的」清單（H-559，6.1.0） | 工具呼叫前 | `agy_guard.py` 排進提醒，下一次 `PreInvocation` 送出，所以會在那個檔寫好之後才到 | CLI 1.6.4 真機看過：整份送到，在寫檔的下一步 |
| 額度和暫停的提醒（`usage_line.py`、`pause_ctl.py`） | 工具呼叫前 | 同上，`agy_guard.py` 排進提醒 | 只用模擬輸入 |
| 只有總監才能開新對話（H-178S） | 開新對話前 | 沒有開新對話的工具 | 不適用 |
| 壓縮太頻繁（`COMPACT_TOO_OFTEN`） | 壓縮後 | 宿主的紀錄只有 `CHECKPOINT`，沒有壓縮前後的 token 數，算不出來 | 做不到 |
| 子代理停下時的提醒 | 子代理結束 | hook 清單裡沒有子代理結束的事件，輸入也沒有子代理編號；子代理是另一個對話，由總監看它的回報 | 做不到 |

## 四、同步與版本紀律

- `adapters/antigravity/base_sync_check.py --base <BASE_DIR>`（及 `--sync VARIANT_SYNC.md --latest <BASE>`）核對 `BASE_VERSION`、`CHANGELOG-upstream.md`、5 份覆寫 `base_sha256` 與版本同步表 `VARIANT_SYNC.md`。
- `adapters/antigravity/agy_rules_sync.py --check` 確認 `rules/director-work.md` 與 `templates/AGENTS.md` 同步且 `.agent/rules/director-work.md` + `START.md` + `BOOTSTRAP.md` + 四份必讀（+ 小白 `12a`）維持 `<= 24,576 B`。
- `agy_version.py` 強制 PEP 440 `+agy.N` 接續歷史 `-agy.K` 遞增序號（`3.0.0-agy.7` → `4.0.0+agy.8` → **`6.1.1+agy.16`**，不歸 `1`，不退回 `-agy.`）。
- 完整轉接層測試：`python -B -I -X utf8 adapters/antigravity/selftest_antigravity.py`。
- 只跑其中幾組（5.0.0 C4S，KI-264）：`python -B -I -X utf8 adapters/antigravity/selftest_antigravity.py --only 組名[,組名]`，跟基板 `tools/selftest.py --only` 一樣；打錯組名或空清單直接 exit 2，不會「跑 0 組也算過」。

## 五、4.0.0 轉接層對照（SPEC_VARIANTS_400 §1 第 3 點逐項）

| 規格項目 | Antigravity 實作／狀態 | 平台限制與替代做法 |
|---|---|---|
| **專案層預設／使用者層經 PO 在對話同意** | `agy_setup.py --apply` 僅寫 `<REPO>/DIRECTOR/`、`.agents/`、`.agent/rules/` 與 `.git/info/exclude`；`--user-snippet` 僅印出 `~/.gemini/` 片段；`--apply-user-snippet` 才寫使用者層 | 原生使用者層 `~/.gemini/config/hooks.json` 與 CLI `settings.json`：PO 在對話同意後由代理寫入，寫前備份、只合併本套件本專案的項目、寫完重讀核對 |
| **P-LANG（含 DW1）** | `director_work.json` `language`、`SessionStart`/`PreInvocation` compaction 注入 `LANG:` ＋系統時鐘 `NOW:`、`PreInvocation --lang-hook` 提示、`Stop --lang-hook` 接 `tools/lang_check.py --hook stop` | **本平台不支援 `UserPromptSubmit` hook，替代做法是於 `PreInvocation` 檢查最近一則助理回覆並以 SHA-256 去重（每則飄移回覆只提醒一次）** |
| **R-13 額度重置時間** | **Antigravity CLI**：`statusLine` JSON 官方提供 `quota.<bucket>.reset_time` / `reset_in_seconds` / `remaining_fraction`，由 `agy_usage.py --record-statusline` 寫入 `usage.json`（`source=official`）。**App 2.0 / IDE**：無本機官方檔 | **本平台 App 2.0 / IDE 不提供官方本機額度／重置時間檔，替代做法是 `agy_usage.py --reset-plan --pacific-fallback` 依美國太平洋時間午夜（含 PST/PDT 夏令時間，純 stdlib）計算並明確標成 `(推算)`（`source=estimate`）；不傳該旗標時維持 `RESET_AT: UNKNOWN` 每 30 分鐘輪詢** |
| **N10 共用規則單一來源（不用 `ruler`）** | `agy_rules_sync.py` 由基板 `templates/AGENTS.md` 單向產生 `rules/director-work.md`，部署為 `.agent/rules/director-work.md`（或 `--split-agents-md` 寫入 `<REPO>/AGENTS.md` + `@../../AGENTS.md`） | **決定不用外部 `ruler` 工具**：(1) 避免 Node/npm 外部依賴、維持純 Python stdlib 可重現驗證；(2) `.agent/rules/*.md` 缺閉合 `trigger: always_on` YAML frontmatter 會被 Antigravity 靜默略過；(3) Antigravity 會同時累計載入 `<REPO>/AGENTS.md` 與 `.agent/rules/*.md`，若用 `ruler` 雙寫會重複佔滿 24 KB 必讀鏈 |
| **DW6 總監不改專案檔** | `agy_guard.py --director-no-edit`（或 `--b7-pre-tool`）將 Antigravity 工具轉成 B7 payload 呼叫 `tools/hook_guard.py --hook pre-tool` 檢查 `DW_SESSION_ROLE=director`、`runtime.roles.director_sessions` 與 `.sessions.json`；`agy_setup.py --init-director` 在 `director_work.json` 建立 `runtime.roles` | **本平台不支援透過版本控管 `/permissions` 逐對話鎖定總監工具權限，替代做法是由 `agy_guard.py --director-no-edit` 在 `PreToolUse` 轉交基板 `hook_guard.py` 強制擋寫**（若允許總監寫 `DIRECTOR/` 內部工單可設 `runtime.roles.director_may_write`；預設 `[]` 一律交由 worker 寫檔） |
| **N1 暫停與停行程樹** | 安裝時一定帶 `agy_guard.py --pause-flag DIRECTOR/PAUSE`（檔名取自 `tools/pause_ctl.py`，5.1.0 以前寫錯成 `PAUSE.flag`）；`--pause-hook DIRECTOR/PAUSE` 另外轉呼叫 `tools/pause_ctl.py hook pre-tool`；停樹與重啟檢查直呼 `tools/pause_ctl.py procs|stop|restart`；5.0.0 起 `--pause-flag` 與 `--pause-hook` 用同一個判斷（`agy_pause_verdict`）：暫停中讀取照常（唯讀 MCP、`view_file`、唯讀 git、`search_web`／`read_url_content`／`view_content_chunk`、快速讀取工具），寫入與執行停住；使用者在對話裡說繼續，由登記為總監的對話（安裝時的 `--register-director`，不受暫停限制）跑 `pause_ctl.py off`；外掛單獨安裝（沒有本套件其他檔案）時查不到暫停 | App 2.0 / IDE 無使用者最後輸入時間檔（`runtime.restart.typing_file` 為 `null`），`pause_ctl.py restart` 依設計回報 `NOT_AVAILABLE` 而非猜測 |
| **N3 額度停工保護** | `agy_guard.py --usage-line` 轉呼叫 `tools/usage_line.py --hook pre-tool`（配合 CLI `statusLine` 產生的 `usage.json` 與 `warn_pct`/`stop_pct`/`exempt_pct`） | 若未接 CLI `statusLine` 導致無 `usage.json`，`agy_guard.py` 每個對話只說一次 `USAGE_UNKNOWN` 以免洗版；仍可用 `agy_usage.py` 追蹤對話 token |
| **N7 D01–D06 危險指令共通檢查** | `agy_guard.py --b7-pre-tool`（`agy_setup.py --danger-guard` / 一般 `--runtime-guard` 開啟）除固有 `G00`–`G57`、`AG43`、`AG53` 外，將展開的命令與 `mcp_*` 子呼叫一併送交 `tools/hook_guard.py --hook pre-tool` 擋下 `D01`–`D06` | `--beginner` 維持 `--hard-only`（只擋硬性規則，保留 P1-2 分級）；但不可逆的 `D01`–`D03`（強制推送、`reset --hard`、`git clean`）與 `G01` 在小白模式照擋，`D04`–`D06` 不強加 |
| **N13 / N16 / N17 / R-05 停工門檻** | `agy_hook_bridge.py stop-check` 依序串接 `--lang-hook`（`lang_check --hook stop`）、`--stop-gate`（`stop_gate --hook stop`）、`--round-guard`（`round_check --hook stop --across <DIRECTOR>`），再加上 `G6` `RESUME_STATE` 新鮮度 | 遇任一阻塞條件回傳 `{"decision": "continue", "reason": ...}`（均受 `continuationActive` / `stop_hook_active` 去重保護，不造成無限迴圈）。改完東西、只在背景開始驗證就收工，照樣停一次（KI-638）：收工當下沒有地方把「還在跑」顯示給使用者看；結束而且成功就不停 |
| **B7 共通 Hook 與 N11 規則載入紀錄** | 全部透過 `tools/_runtime.py` 與 `--hook-format json` 轉接；`agy_hook_bridge.py session-start` 依 `runtime.rules_load` 呼叫 `tools/doctor.py --rules-load-record` 記錄 session 與合規規則檔 | **本平台不支援獨立 `InstructionsLoaded` hook 事件，替代做法是在 `SessionStart` 檢查工作區規則與閉合 YAML `trigger:` 後寫入 `rules_load.jsonl` 與 `sessions.jsonl`（由 `doctor.py --rules-load` 核對）**；子代理實際載入時機標為 `NOT_VERIFIED` |
| **N18 PERF / FUNC 鎖** | 專案重載測試與建置直接呼叫基板 `tools/dwlock.py acquire --kind perf|func`（含 `legacy_mkdir` 舊鎖相容）並在 `finally` 立刻釋放 | 本平台無內建跨派工硬體獨占鎖，由基板 `dwlock.py` 單一機制承接 |
| **P-PLAIN / P-RESEARCH / R-09 / N12** | 純規則與閘門／發版工具檢核（`lang_check --plain`、`scope_check`、`gate_check`、`safety_gate`），無需平台專屬轉接；僅規則檔與文件照基板引用 | （無額外轉接程式；`PostToolUse` 的 `overwriteResult` 遮罩還沒接，見已知限制第 2 點） |

### `NOT_VERIFIED` 清單（受限離線實機環境）

0. 6.0.0 的提醒和同意紀錄：用真的 hook 輸入格式在假專案跑過，沒有在 6.0.0 的 App、CLI、IDE 裡實測。`PreInvocation` 注入的文字模型讀得到，是從舊版在 App 和 CLI 留下的對話紀錄確認的；IDE 沒有紀錄可查。工具放行時附的 `reason` 和 hook 的 stderr，模型看不看得到：未確認。
   6.0.0 後來加的也一樣只用模擬輸入：先問使用者的事、檢查壞掉時的判斷、`manage_task` 重複看的提醒、換手清單、壓縮後重送、回合結束看對話裡做過什麼。退回 5.1.0+agy.12 用真的安裝程式在臨時資料夾跑過一次。

1. Antigravity App 2.0 / IDE 實機介面視窗觸發 `.agents/hooks.json`（`SessionStart`、`PreInvocation`、`PostToolUse`、`Stop`）的端到端事件派送與 subagent 獨立規則載入：已透過 `fixtures/agy_hook_payloads.json`、`selftest_antigravity.py` 與 `agy_doctor.py --probe-hooks` 實跑所有 hook 腳本，live UI 事件觸發仍待實機對話審核（`NOT_VERIFIED`）。
2. Antigravity CLI 真實執行的 `statusLine` JSON 輸出格式：依官方文件 `cli/statusline.md` 實作 `quota.<bucket>.reset_time` / `reset_in_seconds` / `remaining_fraction` 解析與驗證；真實 `agy` binary live `statusLine` 輸出待連線實機確認（`NOT_VERIFIED`）。

## 六、從根 README 移來的細節（5.0.0 KI-066：必讀鏈留 2 KB）

### 拿掉（NOT_PORTED）

不刪基板檔；Antigravity 沒有的功能這樣替代（逐項見第五節）：
- 無 `UserPromptSubmit`／`InstructionsLoaded`／`autoCompactWindow`：改 `PreInvocation` 提醒、SessionStart 記規則載入、`CHECKPOINT` 重注。
- App 2.0／IDE 無官方額度檔：CLI 讀 `statusLine`，App 用 `--pacific-fallback` 標 `(推算)`。
- `PostToolUse` 換掉輸出的做法還沒接：現在用 `PreToolUse` 擋讀＋`audit_log` 遮罩。

### 檔案地圖各檔內容

`START.md` 的檔案地圖只寫何時讀；各檔講什麼：

| 檔案 | 內容 | 何時讀 |
|---|---|---|
| `START.md`、`PURPOSE.md`、`BOOTSTRAP.md` | 入口、初衷（改前必讀）與開局 | 第一次／談需求前 |
| `docs/01_roles_authority.md` | 角色邊界與兩次失敗寫原因 | **每輪必讀** |
| `docs/03_communication.md` | 白話回報、先收集待決再處理 | **每輪必讀** |
| `docs/06_resume_lossless.md` | `RESUME_STATE`、`INDEX.md`、`handoff.py` | **每輪必讀** |
| `docs/08_safety_rules.md` | PO 核准、git 與憑證禁區 | **每輪必讀** |
| `docs/12a_before_brief.md`、`docs/12_chat_to_product.md` | 小白問答起手式與初衷卡 | 談需求 |
| `docs/02_work_orders_gates.md`、`docs/07_quality_gates.md` | 工單、驗收與盲審、常識閘門、修正上限、第 5a 節領域審查 | 派工／審查 |
| `docs/04_quota_efficiency.md`、`docs/05_models_effort.md` | 額度（R-13）與模型等級 | 設定／開線 |
| `docs/06b_on_demand_procedures.md`、`docs/09_memory.md`、`docs/10_lessons_learned.md` | 恢復與待機重開、記憶上限、教訓 | 按需／每週 |
| `docs/13_bootstrap_details.md`、`docs/14_user_guide.md` | 建置細節與使用說明 | 按需查閱 |
| `docs/15_upgrading.md` | 變體同步與升級指引 | 升級時 |
| `docs/11_claude_desktop.md` | Claude 版桌面參考 | 對照參考 |
| `adapters/antigravity/`、`tools/`、`templates/` | 轉接層、基板工具與範本 | 安裝／查驗 |

## 七、5.0.0 跟上基板的項目（C4V）

- **規則檔改動自動記錄（KI-161）**：`agy_audit.py hook-append`／`build` 在寫檔工具改了 `GEMINI.md`、`AGENTS.md` 或 `.agent/rules/*.md`、`.agents/rules/*.md` 後，多記一行 `kind=rule_change`（檔案和輸入雜湊，不記內容）。只記錄，不擋。
- **額度去向報告（KI-190）**：`python -B -I -X utf8 DIRECTOR/tools/quota_report.py --reader DIRECTOR/adapters/antigravity/agy_reader.py --transcript <~/.gemini/antigravity/brain/<對話 id>>`。限制：Antigravity 的子代理是另一個對話資料夾，報告分不出主對話和子代理；各對話各自傳 `--transcript`。原本的 `agy_usage.py` 照舊可用。
- **派工（KI-138、159、160、189）**：外掛 `dw-dispatch` 技能和 `dw-worker` 寫明交件只用最後一則回覆、worktree 用絕對路徑；工單要有 C0、「程式／AI」、「測試計畫」（基板 `templates/WORK_ORDER.md`、`gate_check.py`）。
- **規則提醒（A8、KI-178）**：Hook 會把基板 rule_hints 的提醒（HINT 行）交給代理，只提醒、不擋。H-178S（只在 PO 說話那一輪開新對話）在 Antigravity 不適用：沒有開新對話的工具。
- **醒來不自動開回對話（A3）**：agy 不設 `wake_os.open`。Antigravity IDE 沒有能從作業系統安全接回對話的指令，自動開回等於替 PO 開新的一輪（KI-178 要防的事）；基板只記 fired。回到對話、說一句話這一步只能由使用者做，因為平台沒有讓程式接回對話的入口。
