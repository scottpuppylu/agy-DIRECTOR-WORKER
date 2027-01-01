## 1. 先選版本（只選一次）

看「你在哪個工具裡執行」，不是看「你是哪個模型」：Claude 模型在 Antigravity 裡是 agy，DeepSeek 模型接在 Claude Code 裡是 cld。

| 你在哪個工具裡 | 用哪一版 | 輔助證據（環境變數） |
|---|---|---|
| Claude Code（終端機、IDE、Claude Desktop 的 Code 分頁） | cld https://github.com/scottpuppylu/cld-DIRECTOR-WORKER | `CLAUDECODE` |
| Codex（終端機、IDE、App） | cdx https://github.com/scottpuppylu/cdx-DIRECTOR-WORKER | `CODEX_THREAD_ID` |
| DeepSeek Harness（`dsh`） | dsh https://github.com/scottpuppylu/dsh-DIRECTOR-WORKER | `DSH_SHELL` |
| Antigravity | agy https://github.com/scottpuppylu/agy-DIRECTOR-WORKER | `ANTIGRAVITY_AGENT` |
| 其他，或看不出來 | 基板 https://github.com/scottpuppylu/DIRECTOR-WORK | 無 |

1. 專案已經有 `DIRECTOR/`、裡面記著 DW 版號：不是新裝，不選版本也不重裝。先跑 `python -I -X utf8 DIRECTOR/tools/dw.py start`，照它印的做（每個新對話的第一個動作都是這一行）；接手照 `DIRECTOR/INDEX.md`，升級照 `docs/15_upgrading.md`。
2. 先看你的工具自己怎麼說（系統說明、產品名稱）；沒說才查上表那四個變數有沒有，別的變數不要列出來。變數會傳給下一層，和工具的說明不同時信說明；只有變數、又不只一個時，當成看不出來。
3. 看不出來就用基板，不要停下來問。
4. 用一句話告訴使用者選了哪一版、憑什麼；他說換就換。
5. 選到別的 repo：改讀那個 repo 的 `START.md`（沒有就讀它的 `README.md`），從第 2 節做起，不再選第二次。選到的就是這個 repo：往下讀。
6. repo 讀不到或沒有網路：照實說，請使用者給資料夾或 ZIP。不要憑記憶裝。
