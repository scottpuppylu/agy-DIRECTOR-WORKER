# 15 升級規則包

## 規則

### 什麼時候升級（4.0.0，R-09）

- `python -I -X utf8 tools/doctor.py --version-lag --repo <專案> --upstream <owner>/<repo>`（或在 `director_work.json` 寫 `"version_lag": {"repo": "<owner>/<repo>"}`）比對專案記的規則包版本（`VERSION` 或 `INSTALL_MANIFEST.json`）和最新發布版。它用 `gh api` 只讀最新 Release；沒有 `gh`、沒網路時印 `VERSION_LAG: UNKNOWN`，不算失敗。
- 只比 `<MAJOR>.<MINOR>`：變體版 `4.0.0+cld.2`（舊寫法 `3.0.0-cld.2`）和基板同一版號算同一版。
- `WARN`（同一個 MAJOR 落後 2～3 個 MINOR，或落後 1 個 MAJOR）：下一個里程碑升級。
- `FAIL`（落後 4 個 MINOR 以上、新的 MAJOR 已到 .4 以後、或落後 2 個 MAJOR 以上）：下一張工單先升級；使用者正在等的急件可以先做完，寫明什麼時候升。
- 每週複查時跑一次（`docs/04`「週期性複查」）。

### 怎麼升級

1. 一次只升一個版本，不跳版：照 CHANGELOG 由舊到新，一版做完、檢查過，再做下一版。
2. 每一版先讀 CHANGELOG 的「行為改變」和「遷移」，和 `docs/10` 這一版新增的教訓；照「遷移」一步一步做。
3. MAJOR 升級：「遷移」寫的步驟全部做完才算升級；做不到的列進 `DECISION_REGISTER.md` D 節，標 PO 要不要接受。
4. 換成新版檔案後先跑 `python -I -X utf8 tools/migrate_check.py --project <專案>`（5.1.0，KI-332）：只讀，列出總監檔、工單、設定裡還用舊寫法的地方和每一項怎麼改。看過沒問題再加 `--write`，它先備份再改標 `auto` 的項目；標 `manual` 的自己改。
5. 每一版做完跑：`tools/doctor.py`、`tools/selftest.py`（5.1.0 起在專案裡只驗安裝，一分鐘內；加 `--quick` 再跑基本測試，一兩分鐘；兩種都不能當發版證據）、專案的 guard_check。都過了，在 `DIRECTOR_OPERATING_RULES.md` 改版本號和 commit（5.1.0 起 `install.py` 以 `~ OLD_VERSION <檔>:<行>` 列出還寫著舊版號的規則檔，照單改完），在 `DECISION_REGISTER.md` B 節記一列。

### 6.0.0：這次要看的（KI-347、KI-351、KI-372）

- 5.1.0 時手動放的臨時檢查 `DIRECTOR/tools/local_checks/request_ledger.py` 已經內建，留著不會重複提醒，`install.py` 會印 `~ OLD_COPY` 列出它。確認檔頭寫著 `5.1.0 interim check (KI-347`，就把它移到 `_trash_pending/` 交給清理員；沒有這一行的是專案自己的檢查，不要動。
- `DIRECTOR/REQUESTS.md` 由安裝建立空表，已經有的不會改。升級後把還沒做完的使用者要求補記進去。
- 總監（不是使用者）看一次專案的功能開關寫在哪裡。在程式碼或啟動檔裡的，填進 `director_work.json`（KI-374），例如 `"requests": {"switch_patterns": [{"match": "OptIn\\(\"([^\"]+)\"\\)", "files": ["src/**/*.cs"]}]}`；真的沒有就填 `[]`。沒填，`install.py` 和檢查會一直提醒沒有查。
- 第一次跑 `request_ledger.py check` 可能列出很多舊的未提交檔和開關：一次在成果表或 `switches_ok` 寫完處置，之後只會列新的。
- 使用者以前在對話裡的同意不會自動帶過來。要執行推送、刪除時，同一個對話、東西沒變過的，總監用 `consent.py grant` 記一次原來那則訊息；他說過以後不用問的，找到那句原話登記成長期；其他的要再確認一次。
- 收尾檢查只看做過什麼：改過成品卻沒有跑過、看過，停一次。6.2.0 起不再從用字猜「說做完了」和「轉述使用者的話」，設定裡的 `done_claim`、`po_source_strict` 留著不影響。
- 不用規格閘門的（`tools_not_used` 寫 `spec_gate`）：平台掛鉤照樣擋。開工前照 KI-286 用他的原話記一次關閉（`migrate_check.py` 會列出）；找不到先問他。
- 收工檢查要只提醒的：找到他那句話，跑 `consent.py grant --always --message 編號 -- stop-gate-remind`；沒記就和以前一樣。
- 換上檔案後，`install.py` 會印 `NEXT`：照印出來的那一行重跑設定，掛鉤和設定才是新版的。專案自己加的掛鉤不會被換掉或刪掉；以前照說明手動加的 `poll_hint.py` 掛鉤，看的工具會改成新的範圍，專案自己訂過範圍的不動（KI-426）。
- 專案有自己的檢查（`tools/local_checks/`）時，裝完會自動試跑一次。跑不起來只列出來，不影響安裝。
- 沒有已知問題總表、防重犯索引的，安裝時建空的（`KNOWN_ISSUES.md`、`ANTI_REPEAT_INDEX.md`），不然 `gate_check.py --final` 會停。已經有的、在 `project_rules` 寫明放在別處或不用的，都不動。

### 升級時問一次（6.0.0，KI-360、KI-422）

只有使用者能決定的事，`install.py` 裝完印成一份 `ASK_USER`，總監用一則訊息問完：

- 壓縮門檻還是 DW 以前寫的 25 萬：要不要改成 40 萬。使用者自己訂的別的數字不問也不動；平台沒有這個設定的不問。
- 專案關掉的檢查（`danger.off`、`hints.off`、`project_rules` 寫 `off` 的等）：要不要繼續關著。推送和刪除在 6.0.0 關掉也會先問使用者，清單上會寫。
- 「停下前先檢查」（`stop_gate.py`）還沒接的專案：要不要接上。只在升級時問這一次，不接照常能用，之後不再問。說要接，就照印出來的 `NEXT` 跑一行，只加這一個掛鉤，其他設定不動。

他回答後，`migrate_check.py --project <專案> --answer <項目>=keep|change --words "他的原話"` 記進 `DIRECTOR/UPGRADES.md`；`change` 會先備份再改 `director_work.json`。沒回答不用等，照他原本的設定，紀錄寫「還沒回答」。同一件事答過就不再列。

### 升級到一半斷掉，或要退回 5.1.0（6.0.0，KI-422）

- 斷掉（關機、程式被結束）：再跑一次同一個 `install … --execute` 就好。它認得出上一次是誰、那個程式已經不在，先把舊檔放回去再重裝，印 `~ RECOVERED`。還在跑的安裝不會被搶，印 `BUSY`。
- 換資料夾的那一瞬間（兩次改名之間）斷掉，專案裡暫時沒有工具，每個掛鉤都會擋。這時從規則包的資料夾、在專案外面的終端機跑同一個指令。
- 退回：照安裝時印的那一行 `~ BACK` 跑，平台的部分也會一起退；每個平台的那一行不一樣，不要自己打。先拿掉 `--execute` 會列出要改什麼。
  那一行弄丟了：在 6.0.0 規則包的資料夾跑下面這一行，它不改任何東西，只把完整的 `~ BACK` 再印一次。
  ```text
  python -I -X utf8 tools/install.py rollback --to <專案>/DIRECTOR/tools
  ```
  - 工具換回升級時留的備份，由 5.1.0 自己的設定程式重寫掛鉤。備份不在了，加 `--rules <5.1.0 規則包的資料夾>`。專案的 git 資料夾不在 `DIRECTOR` 旁邊時加 `--repo <那個資料夾>`。
  - 專案的檔案、自己的掛鉤和檢查、壓縮門檻都不動。6.0.0 才有的紀錄（`REQUESTS.md`、`UPGRADES.md`、新格式的工單、使用者同意的紀錄）全部留著，5.1.0 不讀，會列出來。
  - 登記過「以後都不用問」的同意會停用，因為 5.1.0 沒有這個功能。再升上來時會列出，總監讀過那句原話，重新登記才算。
  - 有好幾份備份時，用最後做的那一份：備份裡的 `BACKUP_ORDER.json` 記著第幾份，不看時間和資料夾名稱。5.1.0 以前做的備份沒有這個檔，照樣能用，排在後面。
  - 只會改 Claude Code 的設定檔。Codex、Antigravity 等平台的掛鉤指到舊版沒有的程式時會列成 `~ HOOK_LEFT`，用那個平台版本自己的安裝步驟重寫。
  - 規則檔裡寫 6.0.0 的行會列成 `~ OLD_VERSION`，規則包（文件）的資料夾也要換回 v5.1.0。
  - 退回途中斷掉，再跑一次同一行。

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
- 基板的問題在基板修，再同步到各平台版，不只在平台版補；只有平台自己的問題才在平台版修。各補各的，會變成好幾份不一樣的修法。
- 為什麼：L-400-05，變體抄了別的變體或基板的舊做法，原處更新後沒跟上；沒有固定的檢查，交叉盤點才發現基板和變體互相落後。

### 變體版號標記改用 `+`（4.0.0，B8a）

- 新格式 `X.Y.Z+<平台>.N`（例 `4.0.0+cld.2`），合 PEP 440；舊的 `X.Y.Z-<平台>.N` 不合 PEP 440，但 DW 的工具照樣讀。
- 排序：`4.0.0-cld.1` < `4.0.0` < `4.0.0+cld.2` < `4.0.0+cld.14` < `4.0.1`。同一個平台的序號跨新舊標記接著算。
- 遷移一行：下一次發版把 `VERSION` 和 CHANGELOG 最上面的版號改成 `+`，序號照舊加 1；已經發出去的舊 tag 不用改。
- 讀版號的工具：`release.py`（排序、序號、repo 說明）、`base_sync_check.py`（`VERSION` 檢查和 `--sync`）、`readme_check.py`（系列表；6.1.0 起表裡連到發行頁，不手寫版號）、`doctor.py --version-lag`（落後幾版）都收兩種。

### copier 評估

結論：基板和變體之間不採用 copier；使用者專案可以選用（`tools/README.md`〈推薦工具清單〉）。理由在 `CHANGELOG.md`〈copier 評估〉。

- 追蹤：copier 再評估的時機 = 基板要改成「從範本產生變體」的那一版，或 `base_sync_check.py --sync` 的覆寫表超過 30 列時；到時重寫這一節，這一行不能刪（KI-074，AR-012）。

### 4.0.0 遷移（行為改變：N10、N13、DW6）

從 3.x 升上來才要看：`CHANGELOG.md`〈遷移細節：3.x 升到 4.0.0〉。總監只派工和審查的設定（`director_may_write` 建議放 `"**/DIRECTOR/**"`）也在那裡。

## 版號規則

基板 `X.Y.Z`；變體 `X.Y.Z+<標籤>.N`，序號接續前一版，不歸 1；舊 `-` 版號仍有效。

## 跨變體借用

無：已併進基板（`CHANGELOG.md` 3.0.0）。

## 為什麼

- 一次一版才能逐版驗證。
