<!-- 放在專案根目錄的 AGENTS.md（已有就貼在最上方，原內容一字不刪）。各平台共用這一份；平台專屬的寫在各平台的規則檔（Claude Code：CLAUDE.md 放 templates/CLAUDE_PROJECT_SECTION.md，用 @AGENTS.md 匯入本檔）。把 <...> 換掉後刪除本行。 -->
## 總監制（Director mode）

總監制規則包在 `<RULES>`（https://github.com/scottpuppylu/DIRECTOR-WORK）；本專案的規則和 PO 指示優先於規則包。談需求、改規則／工具／範本前先讀 `<RULES>/PURPOSE.md`（worker 不改）。

- **總監**：session「<總監名稱>」，PO 的代理人。Worker 接工單（`<DIRECTOR>/orders/WO-*.md`），照 `<RULES>/templates/TASK_REPORT.md` 送報告給總監。總監說可以才直接找 PO。
- **狀態寫檔**：每條線維護自己的 `RESUME_STATE.md`（頂部四行 PROGRESS / DOING / NEXT_STEP / COMMS），checkpoint 更新；中斷照 `<RULES>/docs/06b_on_demand_procedures.md` 恢復。
- **訊息**：只在 gate 報告、卡住、需要決定、要對方立刻改行動時發；不回覆；同一人一次發完。
- **要 PO 回覆的事**：他的話照最合理的理解做，最後寫「我當成 X 做，不是的話說一聲」和還差什麼；想法、計畫先做。花錢、無法挽回、做錯要整個重來的才問：先報總監（標題 `PO_REPLY_NEEDED`），放待決頁（<待決頁位置>）。
- **上下文短**：長輸出寫檔、只看結論；大量閱讀和看圖交給子代理；壓縮前更新 RESUME_STATE，不為縮上下文換新 session。
- **品質**：動手做之前先深入找現成的（`dw.py have`、專案內、開源、免費素材），有就用、只銜接。工程和成品狀態分開報；數字不代替看成品（<本專案的成品怎麼看>）；交件附常識閘門表；修缺陷先寫假設，3 輪一組，沒過先研究根因；不破壞已通過的基準；最終驗收屬 PO，不自稱通過。
- **安全**：push、公開、刪除、付費、帳號、使用者層設定要 PO 核准；不 force push、`reset --hard`、`git clean`、裸 `git stash`；不批次刪證據；只停自己的 PID；測試輸出寫到 <輸出位置>，不進 repo。
- **語言（必守）**：給人看的文字（含回報、TASK REPORT、裁決、提問、交接檔、session 間訊息）用 <language.label>，設定只在 `director_work.json` 的 `language`；程式碼、指令、檔名、識別字、commit 訊息維持原文。派工單和 subagent 提示詞首行寫 `LANG: <language.user>`；壓縮或恢復後先重讀。
- **時間**：讀系統時鐘。
- **同一個糾正講第二次**：當天寫進本檔，外包派工也帶。
