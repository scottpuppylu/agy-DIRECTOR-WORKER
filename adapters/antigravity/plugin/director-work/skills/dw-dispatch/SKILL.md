---
name: dw-dispatch
description: Draft, lock, and dispatch a DIRECTOR-WORK work order after BRIEF.md passes spec_gate.
---
# `/dw-dispatch` — 開立並派工工單

1. 確認初衷卡已通過：`python -B -I -X utf8 DIRECTOR/tools/spec_gate.py check --brief DIRECTOR/BRIEF.md`
2. 鎖定測試雜湊：`python -B -I -X utf8 DIRECTOR/tools/safety_gate.py --lock-tests <TESTS...> --repo .`
3. 依 `templates/WORK_ORDER.md` 在 `DIRECTOR/orders/` 建立工單（首行含 `LANG: <language.user>`）並跑靜態檢查。六欄都要有內容；第 7 欄照範本下面的表挑，說明頁在 `templates/work_order/`（6.0.0）。工單要寫（5.0.0）：C0 先查現成（寫在第 7 欄，格式見 `research.md`；別人的做法和現成成品、成熟研究或專案，有就不從零做；KI-159，`DIRECTOR/tools/prior_art_check.py` 也可單獨跑）、「程式／AI」（跑測試、收證據、計數、比對交給程式，需要判斷的才交給 AI；KI-189）、「測試計畫」（開發中只跑相關的單支測試，全套等改動全部做完再跑一次；專案有自己的測試原則就照專案；KI-160）：
   `python -B -I -X utf8 DIRECTOR/tools/gate_check.py --order DIRECTOR/orders/WO-xxx.md --repo .`
4. 取得 `DISPATCH` 記錄行並寫入 `DIRECTOR/DIRECTOR_LOG.md`：
   `python -B -I -X utf8 DIRECTOR/tools/gate_check.py --hash DIRECTOR/orders/WO-xxx.md`
5. 在隔離 worktree (`DIRECTOR/tools/worktree.py open . --order WO-xxx`) 派給 `dw-worker` 或子代理（prompt 首行帶 `LANG:`）執行；結束時由 `dw-blind-reviewer` 獨立盲審。
6. 派工 prompt 寫明兩件事（5.0.0 KI-138）：交件只用子代理最後一則回覆，不用 `send_message` 送給任何對話（子代理也讀得到使用者層的全域規則，曾把交件送到別的專案的總監）；在 worktree 裡工作的子代理，prompt 給絕對路徑（worktree 根目錄、要跑的程式、輸出位置），並要它跑前印出解析後的路徑（用相對路徑曾跑到主線的程式）。
