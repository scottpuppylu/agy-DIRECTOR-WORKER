# 變體版本同步表（VARIANT_SYNC）

4.0.0（B8a，L-400-05）。每個變體在 repo 根目錄放一份 `VARIANT_SYNC.md`，照這份寫。目的是讓人一眼看出：這個變體跟的是哪一版基板、落後幾版、改了基板哪些檔。

檢查（不寫檔、不花額度）：

```text
python -I -X utf8 tools/base_sync_check.py --sync --latest <最新基板版號，或最新基板的資料夾>
```

- 落後超過下面的設定值，或落後一個 MAJOR：`~ WARN SYNC_LAG`。
- 這份表讀不到、版號讀不懂、沒給 `--latest`：`VARIANT_SYNC: INVALID`（exit 2），不會當成通過。
- 其他提醒（`SYNC_STALE`、`SYNC_OVERRIDES`、`SYNC_FIELD`、`VERSION_MARK`）見 `docs/15_upgrading.md`〈變體跟上基板〉。
- 加 `--strict`，有 WARN 就 exit 1，可以接在發版前。

下面三行由工具讀，格式照抄，只改值：

```text
BASE_VERSION = 4.0.0        # 跟的基板版本，要和 BASE_VERSION 檔一樣
BASE_COMMIT = <基板 commit>  # 合併進來的基板 commit（7～40 位 hex）
MAX_BEHIND_MINOR = 1        # 最新基板多出幾個 MINOR 還算可以；超過就 WARN
```

## 差幾版

不用手寫。工具每次現算，印成一行 `LAG major_behind=… minor_behind=… patch_behind=…`；手寫的數字很快就會過期。

## 覆寫

改過的基板檔，一檔一列。要和 `adapters/<平台>/BASE_SYNC.json` 的 `overrides` 一致；少列或多列，工具都會印 `SYNC_OVERRIDES`。

| 基板檔 | 為什麼要改 |
|---|---|
| `README.md` | <例：變體自己的說明> |
| `VERSION` | <例：變體自己的版號> |

## 6.1.0 起另外要有的節

〈所屬系列〉（基板版號和凍結 commit，都放反引號）、〈新增〉、〈沿用上游〉、〈拿掉〉、〈跨變體借用〉、〈版號規則〉。以前寫在 README，6.1.0 起 README 給人看，這幾節搬到這裡；寫法照 `templates/VARIANT_README.md`，沒有內容寫「無」，`readme_check.py` 照樣檢查。對齊新基板時順便看〈跨變體借用〉：借來的做法基板已經有了，就改用基板版。
