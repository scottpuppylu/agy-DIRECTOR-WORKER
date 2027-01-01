---
trigger: always_on
description: "DIRECTOR-WORK (agydw) shared + Antigravity workspace rules"
---
<!-- 由 adapters/antigravity/agy_rules_sync.py 從基板 templates/AGENTS.md 產生，不要手改（基板改了就重跑 --write）。把 <...> 換掉後刪除本行。 -->
## 總監制（Director mode）

規則包在 `<RULES>`；本專案的規則和 PO 指示優先。談需求、改規則／工具／範本前先讀 `<RULES>/PURPOSE.md`（worker 不改）。

- **新對話第一步**：`python -I -X utf8 <DIRECTOR>/tools/dw.py start`，照它印的做；派工前 `dw.py dispatch`，收件前 `dw.py done`。
- **總監**：session「<總監名稱>」，PO 的代理人。Worker 接工單（`<DIRECTOR>/orders/WO-*.md`），照 `<RULES>/templates/TASK_REPORT.md` 回報總監。總監說可以才直接找 PO。
- **狀態寫檔**：每條線一份 `RESUME_STATE.md`（前四行 PROGRESS / DOING / NEXT_STEP / COMMS），checkpoint 更新；中斷照 `<RULES>/docs/06b_on_demand_procedures.md` 恢復。
- **訊息**：只在 gate 報告、卡住、需要決定、要對方立刻改行動時發；不回覆；同一人一次發完。
- **要 PO 回覆的事**：他的話照最合理的理解做，最後寫「我當成 X 做，不是的話說一聲」和還差什麼；想法、計畫先做。花錢、無法挽回、做錯要整個重來的才問：先報總監（標題 `PO_REPLY_NEEDED`），放 <待決頁位置>。
- **上下文短**：長輸出寫檔、只看結論；多讀、看圖交給子代理；壓縮前更新 RESUME_STATE，不為此換新 session。
- **品質**：動手做之前先深入找現成的（`dw.py have`、專案內、開源、免費素材），有就用。工程和成品狀態分開報；數字不代替看成品（<本專案的成品怎麼看>）；附常識閘門表；修缺陷先寫假設，3 輪一組，沒過先研究根因；不破壞已通過的基準；最終驗收屬 PO，不自稱通過。
- **安全**：push、公開、刪除、付費、帳號、使用者層設定要 PO 核准；不 force push、`reset --hard`、`git clean`、裸 `git stash`；不批次刪證據；只停自己的 PID；測試輸出寫到 <輸出位置>，不進 repo。
- **語言（必守）**：給人看的文字（回報、TASK REPORT、裁決、提問、交接檔、session 間訊息）用 <language.label>，設定在 `director_work.json` 的 `language`；程式碼、指令、檔名、commit 訊息維持原文。派工單和 subagent 提示詞首行寫 `LANG: <language.user>`；壓縮或恢復後先重讀。
- **同一個糾正講第二次**：當天寫進本檔，外包派工也帶。時間讀系統時鐘。
- **Antigravity 專屬**：總監資料夾在專案內 `DIRECTOR/`（已排除不進 git）；初衷卡過 `DIRECTOR/tools/spec_gate.py` 前不寫產品碼、不建分支、不派動手子代理；使用者在對話確認卡對，總監抄原話改 LOCKED，hook 從對話紀錄自動核准，不叫使用者開終端機或手動操作；待決優先用 `ask_question` 同步記進 `DIRECTOR/PO_PENDING.md`；Python 工具加 `-B -I -X utf8`；細節見 `<RULES>/adapters/antigravity/README.md`。
