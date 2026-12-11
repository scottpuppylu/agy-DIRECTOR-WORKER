# 變體版本同步表（VARIANT_SYNC）

本變體（`agy-DIRECTOR-WORKER` `4.0.1+agy.9`）跟隨基板 `4.0.1`；5.0.0 開發中同步到基板整合分支 `v410-c1int`（commit `6d4730d`，基板 VERSION 仍是 `4.0.1`）。上一個公開發版基準是 `6ed4b2d`（標籤 `v4.0.1`）。

檢查（不寫檔、不花額度）：

```text
python -B -I -X utf8 tools/base_sync_check.py --sync --latest <最新基板版號，或最新基板的資料夾> --strict
```

下面三行由工具讀，格式照抄，只改值：

```text
BASE_VERSION = 4.0.1        # 跟的基板版本，要和 BASE_VERSION 檔一樣
BASE_COMMIT = 6d4730dff76f26265d2b2df54d69b9531ef99092   # 合併進來的基板 commit（7～40 位 hex）
MAX_BEHIND_MINOR = 1        # 最新基板多出幾個 MINOR 還算可以；超過就 WARN
```

## 差幾版

不手寫，由工具每次現算 `LAG major_behind=… minor_behind=… patch_behind=…`。

## 覆寫

改過的基板檔，一檔一列，與 `adapters/antigravity/BASE_SYNC.json` 的 `overrides` 一致：

| 基板檔 | 為什麼要改 |
|---|---|
| `README.md` | Antigravity 變體說明頁（`4.0.1+agy.9`、系列表、新增／沿用／拿掉／安裝，配合 24 KB 必讀鏈上限） |
| `CHANGELOG.md` | 變體自己的版本歷史（基板原檔完整保存於 `CHANGELOG-upstream.md`） |
| `VERSION` | 變體版號 `4.0.1+agy.9`（PEP 440 接續 `3.0.0-agy.7`、`4.0.0+agy.8` 不歸 1；基板版號在 `BASE_VERSION`） |
| `tools/selftest.py` | 僅調整 `test_onboarding_v210` 與 `PO_PAGE_WANTED` 兩處非 Claude Desktop 的 README 檢查句（`PO_PAGE_WANTED` 檢查 ask_question 與 `DIRECTOR/PO_PENDING.md` 待決頁兩句） |
| `tools/REGRESSIONS.json` | 基板回歸測試登記表加上 agy 自己的測試（layer agy、suite `adapters/antigravity/selftest_antigravity.py`、added 5.0.0）；基板的每一筆照原樣保留 |

## 從別的變體借的做法

寫在 `README.md` 的〈跨變體借用〉（`無：3.0.0 借用的做法都已併進基板...`）。
