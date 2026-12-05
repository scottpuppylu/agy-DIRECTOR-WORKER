# WO-001
```text
ISSUED_BY      = director 2026-01-02 10:00
PRIMARY_WORKER = session a
MODEL / EFFORT = sonnet / medium
FALLBACK       = same session
GOVERNANCE     = Standard
DW_RULES       = 4.0.0
RESEARCH_CLASS = NEEDS_RESEARCH
CONTINUES_ROUNDS_OF = NONE
BASE_REF       = main @ abc123
REVISION       = 1
TRACES_TO      = DD-1
```
```text
SCOPE:
- src/**
- .config/app.json  # the one config file
FORBIDDEN:
- src/frozen/**
TESTS_LOCKED:
- NONE  # the fixture runs no locked test file
```
| ID | 類型 | 測試層級 | 測試類型 | 要求 | 驗證方法 | 預期來源 | 預期 | 參考樣本 |
|---|---|---|---|---|---|---|---|---|
| AC-1 | AUTO | 單元 | 功能 | parser accepts empty input | run test_parser | GUESS | exit 0 | — |
| AC-2 | REVIEW | 系統 | 視覺 | the output reads right | reviewer reads out.txt in full | REFERENCE_IMPL | no WRONG answer | ref/out_v1.txt |
| AC-3 | PO | 驗收 | 可用性 | PO accepts the wording | PO reads out.txt | SPEC | PO says yes | — |

- DELIVERABLES: commit on the branch
- STOP_RULES: stop after 2 rounds without progress

## C0. 既有做法調查
| 候選 | 連結 | 授權 | 最後更新日 | 星數或使用量 | 有沒有人維護 | Windows 能不能用 | 安裝風險 | 判定 | 理由 |
|---|---|---|---|---|---|---|---|---|---|
| tool-0 | https://example.invalid/tool-0 | MIT | 2026-10-01 | 1200 stars | yes | yes | low | 推薦 | fits the need |
| tool-1 | https://example.invalid/tool-1 | MIT | 2026-10-01 | 1200 stars | yes | yes | low | 觀察 | fits the need |
| tool-2 | https://example.invalid/tool-2 | MIT | 2026-10-01 | 1200 stars | yes | yes | low | 不採用 | fits the need |
