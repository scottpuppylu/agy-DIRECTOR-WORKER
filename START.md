# START：給 AI 讀的入口

給人看的介紹在 `README.md`，你不用讀。使用者貼的是舊的啟動提示詞（叫你讀「README 檔案地圖」）時，地圖就是本檔第 3 節，其餘照他貼的做。

## 1. 先選版本（只選一次）

看「你在哪個工具裡執行」，不是看「你是哪個模型」：Claude 模型在 Antigravity 裡是 agy，DeepSeek 模型接在 Claude Code 裡是 cld。

| 你在哪個工具裡 | 用哪一版 | 輔助證據（環境變數） |
|---|---|---|
| Claude Code（終端機、IDE、Claude Desktop 的 Code 分頁） | cld https://github.com/scottpuppylu/cld-DIRECTOR-WORKER | `CLAUDECODE` |
| Codex（終端機、IDE、App） | cdx https://github.com/scottpuppylu/cdx-DIRECTOR-WORKER | `CODEX_THREAD_ID` |
| DeepSeek Harness（`dsh`） | dsh https://github.com/scottpuppylu/dsh-DIRECTOR-WORKER | `DSH_SHELL` |
| Antigravity | agy https://github.com/scottpuppylu/agy-DIRECTOR-WORKER | `ANTIGRAVITY_AGENT` |
| 其他，或看不出來 | 基板 https://github.com/scottpuppylu/DIRECTOR-WORK | 無 |

1. 專案已經有 `DIRECTOR/`、裡面記著 DW 版號：不選版本也不重裝。先跑 `python -I -X utf8 DIRECTOR/tools/dw.py start`，照它印的做；接手照 `DIRECTOR/INDEX.md`，升級照 `docs/15_upgrading.md`。
2. 先看你的工具自己怎麼說（系統說明、產品名稱）；沒說才查上表那四個變數有沒有，別的變數不要列出來。變數會傳給下一層，和工具的說明不同時信說明；只有變數、又不只一個時，當成看不出來。
3. 看不出來就用基板，不要停下來問。
4. 用一句話告訴使用者選了哪一版、憑什麼；他說換就換。
5. 選到別的 repo：改讀那個 repo 的 `START.md`（沒有就讀它的 `README.md`），從第 2 節做起，不再選第二次。選到的就是這個 repo：往下讀。
6. repo 讀不到或沒有網路：照實說，請使用者給資料夾或 ZIP。不要憑記憶裝。

## 2. 讀什麼、做什麼

1. 總監只讀這條鏈：本檔 → `BOOTSTRAP.md` → 地圖標「每輪必讀」的四份（恢復、換 session 也讀）；小白模式加 `docs/12a`。上限 24 KB（`docs/09`）。
2. 其他文件照地圖的「何時讀」需要時才讀（PURPOSE.md 在談需求前；小白模式另讀 12a）。
3. 專案資料夾還沒有 git 就先在那裡跑 `git init`，不然檢查裝不起來。再照 `BOOTSTRAP.md` 建置，第一份回報照它的第 13 步。先問使用者要哪種模式，沒寫過程式的建議選小白模式；差別見 `docs/14`「一般模式和小白模式」。
4. 每張工單都要對到初衷卡。要使用者看圖選的事，選擇題和成品截圖都記在 `DIRECTOR/PO_PENDING.md`，在聊天裡問；這個平台沒有網頁待決頁，`BOOTSTRAP.md` 發布頁面的地方走第 6 步第 4 點備援。
5. 使用者用什麼語言，就用什麼語言回他。文件是中文不影響。

### 在 Antigravity 上

`<R>` 是本規則包。自己裝，不叫使用者開終端機：

- 小白模式：`python -B -I -X utf8 <R>/adapters/antigravity/agy_setup.py --repo <REPO> --init-director --beginner --apply`；用命令列版時加 `--apply-user-snippet statusline`。
- 一般模式：照 `adapters/antigravity/README.md` 第二節。
- 寫 `~/.gemini/` 要使用者同意：這個 repo 的啟動提示詞第 3 點就是同意。他貼的提示詞沒有那句（例如從基板來的），寫之前先問。
- 問使用者用 `ask_question`。常駐規則在 `.agent/rules/director-work.md`。

## 3. 檔案地圖

| 檔案 | 內容 | 何時讀 |
|---|---|---|
| `START.md` | 本檔：選版本、檔案地圖 | 第一次 |
| `README.md`、`README.en.md` | 給人看的介紹、啟動提示詞 | 不用讀 |
| `PURPOSE.md` | 初衷和核心，總監維護 | 談需求、改規則／工具／範本前 |
| `BOOTSTRAP.md` | 新總監第一輪和步驟清單 | 第一次 |
| `adapters/antigravity/README.md` | Antigravity 的安裝、hook、已知限制 | 安裝時；碰到平台限制時 |
| `docs/01_roles_authority.md` | 角色、權限、總監自決和送 PO 的事 | **每輪必讀** |
| `docs/02_work_orders_gates.md` | 工單、gate、報告、裁決、測試排程 | 派工、裁決時 |
| `docs/03_communication.md` | 何時發訊息、待決頁、PO 訊息不漏讀 | **每輪必讀** |
| `docs/04_quota_efficiency.md` | 額度成本、省法、量法 | 設定、每週複查時 |
| `docs/05_models_effort.md` | 模型和思考程度（effort） | 開新工作線時 |
| `docs/06_resume_lossless.md` | RESUME_STATE、每輪第一步 | **每輪必讀**（恢復時） |
| `docs/06b_on_demand_procedures.md` | 恢復、重建機制、額度重置喚醒、刪檔前比對 | 這些事發生時 |
| `docs/07_quality_gates.md` | 工程與成品分開、盲審包、常識閘門、修正上限、第 5a 節領域審查 | 審查成品時 |
| `docs/08_safety_rules.md` | 要 PO 核准的事、git 和檔案禁令 | **每輪必讀** |
| `docs/09_memory.md` | 記憶索引大小和整理 | 每週、超過門檻時 |
| `docs/10_lessons_learned.md` | 教訓、規則的理由 | 寫新規則前 |
| `docs/11_claude_desktop.md` | Claude Desktop 的工具 | 不用讀 |
| `docs/12a_before_brief.md` | 怎麼問、貼卡、鎖卡 | 小白模式第一輪 |
| `docs/12_chat_to_product.md` | 兩種模式、初衷卡、待決頁網頁、防做歪 | 談需求、選擇題、寫工單時 |
| `docs/13_bootstrap_details.md` | BOOTSTRAP 各步完整做法 | 做到那一步時 |
| `docs/14_user_guide.md` | 使用者說明、常見問題、名詞、防護 | 回答使用者時 |
| `docs/15_upgrading.md` | 何時升、怎麼升 | 升級時 |
| `templates/` | 範本（清單見 `docs/14`） | 建置、派工時 |
| `tools/` | 工具 | 見 `tools/README.md` |
| `director_work.example.json` | 工具設定範例 | 建置時 |
| `VERSION`、`CHANGELOG.md` | 版號、各版改了什麼 | 建置、升級時 |
