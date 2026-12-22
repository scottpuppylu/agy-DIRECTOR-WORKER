# 15 升級規則包

## 規則

### 什麼時候升級（4.0.0，R-09）

- `python -I -X utf8 tools/doctor.py --version-lag --repo <專案> --upstream <owner>/<repo>`（或在 `director_work.json` 寫 `"version_lag": {"repo": "<owner>/<repo>"}`）比對專案記的規則包版本（`VERSION` 或 `INSTALL_MANIFEST.json`）和最新發布版。它用 `gh api` 只讀最新 Release；沒有 `gh`、沒網路時印 `VERSION_LAG: UNKNOWN`，不算失敗。
- 只比 `<MAJOR>.<MINOR>`：變體版 `4.0.0+cld.2`（舊寫法 `3.0.0-cld.2`）和基板同一版號算同一版。
- `WARN`（同一個 MAJOR 落後 2～3 個 MINOR，或落後 1 個 MAJOR）：下一個里程碑升級。
- `FAIL`（落後 4 個 MINOR 以上、新的 MAJOR 已到 .4 以後、或落後 2 個 MAJOR 以上）：下一張工單先升級，再做別的。
- 每週複查時跑一次（`docs/04`「週期性複查」）。

### 怎麼升級

1. 一次只升一個版本，不跳版：照 CHANGELOG 由舊到新，一版做完、檢查過，再做下一版。
2. 每一版先讀 CHANGELOG 的「行為改變」和「遷移」，和 `docs/10` 這一版新增的教訓；照「遷移」一步一步做。
3. MAJOR 升級：「遷移」寫的步驟全部做完才算升級；做不到的列進 `DECISION_REGISTER.md` D 節，標 PO 要不要接受。
4. 換成新版檔案後先跑 `python -I -X utf8 tools/migrate_check.py --project <專案>`（5.1.0，KI-332）：只讀，列出總監檔、工單、設定裡還用舊寫法的地方和每一項怎麼改。看過沒問題再加 `--write`，它先備份再改標 `auto` 的項目；標 `manual` 的自己改。
5. 每一版做完跑：`tools/doctor.py`、`tools/selftest.py`（5.1.0 起在專案裡只驗安裝，一分鐘內；加 `--quick` 再跑基本測試，一兩分鐘；兩種都不能當發版證據）、專案的 guard_check。都過了，在 `DIRECTOR_OPERATING_RULES.md` 改版本號和 commit（5.1.0 起 `install.py` 以 `~ OLD_VERSION <檔>:<行>` 列出還寫著舊版號的規則檔，照單改完），在 `DECISION_REGISTER.md` B 節記一列。

### 5.2.0：這次要看的（KI-347、KI-351、KI-372）

- 5.1.0 時手動放的臨時檢查 `DIRECTOR/tools/local_checks/request_ledger.py` 已經內建，留著不會重複提醒，`install.py` 會印 `~ OLD_COPY` 列出它。確認檔頭寫著 `5.1.0 interim check (KI-347`，就把它移到 `_trash_pending/` 交給清理員；沒有這一行的是專案自己的檢查，不要動。
- `DIRECTOR/REQUESTS.md` 由安裝建立空表，已經有的不會改。升級後把還沒做完的使用者要求補記進去。
- 總監（不是使用者）看一次專案的功能開關寫在哪裡。在程式碼或啟動檔裡的，填進 `director_work.json`（KI-374），例如 `"requests": {"switch_patterns": [{"match": "OptIn\\(\"([^\"]+)\"\\)", "files": ["src/**/*.cs"]}]}`；真的沒有就填 `[]`。沒填，`install.py` 和檢查會一直提醒沒有查。
- 第一次跑 `request_ledger.py check` 可能列出很多舊的未提交檔和開關：一次在成果表或 `switches_ok` 寫完處置，之後只會列新的。
- 使用者以前在對話裡的同意不會自動帶過來。要執行推送、刪除時，總監用 `consent.py grant` 記一次原來那則訊息就好，不用再問使用者。
- 收尾檢查不再擋「說完成」和「使用者說過」這兩種字面判斷，改成提醒；交件的檢查（`gate_check.py --final`、`--report`、`delivery.py`）照樣擋。設定裡的 `po_source_strict` 不再有作用，可以拿掉。

### 升級後檢查

- 防護沒有變弱：guard_check 每一項都還在，hook 和設定沒有被拿掉（`tools/setup_check.py`）。
- 必讀鏈大小還在上限內：`tools/memory_size_check.py --chain`。
- 專案自己的覆寫（改過規則包的地方）還有效，沒有被新版蓋掉；變體用 `tools/base_sync_check.py` 看 `OVERRIDE_STALE`。
- 舊的用語、舊的欄位名稱沒留在專案的規則檔和範本裡（照 CHANGELOG「行為改變」逐項搜尋）。
- `tools/migrate_check.py --project <專案>` 最後一行的 `auto=0`（5.1.0）；剩下的 `manual` 每一項都看過，補的 `<待填：migrate_check>` 都填了。
- `RESUME_STATE.md` 寫的機制和 `GUARDS.md` 的清單對得上。
- 每週量測真的有在跑：`BASELINE_METRICS.md` 最近一次的日期在 7 天內，沒有就先補量一次。

### 變體跟上基板（4.0.0，B8a，L-400-05）

- 變體在 repo 根目錄放 `VARIANT_SYNC.md`（範本 `templates/VARIANT_SYNC.md`）：跟哪一版基板（`BASE_VERSION`）、凍結的基板 commit（`BASE_COMMIT`）、最多可以落後幾個 MINOR（`MAX_BEHIND_MINOR`，預設 1），和改過的基板檔（〈覆寫〉表）。
- 檢查：`python -I -X utf8 tools/base_sync_check.py --sync --latest <最新基板版號或資料夾>`。落後幾版由工具現算（`LAG` 行），不手寫。
  - `SYNC_LAG`：最新基板多出的 MINOR 超過設定值，或多一個 MAJOR 以上。下一個里程碑先對齊基板。
  - `SYNC_STALE`：表上的 `BASE_VERSION` 和 `BASE_VERSION` 檔不一樣；對齊後忘了改表。
  - `SYNC_OVERRIDES`：〈覆寫〉表和 `BASE_SYNC.json` 的 `overrides` 對不上（少列或多列）。
  - `SYNC_FIELD`：`BASE_COMMIT` 沒寫或不是 7～40 位 hex。
  - `VERSION_MARK`：變體的 `VERSION` 還用舊標記 `-<平台>.N`。
  - 以上都是 WARN（exit 0）；加 `--strict` 變成 exit 1，可以接在發版前。表讀不到、版號讀不懂、沒給 `--latest` 是 INVALID（exit 2），不會當成通過。
- `--sync` 和原本的 `--base` 逐檔比對可以一起跑，結果取比較差的那個。
- 為什麼：L-400-05，變體抄了別的變體或基板的舊做法，原處更新後沒跟上；沒有固定的檢查，交叉盤點才發現基板和變體互相落後。

### 變體版號標記改用 `+`（4.0.0，B8a）

- 新格式 `X.Y.Z+<平台>.N`（例 `4.0.0+cld.2`），合 PEP 440；舊的 `X.Y.Z-<平台>.N` 不合 PEP 440，但 DW 的工具照樣讀。
- 排序：`4.0.0-cld.1` < `4.0.0` < `4.0.0+cld.2` < `4.0.0+cld.14` < `4.0.1`。同一個平台的序號跨新舊標記接著算。
- 遷移一行：下一次發版把 `VERSION` 和 CHANGELOG 最上面的版號改成 `+`，序號照舊加 1；已經發出去的舊 tag 不用改。
- 讀版號的工具：`release.py`（排序、序號、repo 說明）、`base_sync_check.py`（`VERSION` 檢查和 `--sync`）、`readme_check.py`（系列表）、`doctor.py --version-lag`（落後幾版）都收兩種。

### copier 評估（5.0.0；4.0.0 決定先不用、下一版再評估）

- 結論：**基板和變體之間不採用 copier；使用者專案可以選用**（`docs/06b` 推薦工具表那一列）。
- copier（MIT，https://copier.readthedocs.io/ ）做的事：從一個範本 repo 產生專案，`.copier-answers.yml` 記下用的範本版本和回答；`copier update` 依範本的 git tag（PEP 440 排序）重算舊版和新版的差，套到專案上，衝突留成衝突標記或 `.rej` 檔。
- 不用在基板→變體的理由：
  - 變體是完整的 repo，不是從範本產生的：基板沒有 `copier.yml` 和 Jinja 範本檔，要用就得把基板改寫成範本，所有工具和文件的路徑都會變。
  - 變體跟上基板靠 `VARIANT_SYNC.md`＋`base_sync_check.py --sync`（落後幾版、覆寫表）和逐檔比對；copier 的 update 不知道「這個檔是變體刻意改過的」，覆寫表要另外維護，等於兩套。
  - DW 的工具只用 Python 標準庫；copier 要另外安裝（pipx／uv），不能當必要條件。
- 可以用的地方：使用者自己的專案如果是從某個範本產生、之後要跟著範本升級，用 copier 比手動合併好；DW 的版號從 4.0.0 起合 PEP 440（`+cld.N`），copier 排得出順序。
- 追蹤：copier 再評估的時機 = 基板要改成「從範本產生變體」的那一版，或 `base_sync_check.py --sync` 的覆寫表超過 30 列時；到時重寫這一節，這一行不能刪（KI-074，AR-012）。

### 4.0.0 遷移（行為改變：N10、N13、DW6）

這三項是 BREAKING：照舊的做法，新版的檢查會不過或被擋。

1. **共通規則搬到 `AGENTS.md`（N10）。**
   - 專案 `CLAUDE.md`（或 `CLAUDE.local.md`）裡的「總監制（Director mode）」段落，整段搬到專案根目錄的 `AGENTS.md`，照新的 `templates/AGENTS.md` 對一次；`AGENTS.md` 已經有內容就貼在最上方，原內容一字不刪。
   - 只有 Claude Code 才有的那一行（新 worktree 先跑 `setup_project_settings.py`）留在 `CLAUDE.md`。原段落的位置換成新的 `templates/CLAUDE_PROJECT_SECTION.md`：標題、一行 `@AGENTS.md`、平台專屬的那一行。`@AGENTS.md` 不要放進 ``` 區塊或行內 code，放在那裡不算匯入。
   - 檢查：`tools/memory_size_check.py --chain <必讀鏈> --rules-file CLAUDE.md` 要印出 `CHAIN AGENTS.md [imported by CLAUDE.md]`，最後一行有 `imports=1`，總量在上限內。`tools/doctor.py` 不再印 `LANG_MISMATCH CLAUDE.md`（語言行寫在匯入的 `AGENTS.md` 裡也算）。
   - 原生讀 `AGENTS.md` 的平台不用再複製一份。要從一份來源產生各平台的規則檔，見 `docs/06b`〈推薦工具清單〉的 ruler、rulesync。
2. **說完成要附實際輸出（N13）。** `gate_check.py --report`：RESULT 寫 PASS，報告卻沒寫到真的存在的檔案（log、證據紀錄、截圖），也沒貼 ``` 指令輸出，就不過（`RESULT PASS with no real output`）。`stop_gate.py --hook stop`：回覆說做完了卻沒附輸出，擋一次，之後只提醒（5.2.0 起一律只提醒）。舊報告重跑 gate 會不過：補上證據路徑或輸出段。stop hook 這一項可以用 `runtime.stop_gate.done_needs_output: false` 關掉，要寫進 `DECISION_REGISTER.md` 並說明原因。
   - B9a 起 stop hook 這樣判斷：問句、「完成一半」、「completed; next ...」這類還沒做完的句子不算說完成（5.1.0 起計畫、條件、引號裡的字、表格標題列也不算）。``` 輸出段要對得上這一輪真的跑過的輸出（平台有給對話紀錄時，段裡至少一行要出現在紀錄的工具輸出裡）；寫到的檔名要是這一輪寫的（修改時間在這一輪開始之後；沒有對話紀錄時用 `runtime.stop_gate.output_fresh_s`，預設 3600 秒），或是一份證據紀錄（含 command、exit_code、artifacts 的 JSON）。只寫一個本來就在的檔名（例如 README.md）不算。
3. **總監只派工和審查（DW6）。** 這一條是給**採用 DW 的專案**設的，不是給建 DW 規則包的人。
   - 用平台的權限設定拿掉總監 session 的改檔權限（怎麼設由各平台變體寫；基板不寫死平台）。
   - 再加一道 DW 的擋下規則：在 `director_work.json` 的 `runtime.roles` 標出總監：`director_sessions` 列總監 session 的 `session_id`，或在總監 session 的環境變數 `DW_SESSION_ROLE` 設 `director`（變數名和值可用 `identity_env`、`director_value` 改）。總監自己的狀態檔、工單、決策登記要能寫，放進 `director_may_write`（例如 `"**/DIRECTOR/**"`）。
   - 把 `tools/hook_guard.py --hook pre-tool --config <director_work.json>` 接到平台「呼叫工具前」的事件。總監寫其他檔或跑會改 repo 的 git 指令：`DIRECTOR_WRITE_BLOCKED [DW6] ...`（exit 2）；worker 照常。
   - B9a 起 DW6 的細節：
     - 只算會改東西的 git：config、update-ref、notes、gc、fetch、replace 等也算寫入；只讀的寫法照常通過（branch／tag 不帶參數或只帶列出選項、stash list／show、worktree list、config --get／--list、notes list／show、show-ref 等）。
     - mkdir、patch 也算寫入；`write_tools` 可以寫萬用字元（預設含常見的 MCP 寫檔工具，例如 `mcp__*__write*`），專案用到別的 MCP 寫檔工具要自己加。
     - subagent 不算總監：平台在 subagent 裡觸發 hook 時會帶 `agent_id`，有這個欄位就不當總監。來源是 Claude Code 官方 hooks 文件（https://code.claude.com/docs/en/hooks），`agent_type` 在主 session 用 `--agent` 時也會出現，所以只看 `agent_id`。
     - 擋不到：用直譯器寫檔（`python -c`、`node -e`）、執行腳本檔、`curl -o`／`curl --output`／`wget -O`／`Invoke-WebRequest -OutFile`、`tar`／`unzip`／`Expand-Archive`、git alias。這些要靠平台的權限設定擋（5.0.0 KI-106：完整清單在 `tools/README.md`「hook 擋不到的寫檔」）。
   - B4 的輪數上限（跨工單第 4 輪要先有根因研究）是 ERROR：專案的 guard_check 要跑 `round_check.py --across 舊 新…`（RESUME_STATE 檔或資料夾，舊的在前），只看單一工單查不到跨工單的累計。

## 為什麼

- 落後太多版再一次升級，行為改變疊在一起，出問題時分不出是哪一版造成的；一次一版才能逐版驗證。
- 版本落後的提醒放進每週複查，才不會等到出事才發現自己用的是舊規則。
