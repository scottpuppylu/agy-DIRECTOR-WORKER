# 已知問題總表

一個版本只有一張已知問題總表。計畫、提案、CHANGELOG 的「延後」段都以這裡的 ID 為準（5.0.0）。

- **負責工單**：只能寫工單編號（例如 `WO-12-03`）。人名、「之後」、「待查」、空白都不算，檢查器擋 `KI_UNOWNED`／`KI_OWNER_NOT_WO`。
- **狀態**只有三種：
  - `open`：還沒做完。括號裡可以加說明，例如 `open（等決定）`，仍算 open。
  - `done-with-evidence`：證據欄至少一項找得到的證據：commit hash、測試名稱、實跑紀錄檔路徑或 CI run id。有 repo 時，commit 要真的在 repo 裡，而且要改到這一列提到的檔（或計畫裡這張工單「可能動到的檔」）。
  - `reset-to-open`：原本標完成但找不到證據，退回未完成，工單照樣要做完並補證據。
- 「不做」「等資料」「延後」**不是**結案狀態。要延後，列仍是 `open`、仍掛工單，在計畫寫理由；真的不做，證據欄要寫決定編號（例如 `DD-12`），否則檢查器擋 `KI_CLOSED_NO_DECISION`。
- 修好的列，證據欄要寫回歸測試名稱（`test_ki_<編號>_<短名>`），並登記在 `tools/REGRESSIONS.json`，`regress_all.py` 每次都跑。
- 修好的列也要證明紅轉綠：`red:<commit>`（那支測試在修正前的 commit 上跑會失敗）和 `green:<commit>`（修正後通過）。沒改程式的列（例如只交 CI 報告），用不上的一邊寫 `red:N/A（理由）`。發版時（`--require-clear`）缺一邊就擋。
- 導入前就有的舊紀錄（5.0.2，可不寫）：在表格外加一行 `導入日期: <YYYY-MM-DD>`，日期比它早的列只合成一行總數，不逐列退回；發版時仍然每列都查。
- **相關防重犯條目**：對應防重犯索引（`templates/ANTI_REPEAT_INDEX.md`）的編號。

檢查：`python -I tools/known_issues_check.py KNOWN_ISSUES.md --repo <repo> --plan PLAN.md --registry tools/REGRESSIONS.json`。
CHANGELOG 的「延後」段用 `python -I tools/known_issues_check.py KNOWN_ISSUES.md --changelog-deferred` 產生，發版時 `release.py` 會比對兩邊；`gate_check.py --final` 看到 `DIRECTOR/KNOWN_ISSUES.md` 也會跑同樣的檢查。
公開文字只寫問題本身；總表若含內部出處，貼進 CHANGELOG 前先過 `privacy_scan.py`。

| ID | 問題 | 變體層 | 來源 | 嚴重度 | 負責工單 | 狀態 | 證據 | 相關防重犯條目 |
|---|---|---|---|---|---|---|---|---|
| KI-001 | <問題，寫到能重現：在哪個檔、什麼情況、看到什麼> | base | <出處：檔名或紀錄> | P1 | WO-<n>-<n> | open | — | AR-<n> |
| KI-002 | <已修好的問題> | base | <出處> | P2 | WO-<n>-<n> | done-with-evidence | commit <hash>；`test_ki_002_<短名>`；red:<修正前 hash> green:<hash> | AR-<n> |
