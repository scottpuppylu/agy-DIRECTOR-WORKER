# 表頭

- **什麼時候要**：每一張。總監照下表填在工單最上面，一行一個 `欄位 = 值`；派工時和工單一起鎖雜湊。
- **缺了會怎樣**：標「擋」的補不出來，`gate_check.py --order` 不過，派不出去，和 5.1.0 一樣。
- **怎麼分**：小事不開單；一般寫 Standard；大事寫 Strict。Direct 照舊只給純查詢和文件。
- **判斷不出**：等級當大事（Strict），研究當 NEEDS_RESEARCH。只會往嚴的帶；要往鬆的改，寫理由。等級或規則版本的寫法認不得，也用最嚴的查，並說出來。
- **升級前的舊單**：新欄位標「沒查」列出來，不擋手上的工作，也不算通過。

| 欄位 | 從哪裡來 | 缺了 |
|---|---|---|
| `ISSUED_BY` 誰開的、時間 | 派工的人，時間讀 `date` | 擋 |
| `PRIMARY_WORKER` 誰做，例 `session「<名稱>」` | 和第 6 欄一樣 | 擋 |
| `MODEL / EFFORT` | 照 `docs/05` 選 | 擋 |
| `FALLBACK` 做不下去換誰 | 預設「同 session 新對話，從 RESUME_STATE 接續」；也可以寫其他 worker | 擋 |
| `GOVERNANCE` Direct／Standard／Strict | 照 `docs/02` 的風險：動到核心邏輯、資料格式、存檔、對外介面、發布就是 Strict。碰到六件先問的事、登記過的核心檔、他說過很重要的，不能往下調 | 擋 |
| `BASE_REF` 例 `origin/main @ <commit>` | 先 `git fetch`，填遠端最新的 commit；故意從舊版開工要寫理由 | 擋；落後只提醒，`--strict-base` 才擋 |
| `RESEARCH_CLASS` | 沒寫就當 NEEDS_RESEARCH（`research.md`） | 欄位沒寫不擋；當成要研究之後，沒交研究就由 `prior_art_check.py check` 擋 |
| `DW_RULES` 照哪一版規則寫 | 填現在的版本。沒有這行的舊單，寬限（`DW4_GRACE_END`）結束後會擋，用 `prior_art_check.py add-header` 補 | 擋 |
| `LANG` 回報用的語言 | `director_work.json` 的 `language.user` | 提醒 |
| `REVISION` | 從 1 開始（`change_log.md`） | 提醒 |
| `TRACES_TO` 服務哪些需求或決定，例 `B-2, DD-03` | 和第 1 欄一樣；有初衷卡時至少一個 B 編號；真的沒有寫 NONE | 提醒；對不到任何一條的不派，先向使用者確認、補進卡後再派 |
| `CONTINUES_ROUNDS_OF` | 修錯的單從舊單接續（`rounds.md`） | 提醒 |
| `PRINCIPLE_CHECK` | `DECISION_REGISTER.md` 標「原則」的列，逐條寫有沒有衝突。有衝突先用白話給使用者看，他定了才派 | 提醒 |
| `NEW_BRANCH`、`WORKTREE`、`WORK_DIR` | 開好再填。報告、`RESUME_STATE.md`、輸出和暫存都放 `WORK_DIR`（`docs/02`「暫存檔」） | 照填 |
| `BUDGET` | 預設 US$0；要花錢先問使用者 | 照填 |
| `HEAVY_RESOURCE` | 沒有寫「無」；有就先排隊（`review_and_queue.md`）。完整測試會多 N 分鐘（`heavy_run.py minutes -- 指令` 會說）；超過 10 分鐘先合併或分份 | 照填 |
| `WORKER_LIMIT` | 預設 80 輪或 context 60%，先到先寫交接檔；沒進展就停，換新的 worker 接 | 用預設 |
| `BRIEF_REVISION`、`BRIEF_FINGERPRINTS_V1` | 選用。從 `gate_check.py --brief BRIEF.md` 印的抄；初衷卡那一條後來改了，會印 `BRIEF_STALE` | 只提示 |

表頭改了，等於改工單：雜湊會變，要重新派一次。
