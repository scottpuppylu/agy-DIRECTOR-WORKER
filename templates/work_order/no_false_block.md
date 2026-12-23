# 不誤擋

- **什麼時候要**：SCOPE 列到會擋下動作的檔：`hook_guard.py`、`guard_rules.json`、`stop_gate.py`、`safety_gate.py`、`delete_guard.py`、`dispatch_check.py`、`_runtime.py`。`dispatch_check.py --order` 會查。
- **不用時**：不動判斷的，寫一行 `誤擋: N/A <理由>`。
- **缺了會怎樣**：`dispatch_check.py --order` 是 `FAIL FB_MISSING`。

```text
## 不誤擋
- 目的：<這條規則要防的事，一句話>
1. <一定要放行的動作，挑貼近邊界的；指令寫在 `反引號` 裡，交件時程式會判斷它會不會被擋>
2. <…>
3. <…>
- 為什麼提醒不夠：<一句話>
```

三個例子要真的跑得過。完工前跑 `python -I -X utf8 tools/rules_purpose_check.py check`（沒輸出才算過）和 `replay --calls tools/samples/normal_work_calls.jsonl`。
