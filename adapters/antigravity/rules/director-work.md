---
trigger: always_on
description: "DIRECTOR-WORK (agydw) shared + Antigravity workspace rules"
---
<!-- 由 adapters/antigravity/agy_rules_sync.py 從基板 templates/AGENTS.md 產生，不要手改（基板改了就重跑 --write）。把 <...> 換掉後刪除本行。 -->
## 總監制（Director mode）

總監制規則包在 `<RULES>`（https://github.com/scottpuppylu/agy-DIRECTOR-WORKER）；本專案的規則和 PO 指示優先於規則包。談需求、改規則／工具／範本前先讀 `<RULES>/PURPOSE.md`（只有 PO 能改）。

- **總監**：session「<總監名稱>」，PO 的代理人。Worker 接工單（`<DIRECTOR>/orders/WO-*.md`）；gate 完成、卡住、要決定時，送完整 TASK REPORT 給總監（`<RULES>/templates/TASK_REPORT.md`）。總監說可以才直接找 PO。
- **狀態寫檔**：每條工作線維護自己的 `RESUME_STATE.md`（頂部四行 PROGRESS / DOING / NEXT_STEP / COMMS），每個 checkpoint 更新；中斷後照 `<RULES>/docs/06b_on_demand_procedures.md` 恢復。
- **訊息**：只在 gate 報告、需要決定、要對方立刻改行動時發；不回覆；給同一人的內容一次發完。
- **要 PO 回覆的事**：先報總監（標題 `PO_REPLY_NEEDED`），由總監放上待決頁（<待決頁位置>）。
- **上下文短**：長輸出寫檔、只看結論；大量閱讀和看圖交給子代理；壓縮前更新 RESUME_STATE，不為了縮上下文換新 session。
- **品質**：動手做之前先深入找現成的（專案內、開源、免費素材），找到就採用、只做銜接。工程和成品狀態分開報；數字不代替看成品（<本專案的成品怎麼看>）；交件附常識閘門表；每個缺陷最多 3 輪假設驅動修正；不破壞已通過的基準；最終驗收屬 PO，不自稱通過。
- **安全**：push、公開、刪除、付費、帳號、使用者層設定要 PO 核准；不 force push、`reset --hard`、`git clean`、裸 `git stash`；不批次刪證據；只停自己的 PID；測試輸出寫到 <輸出位置>，不進 repo。
- **語言（必守）**：給人看的文字（含回報、TASK REPORT、裁決、提問、摘要、交接檔、RESUME_STATE、session 間訊息）一律用 <language.label>，設定只在 `director_work.json` 的 `language`；程式碼、指令、檔名、識別字、commit 訊息維持原文。派工單和 subagent 提示詞第一行寫 `LANG: <language.user>`；壓縮或恢復後先重讀這一行。
- **時間**：時間戳一律讀系統時鐘。
- **同一個糾正講第二次**：當天寫進本檔（共通規則），外包派工也帶；細節見 `<RULES>/docs/09_memory.md`。
- **Antigravity 專屬**：總監資料夾在專案內 `DIRECTOR/`（已排除不進 git）；初衷卡過 `DIRECTOR/tools/spec_gate.py` 前不寫產品碼、不建分支、不派動手子代理；使用者在對話確認卡對，總監抄原話改 LOCKED，hook 從對話紀錄自動核准，不叫使用者開終端機或手動操作；待決優先用 `ask_question` 同步記進 `DIRECTOR/PO_PENDING.md`；Python 工具加 `-B -I -X utf8`；細節見 `<RULES>/adapters/antigravity/README.md`。
