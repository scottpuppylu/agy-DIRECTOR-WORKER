# TASK REPORT（一個 gate 一則，一次寫完整）

```text
首行：<一句話結論>
KNOWN_DEFECTS: （成品類）已知缺點，寫在 RESULT 前面；沒有寫 NONE（5.0.0）
給 PO 看的摘要照 templates/PO_MESSAGE.md
TASK_ID / WORKER / MODEL / BRANCH / BASE / HEAD / WORKTREE_CLEAN(yes|no)
WORKTREE: <照抄 scope_check.py 印的 WORKTREE: 那一行（隔離 worktree / 共用 checkout），不自己寫（2.2.5）>
  HEAD 寫 git rev-parse HEAD 的完整 40 位（Strict 一定要 40 位，總監拿它和審查的 commit 比）
ORDER: <WO-檔名.md> REVISION <n>（REVISION 要和工單現在的相同）
ORDER_SHA256: <開工時跑 gate_check.py --hash 工單 的 64 位輸出>
CANDIDATE_ID: <給 PO 看的成品 id，和 PO_ACCEPTANCE 紀錄的 candidate_id 相同；同一個 commit 有兩份以上成品時必填，只有一份可省>
  成品的 commit、入口檔與其 SHA-256、manifest 的 SHA-256 以 PO_ACCEPTANCE 紀錄為準，報告不重抄；trace_report 靠這個 id 找到那筆紀錄（2.2.0）
PO_ACCEPTANCE: （寫了 ART_PASS／已驗收才要）<日期> <PO 原話出處：檔名#行、訊息編號或原話>，或 PO_ACCEPTANCE.json 的路徑；PO 還沒回覆就不寫 ART_PASS，寫「建議 PO 驗收」（5.0.0）
RESULT: PASS | PARTIAL | BLOCKED | FAIL
  ENGINEERING: ...
  PRODUCT（成品）: ...
  PERFORMANCE: ...
  STABILITY: ...
DONE: 完成項目，每項寫結論，並附證據路徑或下面索引的編號；一項都不能漏
證據索引：會影響總監判斷的結論寫在 DONE，細節用這張表指過去（`templates/work_order/data_index.md`）；檔案和段落要打得開
| 編號 | 檔案 | 看哪一段 | 證明了什麼 | 哪一種（必讀／參考；已採用／只供參考／反例） |
|---|---|---|---|---|
| 1 | | | | |
SIBLINGS_CHECKED: （修錯、改既有的東西時）同類查了哪些、各自有沒有一樣的問題、一起修了還是留給誰；沒有同類寫 NONE（6.0.0，KI-392）
KEPT: （改外觀、換版面、搬動既有的東西時）原本有的逐項寫保留／改／拿掉＋誰說的，附新舊並排；不用就寫 N/A 原因
DECIDED_FOR_PO: 工單沒寫、你自己選的（使用者看得到的）、選錯會怎樣、怎麼改回去；沒有寫 NONE（6.0.0，KI-399）
TESTS: 實際執行的測試與結果；沒跑的寫 NOT_RUN
SCOPE_CHECK: PASS | VIOLATION | NOT_RUN，貼 scope_check.py 的最後一行
PROTECTED_CHANGED: （有保護的測試檔時）照抄 scope_check.py 印的那一行：改到的保護測試檔，或 NONE（3.0.0 B4）
EVIDENCE: 重跑指令與產物雜湊的紀錄路徑（evidence_record.py）；沒有就寫 NONE: 原因
  跑了 0 個測試不算 PASS；本來就不該有測試用 `--zero-ok 原因`
AUDIT_RANGE: （選用）audit_log.py cite 印出的那一行；有裝動作紀錄才寫
SESSION_ID: （選用）本 session 的 session_id；有裝動作紀錄才寫
RAN: （選用）一行一個實際跑過的指令：- `指令` exit=N at=HH:MM
  2.2.5 起用 ran_line.py 產生，不手打：ran_line.py --to 報告 -- 指令（代跑）或 --exit N --cmd "指令"（剛跑完補記）
  工單要求跑測試就要有 RAN 行；沒有的話 report_vs_audit.py 印 WARN no_ran（5.1.0 KI-317）
  總監用 report_vs_audit.py 拿 RAN 和 TESTS / EVIDENCE / DONE 裡的 selftest、Unity、Blender、雜湊指令對動作紀錄
  自寫腳本和暫存輸出放 WORK_DIR（docs/02）
ACCEPTANCE: 工單第 2 欄每條一列，不增不減。狀態：AUTO 填 PASS / FAIL / BLOCKED / UNVERIFIED，BLOCKED 寫被什麼擋住、怎麼解；
  REVIEW 最多填 READY_FOR_REVIEW；PO 只填 PENDING_PO。AUTO 填 PASS 時證據欄寫 evidence_record 的 .json 檔名。
  交件前跑 gate_check.py --match 本報告 工單 --evidence-dir 證據資料夾
| ID | 實際 | 證據 | 狀態 |
|---|---|---|---|
| AC-1 | | | |
COMMON_SENSE_GATE: 表格路徑（成品類必附）
UNVERIFIED:
KNOWN_ISSUES:
FAILED_ATTEMPTS: 試過但失敗的方法（避免下一個人重試）
RESEARCH: C0 檔路徑（或「工單第 7 欄」），ROUTINE 寫 N/A
REFERENCES_TRIED: 試過的外部做法和結果；回報做不到、GAP 時必填
BORROWED: 抄誰表（RESEARCH 不是 N/A 時要寫；5.0.0 KI-155）：下面一列一個部分，或同一行寫 NONE <理由>
| 部分 | 抄／借了誰（連結） | 授權 | 自己寫的話：看過哪些、為何不用 |
|---|---|---|---|
  沒寫時 dispatch_check.py --report 印 ~ WARN BORROW_TABLE_MISSING（只提醒，不擋）
BLOCKED_BY_GUARD: （被 hook 擋下時）規則 ID、被擋的那一步、擋下訊息裡的 Allowed 寫法試了沒有、要總監決定什麼；hook 保持開著，規則表只由工單改（5.0.0 KI-043）
PACKS: 路徑 + SHA-256
REVIEW_PACK: （有盲審時）盲審包資料夾；沒有寫 NONE。有寫就要附下面四行，gate_check --report / --verdict 會檢查（5.0.0）
PACK_CHECK: 照抄 pack_check.py check 的最後一行（要 PASS）
BLIND_AUDIT: 照抄 transcript_audit.py blind 的最後一行（要 PASS；不是 PASS 這次審查就是 REVIEW_INVALID）
PO_FOUND_MISSES: PO 先發現、審查漏掉的缺點；沒有寫 NONE
REVIEW_SYSTEM_FAILURES: 審查系統本身的失敗（審查跑不完、稽核 FAIL、包超過 50 MB）照實寫；沒有寫 NONE
DECISIONS_NEEDED: 送總監（技術）或標明「PO 保留」；要 PO 看的圖片路徑
BETTER_WAY: 做的時候想到、這張沒做的更好做法，一個一行「- BW-1 做法｜好在哪｜代價」；沒有寫 NONE
NEXT: 下一步與資源需求（重資源分鐘數）
DOWNSTREAM_SYNC: （有 DOWNSTREAMS 清單、又修了 P0／P1 時必填）<repo> pending | done | n/a
RESEARCH_COST: （有外部研究時）用了哪些 AI／工具、幾輪、花多少時間
CONCLUSION_CLASS: （有研究結論時）每條結論標 立即修／先建模型／等資料
```

不寫分數或 PASS 進盲審層；中途進度寫 RESUME_STATE，不另外發訊息。
摘要段＝首行到 RESULT 那幾行：lead 預設只讀這段和 `HANDOFF.md`，結論和缺口都要寫在這段。

數值帶單位；「領域正確」另寫一項狀態（`docs/02`）。
