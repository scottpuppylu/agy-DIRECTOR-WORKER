# 鎖定測試

- **什麼時候要**：Standard 和 Strict 都要，除非專案設定的 `strength` 是 light（放寬要使用者答應）。
- **不用時**：沒有測試檔的工作（例如只改文件）寫 `- NONE  # 原因`。`#` 後面一定要有原因。
- **誰填**：先寫好驗收測試，再用指令產生清單。
- **缺了會怎樣**：沒寫、空白、`NONE` 沒原因、檔案不在、內容變了，都是 FAIL。

先寫測試再開工，做的人才不會照自己做出來的結果改答案。

```text
TESTS_LOCKED:
- tests/test_parser.py sha256=<64 位>
```

清單用 `python -I tools/safety_gate.py --lock-tests <測試檔...> --repo <repo>` 印，路徑有空白會自動加引號。交件時 `gate_check.py --match --candidate <commit>` 從候選 commit 讀檔比對，改了測試再提交也查得到。測試本身有問題就回報 BLOCKED，不要自己改。
