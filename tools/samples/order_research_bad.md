# WO-001
```text
ISSUED_BY      = director 2026-01-02 10:00
PRIMARY_WORKER = session a
MODEL / EFFORT = sonnet / medium
FALLBACK       = same session
GOVERNANCE     = Standard
BASE_REF       = main @ abc1234
REVISION       = 1
TRACES_TO      = DD-1
RESEARCH_CLASS = NEEDS_RESEARCH
```
```text
SCOPE:
- src/**
FORBIDDEN:
- src/frozen/**
TESTS_LOCKED:
- NONE  # no locked test file
```
| ID | 類型 | 要求 | 驗證方法 | 預期 |
|---|---|---|---|---|
| AC-1 | AUTO | parser accepts empty input | run test_parser | exit 0 |

- DELIVERABLES: commit on the branch
- STOP_RULES: stop after 2 rounds without progress
