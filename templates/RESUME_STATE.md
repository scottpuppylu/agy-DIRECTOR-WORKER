PROGRESS: <最後完成的一步、commit、證據路徑>
DOING: <正在做什麼，屬於哪張工單的哪一項>
NEXT_STEP: <接下來的精確動作，可以直接照做>
COMMS: <我在等誰（等什麼）／誰在等我（欠誰什麼）／做完要通知誰；沒有寫 NONE>

# RESUME_STATE — <TASK_ID>
UPDATED: <YYYY-MM-DD HH:MM ±TZ，讀 date>
LANG: <language.user>
ORDER: <工單路徑>
SESSION: <session 名稱>
WORKTREE / BRANCH / BASE / HEAD: <...>
LAST_VERIFIED_CHECKPOINT: <commit / tag + 一句話>
COMPLETED_STEPS:
- <步驟>（證據：<路徑>）
IN_FLIGHT: <背景程序 PID、啟動時間、輸出路徑、完成判定方式；自己設的計時器與等待程序> 或 NONE
COORDINATOR: <已送 / 已取得的 TEST REQUEST、GO> 或 NONE
PARTIAL_OUTPUTS_TO_DISCARD: <被中斷時要重做的輸出路徑> 或 NONE
KEEP_AS_EVIDENCE: <要保留的證據路徑>（同一路徑不得同時出現在可回收清單）
FIX_ROUNDS: <每個修過的缺陷一行：`- <缺陷>: round=<累計輪次> set=<組> study=<ROOT_CAUSE_STUDY.md 或 NONE>`> 或 NONE
<研究檔每一節先放 `| 項目 | 測試條件 | 參考條件 |` 表（2.3.0）；宣告一組做完前，核對資料夾、程式、提示詞是同一組>
<4.0.0：換候選也算一輪，試過的候選寫 `candidates=a,b,c`；接續前一張工單的缺陷，照抄工單的 CONTINUES_ROUNDS_OF，輪數接著數，用 `round_check.py --across 舊 新` 累加>
OPEN_DECISIONS: <等總監 / PO 的決定> 或 NONE
DO_NOT_REPEAT: <已失敗的方法，不要重試> 或 NONE

資料索引：接手的人要看的檔案（寫法見 `templates/work_order/data_index.md`）。做到哪、下一步、不要再試什麼寫在上面，不能只放在這張表。沒有就寫「沒有，因為…」。

| 檔案 | 看哪一段 | 接手的人為什麼要看 | 哪一種 |
|---|---|---|---|
| <路徑> | <標題、行或影格> | <用它的哪個結論> | <必讀／參考>，<已採用／只供參考／反例> |

## TODO
<!-- 5.0.0：tools/stop_gate.py 收尾時讀這一段（runtime.stop_gate.todo_heading）。沒有這段，程式會在檔案最後補上；整份讀不到才擋一次（TODO_UNKNOWN）。沒寫 owner 和 due 的不擋收尾，下一輪開頭列一次。
每列一件事，寫負責的工單和期限；做完改 `- [x]`；卡在別人身上的寫 BLOCKED（卡在誰、等什麼），
知道何時可以再看就加 UNBLOCK_AT: <ISO 時間帶時差>（時間到了變回要做的事）；取消的改 `- [-]`，最後用括號寫原因；一行只放一件；
已派出去等交件的加 WAITING_ON: <工單、worker 或資源，同一個東西寫同一個名字> SINCE: <開始等的時間，可不寫> CHECK_BY: <ISO 時間>（要指得出是哪一個；到時間前收尾不擋）。等使用者操作不算卡住。 -->
- [ ] <待辦> owner=<工單 ID> due=<YYYY-MM-DD>
<!-- 整份 ≤ 20 KiB、單行 ≤ 4 KiB；超過用 tools/resume_archive.py 把舊段落原文搬到 RESUME_HISTORY_<YYYYMMDD>.md（docs/06）。Before: 舊紀錄用 (MM-DD HH:MM) 開頭。 -->
