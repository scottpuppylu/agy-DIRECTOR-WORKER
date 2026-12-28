# WO-107 — 獨立審查與驗收證據
**用懷疑的眼光把整個功能審一遍：需求逐條對證據、跑真的指令、找出沒被測試覆蓋的洞。**

```text
ISSUED_BY      = 總監  2026-01-02 16:47
REVISION       = 1
TRACES_TO      = B-1, B-2, B-3, B-4, B-5, B-6, B-7, B-8, B-10, B-11, DD-04, DD-11
PRIMARY_WORKER = 子代理「w7」
MODEL / EFFORT = sonnet / high
FALLBACK       = 同名子代理續談（send_message 從 RESUME_STATE 接續）
GOVERNANCE     = Direct
BASE_REF       = main @ 592488c7f3806d5be1827dd6c72ab840d319b279
NEW_BRANCH     = 不建分支（共用 checkout，總監統一 commit）
WORKTREE       = 共用 checkout
WORK_DIR       = WORKSPACE\DIRECTOR\work\w7
BUDGET         = US$0（不另計）
HEAVY_RESOURCE = 無
SPEC_CHANGE    = NONE
```

## A. 背景
PO 說最終驗收屬他，但總監回報前需要獨立審查。你是審查者，不是施工者：不修程式，只找問題、留證據。
審查要同時做兩件事：
1. BLIND（黑箱）：只照 PO 原始需求與 README 操作，當自己是不懂程式的人，看命令列輸出是否真的能看懂。
2. TECHNICAL（技術）：讀程式與測試，找未覆蓋的邊界、契約漂移、標準庫以外依賴、破壞既有行為。

## B. 目標
- MUST HAVE：DIRECTOR\reviews\REVIEW-01.md（BLIND 與 TECHNICAL 兩段、逐條需求對證據、發現分級 BLOCKER／MAJOR／MINOR／NIT、每條有可重現指令）、DIRECTOR\evidence\ 下的實際輸出存檔。
- OUT OF SCOPE：修任何程式或測試。

```text
SCOPE:
- DIRECTOR\reviews
- DIRECTOR\evidence
FORBIDDEN:
- money.py
- records.py
- textio.py
- csv_import.py
- json_import.py
- dedupe.py
- report.py
- excel_out.py
- cli.py
- 所有 test_*.py
- README.md
- samples
- .git
```

```text
REQUIRED_CHANGES:
- DIRECTOR/reviews/REVIEW-01.md
```

## C. 執行前檢查
python -m unittest 全綠再開始審；把每個指令與輸出（含 exit code）另存 evidence。
審查在乾淨副本上做，避免與同時進行的 w6 互相干擾：候選 commit 的副本已備好在
WORKSPACE\DIRECTOR\work\w7\review_repo（checkout 592488c7f3806d5be1827dd6c72ab840d319b279，工作樹乾淨）。
所有命令的 --repo 參數請指這個副本；DIRECTOR 下的報告與 evidence 仍寫回本體路徑
WORKSPACE\DIRECTOR\。不要對副本做 git add／commit／push。

## D. 必審清單
1. 需求逐條：B-1…B-11 每條寫「有／無證據」與證據檔名。
2. 真的跑：python cli.py samples/my_ledger.csv samples/phone_export.json（貼輸出）、--out report.xlsx（再解 zip 看 sheet 與中文）、--format json、--no-dedupe、故意給壞檔／不存在檔／PNG 檔。
3. 對數字：總計 4,054.50、10 月 1,969.50、11 月 2,085.00、甲 1,534、乙 760.50、共同 1,760（分：405450／196950／208500／153400／76050／176000）。
4. 程式：grep 是否有第三方 import；是否有 print 到 stderr 的 traceback；是否有裸 except 吃掉錯誤；是否有浮點數算金額。
5. 測試：既有 test_money／test_csv_import 是否原封不動；新測試是否真的斷言（不是只 print）；有無 skip。
6. 契約漂移：CONTRACT.md 的簽名與實際程式是否一致。
7. 安全：git status 應只有預期的新增檔；沒有 .xlsx、暫存檔、__pycache__ 被誤加。

## E. 驗收條件
| ID | 類型 | 要求 | 驗證方法 | 預期 |
|---|---|---|---|---|
| AC-1 | AUTO | reviews/REVIEW-01.md 存在且含 BLIND、TECHNICAL、需求對照表三部分 | 檔案檢查 | PASS |
| AC-2 | AUTO | 需求對照表 B-1…B-11 每條都有「有／無證據」與證據檔名 | 看 `DIRECTOR/reviews/REVIEW-01.md` 的需求對照表 | 11 條，缺 0 條 |
| AC-3 | AUTO | 每個發現都有級別與可重現指令；沒有發現時明確寫「本輪未發現」 | 看 `DIRECTOR/reviews/REVIEW-01.md` 的發現 | 缺級別或指令的 0 個 |
| AC-4 | AUTO | evidence/ 至少 6 份實際輸出檔（CLI 表格、xlsx 解壓清單、json、壞檔案例、測試輸出） | 看 `DIRECTOR/evidence/` | 6 份以上 |
| AC-5 | AUTO | 全套 python -I -m unittest 在審查時仍全綠，且報告貼上測試數與結果 | python -I -m unittest -v | PASS |
| AC-6 | AUTO | 明文結論只能是「建議 PO 驗收」或「不建議驗收（列出 BLOCKER）」，不得自稱 PO 已驗收 | 看 `DIRECTOR/reviews/REVIEW-01.md` 的結論 | 自稱已驗收 0 處 |

```text
CHECKS:
- AC-1: ["python", "-c", "import os,sys; sys.exit(0 if os.path.isfile('WORKSPACE/DIRECTOR/reviews/REVIEW-01.md') else 3)"]
- AC-5: ["python", "-I", "-m", "unittest", "-v"]
```

## E2. 注意
- 你是審查者，遇到 bug 寫進報告並標 BLOCKER／MAJOR，不要動手修。
- 報告用繁體中文；引用輸出時貼原文，不要改寫數字。

## E. 安全與版控
- 禁止 git add／commit／push／merge／reset／clean；禁止安裝套件、禁止連網；不得刪任何檔案。
- 不准改既有 test_money.py、test_csv_import.py。
- 測試資料一律 tempfile 產生，不要新增 fixture 到 repo。

## F. 交付與停止規則
- DELIVERABLES：DIRECTOR\reviews\REVIEW-01.md、DIRECTOR\evidence\*；TASK REPORT 存 DIRECTOR\reports\WO-107-w7.md
- 完成：用 send_message 送一則完整 TASK REPORT 給 lead（首行結論、改了哪些檔、AC 逐條、實際指令與 exit code、問題、NEXT），不要分段、不要回 ACK。
- STOP_RULES：同一根因 1 輪沒進展就停並回報；發現功能 bug 不要順手修別人的檔，寫進報告讓總監派工修正。
