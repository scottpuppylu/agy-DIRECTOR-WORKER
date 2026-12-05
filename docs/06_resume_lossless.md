# 06 無損續航

目標：任何中斷（額度、錯誤、當機、重開機、PO 停止）之後，每條工作線從最後一個已驗證的 checkpoint 接著做，不重做、不沿用半成品。

## 規則

### RESUME_STATE.md

- 每條工作線在自己的工作資料夾根目錄維護一份（`templates/RESUME_STATE.md`），路徑登記在 `ACTIVE_WORKSTREAMS.md`。
- **頂部固定四行** `PROGRESS / DOING / NEXT_STEP / COMMS`，只看這四行就要能接手；其餘欄位照範本寫齊，沒有就寫 NONE。
- **何時更新**：每個 checkpoint、背景程序起停、收到決定、壓縮之前（完整時機見 `docs/06b`）；寫完才做下一步，`UPDATED` 讀系統時鐘。
- 寫完用 `tools/gate_check.py --resume <檔案>` 檢查格式和大小（超過照 `docs/06b` 瘦身）。
- 有成果就 commit，進度不只留在對話裡。

### 恢復

任何 session 被打斷、壓縮或換總監（`INDEX.md`、`handoff.py`）後，照 `docs/06b` 恢復，第一步重讀規則檔「語言」行。中斷的擷取、量測等一律重做。排程和防護機制要能重建（`DIRECTOR/GUARDS.md`，見 `docs/06b`）。只有 `BLOCKED_ON_PO`、用量到停止線、全部做完能停，等背景工作不算；沒做完就停先寫 `WAKE_AT`。

### 每輪第一步

總監每次喚醒、壓縮或恢復後只有一個第一步：先唯讀跑檢查腳本、收集輸入（含待決頁、選擇頁），再處理待決頁。見 `docs/06b`。

## 為什麼

- 其他理由見 docs/10。
