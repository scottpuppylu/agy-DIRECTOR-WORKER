# WO-001 — 匯入層驗收測試（CSV＋JSON）

**只寫 `test_import.py`：把匯入層契約固化成測試，供總監鎖定後派實作。**

```text
ISSUED_BY      = 總監  2026-01-02 16:10
REVISION       = 1
TRACES_TO      = B-2, B-6, B-7, B-8, B-9, DD-02, DD-06, DD-13, DD-15, DD-17
PRIMARY_WORKER = 子代理「w1」
MODEL / EFFORT = sonnet / high
FALLBACK       = 同名子代理續談（send_message 從 RESUME_STATE 接續）
GOVERNANCE     = Strict
BASE_REF       = main @ 3f561f96284587852287dab792ae03f9b5ab39f2
NEW_BRANCH     = main（共用 checkout，不另開分支；總監統一 commit）
WORKTREE       = 共用 checkout
WORK_DIR       = WORKSPACE\work\w1
BUDGET         = US$0
HEAVY_RESOURCE = 無
SPEC_CHANGE    = openspec/changes/add-monthly-report
```

## A. 背景

專案 `WORKSPACE\ledger` 是家用記帳合併工具（見 `AGENTS.md`）。目前只有 `csv_import.read_csv()`（正常 CSV）與 `money.parse_amount()`。本變更要新增：容忍壞資料的 CSV 讀取、PHONE JSON 讀取、台北時區分月、跨人去重、月報表、CLI、Excel 可開 CSV。

**資料契約（唯一依據）**：`openspec/changes/add-monthly-report/design.md`；需求：同目錄 `specs/monthly-report/spec.md`。先完整讀這兩份與 `tasks.md` 的 1.1，再動手。

## B. 目標

- MUST HAVE：新增 `test_import.py`，用 `unittest` 覆蓋 D-6 全部案例（至少 12 個 `test_` 方法）。
- OPTIONAL：無。
- OUT OF SCOPE：任何實作模組（`records.py`、`json_import.py`、`money.py`…）都不得建立或修改；本工單只產出測試。

```text
SCOPE:
- test_import.py
FORBIDDEN:
- csv_import.py
- money.py
- json_import.py
- records.py
- merge.py
- report.py
- ledger_cli.py
- test_csv_import.py
- test_money.py
- samples
- openspec
- DIRECTOR
- README.md
- .gitignore
- .agents
```

## C. 執行前檢查

1. `cd WORKSPACE\ledger`；確認 `git rev-parse HEAD` 是 `3f561f96284587852287dab792ae03f9b5ab39f2`，`git status --porcelain` 乾淨。
2. 讀 `AGENTS.md`、`openspec/changes/add-monthly-report/design.md`、`specs/monthly-report/spec.md`、`tasks.md`。
3. 既有測試先綠：`python -B -I -X utf8 -m unittest discover -s . -p "test_*.py"`（5 tests OK）。

## D. 實作要求

- 計畫閘門：本變更的任務已由總監寫在 `tasks.md`（DD-16）；你不另寫計畫檔、不改 tasks.md，直接照本工單案例寫測試。
- D-1 只用標準庫：`unittest`、`tempfile`、`pathlib`、`json`、`decimal`、`datetime`、`io`、`contextlib`。
- D-2 暫存檔一律 `tempfile.TemporaryDirectory(dir=<repo 根>)`，結束自動刪除；不得寫系統暫存或其他目錄。
- D-3 每個測試獨立可單跑；共用資料用 module 內 helper（例如 `write_csv`、`write_json`）。
- D-4 斷言以行為、關鍵字、數值為準；不要逐字比對整段文字，錯誤訊息只斷言含關鍵字。
- D-5 金額用 `decimal.Decimal` 比較；日期用 `datetime.date`。
- D-6 案例清單（每項至少一個 test 方法）：
  1. `parse_decimal` 正常值：`"1,200"`→1200、`"NT$85"`→85、`" 42 "`→42、`"215.5"`→215.5、`"-300"`→-300。
  2. `parse_decimal` 失敗：`""`、`"abc"`、`"12abc"` 丟 `ValueError`，訊息含「金額」。
  3. 讀 `samples/phone_export.json`：5 筆、0 錯誤；第 1 筆 `date=2026-10-03`、`category="餐飲"`、`amount=1200`、`person="乙"`、`source_kind="json"`、`source_index=1`。
  4. 台北時區：同檔 560 那筆（UTC 2026-10-31T23:40Z）的 `date=2026-11-01`。
  5. 壞項目隔離：自建 JSON（items 5 筆；1 筆金額 `"abc"`、1 筆時間 `"2026-13-40"`、1 筆分類空字串）→ 有效 2 筆、錯誤 3 筆；錯誤 `field` 分別是 金額／時間／分類，`source_index` 對應 1 起算項目序；`raw` 非空且 ≤80 字。
  6. 頂層是 list 的 JSON 也支援。
  7. 檔級錯誤：不存在的檔、內容 `{not json`、結構 `{"foo":1}` → 各 1 筆錯誤、`source_index=0`、`field="檔案"`，不拋例外。
  8. 金額形式：字串 `"1,200"` 與數字 `215.5` 都可；布林 `true` 無效並記錯誤。
  9. 讀 `samples/my_ledger.csv`：7 筆、0 錯誤；第 1 筆 2026-10-03／餐飲／1200／甲／`source_kind="csv"`；總和 `3244`（1200+85+349+120+560-300+1280）。
  10. 退款：CSV 裡 娛樂 -300 那筆 `amount == Decimal("-300")`。
  11. 壞列隔離：自建 CSV（表頭＋4 資料列，第 2 列日期 `2026/13/40`、第 4 列金額空白）→ 有效 2 筆、錯誤 2 筆，`source_index` 為 2 與 4（資料列序，不含表頭）。
  12. 編碼：用 `cp950` 寫入含中文的 CSV → 中文正確；UTF-8 BOM 檔也可讀。
  13. 表頭偵測：CSV 第一列是雜訊（如 `匯出時間,2026-11-01`），表頭在第二列 → 仍能讀到資料。
  14. `truncate_note`：`"字"*10000` 結果長度 40；短字串原樣回傳。
  15. `Record` 不可變：指派欄位丟 `dataclasses.FrozenInstanceError`。
- D-7 測試在實作完成前預期**失敗**（模組還不存在）；不要為了變綠而建立實作模組。

## E. 驗收條件

| ID | 類型 | 要求 | 驗證方法 | 預期 | 追溯 |
|---|---|---|---|---|---|
| AC-1 | AUTO | 測試檔可編譯 | CHECKS AC-1 | exit 0 | DD-17 |
| AC-2 | AUTO | 既有 CSV 測試仍通過 | CHECKS AC-2 | OK | PO-06 |
| AC-3 | AUTO | 既有金額測試仍通過 | CHECKS AC-3 | OK | PO-06 |
| AC-4 | AUTO | 至少 12 個 `test_` 方法 | CHECKS AC-4 | TESTS≥12 | — |
| AC-5 | AUTO | 只新增 `test_import.py` | CHECKS AC-5 | 無越界 | DD-16 |
| AC-6 | REVIEW | 15 個案例都覆蓋、斷言合理 | 總監審查 | PASS | B-6 |

```text
CHECKS:
- AC-1: ["python", "-B", "-I", "-X", "utf8", "-m", "py_compile", "test_import.py"]
- AC-2: ["python", "-B", "-I", "-X", "utf8", "-m", "unittest", "discover", "-s", ".", "-p", "test_csv_import.py"]
- AC-3: ["python", "-B", "-I", "-X", "utf8", "-m", "unittest", "discover", "-s", ".", "-p", "test_money.py"]
- AC-4: ["python", "-B", "-I", "-X", "utf8", "-c", "import ast,sys;n=sum(1 for x in ast.walk(ast.parse(open('test_import.py',encoding='utf-8').read())) if getattr(x,'name','').startswith('test_'));print('TESTS',n);sys.exit(0 if n>=12 else 1)"]
- AC-5: ["python", "-B", "-I", "-X", "utf8", "WORKSPACE\\DIRECTOR\\tools\\scope_check.py", "--order", "WORKSPACE\\DIRECTOR\\orders\\WO-001-import-tests.md", "--repo", "."]
```

```text
TESTS_LOCKED:
- NONE  # 本工單產出測試；鎖定由總監在派實作前用 sdd_gate.py --lock-tests 執行
```

## F. 安全與版控

不連網、不裝套件、不讀寫工作區與規則包以外檔案、不使用真實個資（樣本即可）、不 `push`／`merge`／`commit`。測試不得依賴目前時間。驗收條件與規格不得改；有疑問就記在報告裡繼續做，不要停下來等回覆。

## G. 交付與停止規則

- DELIVERABLES：`test_import.py`（repo 根目錄）、`WORKSPACE\work\w1\RESUME_STATE.md`、一則 TASK REPORT。
- 完成：跑完 CHECKS 並記錄輸出；用 `gate_check.py --hash` 算本工單雜湊；用 `send_message` 送 TASK REPORT 給 `lead`（格式見 `templates\TASK_REPORT.md`，首行結論，含 ACCEPTANCE 與 COMMON_SENSE_GATE）。
- STOP_RULES：同一根因 1 輪沒進展就停並回報；超出 SCOPE 就停並回報（不要自行擴張）；總時間超過 20 分鐘先回報進度；送出報告後停止，不自行 commit、不派工。

## H. 變更紀錄

| 版本 | 時間 | 誰改 | 原因 | 影響的 AC |
|---|---|---|---|---|
| 1 | 2026-01-02 16:10 | 總監 | 建立 | — |
