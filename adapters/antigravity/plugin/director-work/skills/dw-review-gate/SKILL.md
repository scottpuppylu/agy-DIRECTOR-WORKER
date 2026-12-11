---
name: dw-review-gate
description: Audit work order reports, evidence records, action logs, and blind reviews with gate_check and agy_audit.
---
# `/dw-review-gate` — 審查報告與稽核閘門

1. 驗證雜湊鏈與工具實際執行紀錄：
   `python -B -I -X utf8 DIRECTOR/adapters/antigravity/agy_audit.py verify --log DIRECTOR/audit/<worktree>.jsonl`
   `python -B -I -X utf8 DIRECTOR/tools/report_vs_audit.py --report <REPORT> --log DIRECTOR/audit/<worktree>.jsonl`
2. 檢查每筆實跑證據（含 `--rerun` 重驗關鍵 AUTO 項）：
   `python -B -I -X utf8 DIRECTOR/tools/evidence_record.py verify --rerun --order DIRECTOR/orders/WO-xxx.md <EVIDENCE.json>`
3. 執行 `--match` 與最終收尾檢查，確認沒有 `NOT_RUN`、`INVALID` 或未覆核項目。
4. 盲審（視覺交付）：審查包先過 `python -B -I -X utf8 DIRECTOR/tools/pack_check.py check <PACK>`；審查員那段對話用
   `python -B -I -X utf8 DIRECTOR/adapters/antigravity/agy_audit.py blind --pack <PACK> --conversation <審查員對話 id>`
   證明它只在審查包裡讀檔（基板的 `transcript_audit.py blind` 只看得懂 Claude 紀錄，在這裡會是 NOT_RUN）。
   印出的 `PACK_CHECK: PASS` 與 `BLIND_AUDIT: PASS` 兩行原樣放進審查結論，`gate_check` 才會收。
