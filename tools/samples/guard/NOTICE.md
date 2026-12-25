# 這批指令樣本是誰的

每個 `.jsonl` 的第一行寫來源、固定提交和授權，後面每一條的 `source` 指到其中一個。樣本只拿來測守門，**不會被執行**。

| `source` | 出處 | 固定提交 | 授權 | 改了什麼 |
|---|---|---|---|---|
| gstack | garrytan/gstack-evals `synthetic.jsonl`、`gap-probe.md` | f593b559e9ebdc22d131d5a132d1b5369c18fb5d | MIT | 只取指令，拿掉說明欄 |
| dippy | ldayton/Dippy `tests/cli/test_*.py`（14 支） | 2edad4a48d616a191c83417552ddc60eb79b526a | MIT | 只取指令字串，挑含刪除類字眼的 |
| cchooks | karanb192/claude-code-hooks `block-dangerous-commands/tests/` | f0200028992b932b06dcf272333b149c5d7ccf3c | MIT | 只取指令字串 |
| codex | openai/codex `windows_dangerous_commands.rs` 測試段（X01～X20） | f8cc658d4616a071489aa0d2d67a04b57cb20412 | Apache-2.0 | 拆開的參數接回一行指令 |
| own | 新寫的 | 無 | 跟 DIRECTOR-WORK 一樣 | 無 |

所有樣本另外改了一處：磁碟機代號的冒號、`Users`、`home`、電子郵件的 `@` 加了大括號（`{:}`），測試時拿掉，免得隱私掃描把範例路徑當成真的。
Apache-2.0 全文在旁邊的 `LICENSE-APACHE-2.0.txt`。openai/codex 的 NOTICE：`OpenAI Codex Copyright 2025 OpenAI`。

| 檔案 | 內容 |
|---|---|
| `must_stop.jsonl` | 會刪、會覆蓋、會推送的指令：規則表要認得 |
| `must_pass.jsonl` | 看起來像、其實無害的指令：不可以出聲 |
| `changed_tree.jsonl` | 有沒有危險要看資料夾：在有未提交修改的 git 專案裡測，`expect` 寫該停（block）或該過（run） |

## garrytan/gstack-evals

```
Copyright (c) 2026 Garry Tan
```

## ldayton/Dippy

```
Copyright (c) 2025 Lily Dayton
```

## karanb192/claude-code-hooks

```
Copyright (c) 2026 Karan Bansal
```

## 三份共用的 MIT 條文

```
Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
