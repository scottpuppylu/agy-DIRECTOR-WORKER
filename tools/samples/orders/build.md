# WO-102 — 讀取層：文字解碼與兩種匯入
**把兩邊匯出的檔讀進來，壞資料逐筆隔離成 Problem，不是記帳檔要給看得懂的中文錯誤。**

```text
ISSUED_BY      = 總監  2026-01-02 16:20
REVISION       = 1
TRACES_TO      = B-2, B-6, B-8, B-9, B-10, DD-10, DD-11
PRIMARY_WORKER = 子代理「w2」
MODEL / EFFORT = sonnet / max（資料格式與編碼是關鍵路徑）
FALLBACK       = 同名子代理續談（send_message 從 RESUME_STATE 接續）
GOVERNANCE     = Direct
BASE_REF       = main @ b55c776
NEW_BRANCH     = 不建分支（共用 checkout，總監統一 commit）
WORKTREE       = 共用 checkout
WORK_DIR       = WORKSPACE\DIRECTOR\work\w2
BUDGET         = US$0（不另計）
HEAVY_RESOURCE = 無
SPEC_CHANGE    = NONE
```

## A. 背景
repo 已有 csv_import.read_csv（電腦匯出的 CSV，行為不准改）與 samples 兩個範例：samples/my_ledger.csv、samples/phone_export.json。
介面契約：DIRECTOR\CONTRACT.md 第 3、4、5 節（textio.read_text、csv_import.read_csv_tolerant、json_import.read_json）。型別 Record／Problem／TZ／to_local_date／NonLedgerFile／TextDecodeError 由 w1 放在 money.py 與 records.py（已存在，直接 import，不要重寫）。
使用者會丟很怪的檔：亂碼、超長的字、格式不對、根本不是記帳檔。程式不能當掉。

## B. 目標
- MUST HAVE：
  1. textio.py：read_text（utf-8-sig → utf-8 → cp950 → big5 → utf-8 replace 並加 warning）、normalize_newlines。
  2. csv_import.py：新增 read_csv_tolerant（既有 read_csv 一字不改）。
  3. json_import.py：新增 read_json。
  4. test_import.py：覆蓋 E 節每一條。
- OUT OF SCOPE：去重、報表、CLI、Excel。

```text
SCOPE:
- textio.py
- csv_import.py
- json_import.py
- test_import.py
FORBIDDEN:
- money.py
- records.py
- dedupe.py
- report.py
- excel_out.py
- cli.py
- test_money.py
- test_csv_import.py
- test_records.py
- samples
- .git
```

```text
REQUIRED_CHANGES:
- textio.py
- json_import.py
- csv_import.py
```

## C. 執行前檢查
python -m unittest 應全綠（含 w1 交件的 test_records）；確認 records.Record／Problem 欄位與 CONTRACT 第 2 節一致。

## D. 實作要求
- 逐列／逐筆處理，單筆壞掉只產生 Problem，不 raise、不中途中止。
- 整個檔不是記帳檔（缺欄位、JSON 壞、缺 items、空檔、二進位亂碼）→ raise NonLedgerFile 或 TextDecodeError，訊息繁體中文且說出缺什麼／哪裡壞。
- 日期一律經 records.to_local_date 轉成台灣當地日期；JSON 的 Z 結尾是 UTC（跨月案例：2026-10-31T23:40:00Z → 2026-11-01）。
- 超長欄位用 records.clip（≤200 字）截斷，不要讓超長字撐爆報表。
- 金額一律 records/money 的 parse_amount_minor（分）。

## E. 驗收條件
| ID | 類型 | 要求 | 驗證方法 | 預期 |
|---|---|---|---|---|
| AC-1 | AUTO | 讀 samples/my_ledger.csv：7 筆；第一筆 date=2026-10-03、category=餐飲、amount_minor=120000、person=甲；金額依序 120000,8500,34900,12000,56000,-30000,128000 | test_import.py；python -I -m unittest | PASS |
| AC-2 | AUTO | 讀 samples/phone_export.json：5 筆；金額 120000,21550,56000,45000,9500；time=2026-10-31T23:40:00Z 那筆 date=2026-11-01（UTC→+08 跨月）；source_kind=json | 同上 | PASS |
| AC-3 | AUTO | CSV 壞資料：日期看不懂、金額空白、金額 abc、欄位數不符 → 各產生一筆 Problem（檔名＋列號＋欄位＋中文原因＋原始片段），好資料仍全部回傳；JSON 同理（time 壞、amount 壞） | 同上 | PASS |
| AC-4 | AUTO | 非記帳檔：缺「日期」欄的 CSV、壞 JSON、缺 items 的 JSON、空檔、二進位亂碼 → 丟 NonLedgerFile／TextDecodeError，訊息是繁體中文且不含 Traceback 字樣 | 同上 | PASS |
| AC-5 | AUTO | 編碼：UTF-8 BOM 與 CP950（Big5）編碼的同一份 CSV 都讀得到；含壞位元組的檔不 raise，改用 replace 並回傳 warning | 同上 | PASS |
| AC-6 | AUTO | 既有 csv_import.read_csv 行為不變（test_csv_import 全綠）；全套 python -I -m unittest 全綠 | python -I -m unittest -v | PASS |

```text
CHECKS:
- AC-1: ["python", "-I", "-m", "unittest", "-v"]
- AC-2: ["python", "-I", "-m", "unittest", "-v"]
- AC-3: ["python", "-I", "-m", "unittest", "-v"]
- AC-4: ["python", "-I", "-m", "unittest", "-v"]
- AC-5: ["python", "-I", "-m", "unittest", "-v"]
- AC-6: ["python", "-I", "-m", "unittest", "-v"]
```

## F. 安全與版控
- 禁止 git add／commit／push／merge／reset／clean；禁止安裝套件、禁止連網；不得刪任何檔案。
- 不准改既有 test_money.py、test_csv_import.py（PO 明說「不能壞」的原測試），也不准改別的 worker 的檔案。
- 測試用的壞資料一律用 tempfile 在暫存資料夾即時產生，不要新增 fixture 檔到 repo。

## G. 交付與停止規則
- DELIVERABLES：textio.py、json_import.py、csv_import.py（新增函式）、test_import.py；TASK REPORT 存 DIRECTOR\reports\WO-102-w2.md
- 完成：用 send_message 送一則完整 TASK REPORT 給 lead（首行結論、改了哪些檔、AC 逐條、實際指令與 exit code、問題、NEXT），不要分段、不要回 ACK。
- STOP_RULES：同一根因 1 輪沒進展就停並回報；契約矛盾或做不到寫 BLOCKED，不要自己改契約；超出 SCOPE 先回報。
