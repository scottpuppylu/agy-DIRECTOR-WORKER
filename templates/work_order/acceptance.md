# 驗收條件

- **什麼時候要**：每張都要有 AC。九欄都填。
- **缺了會怎樣**：沒有 AC、某一條少了要求／怎麼驗／預期、類型不對、編號重複、寫「適當」「盡量」這種量不出來的話，`gate_check.py --order` 不過，派不出去。

寫成表，放在工單第 2 欄；檢查只讀表格，寫成一般句子的不算：

| ID | 類型 | 測試層級 | 測試類型 | 要求 | 驗證方法 | 預期來源 | 預期 | 參考樣本 |
|---|---|---|---|---|---|---|---|---|
| AC-1 | AUTO | 單元 | 功能 | 空白檔不會當掉 | `python -m unittest tests.test_parser` | SPEC | exit 0 | — |

- **類型**：`AUTO` 有指令可以重跑，總監自己重跑才算過；`REVIEW` 要有人看成品，開工前寫明誰看、從哪個角度看、看多大範圍、看哪些常識閘門題目（`docs/07`），做的人最多填 `READY_FOR_REVIEW`；`PO` 是使用者保留的判定，別人只填 `PENDING_PO`。
- **測試層級**：單元、整合、系統、驗收，選一個。**測試類型**：功能、效能、視覺、安全、相容、可用性、穩定，選一個。
- **預期來源**：答案從哪裡來。`SPEC` 規格原文、`LITERATURE` 文獻、`HAND_CALC` 手算表、`REAL_DATA` 真實資料、`REFERENCE_IMPL` 別的實作、`PROPERTY` 一定成立的性質（寫出處）。`SELF` 是把程式自己的輸出抄回來，全部都是它就等於沒驗（`ORACLE_SELF_ONLY`）。
- **參考樣本**：看畫面、用真實資料或別的實作來比的，寫比哪一份；其他寫 `—`。
- **預期的數字帶單位**（`200 ms`、`5 %`、`3 個`），或另加一欄 `單位`；結束碼和版本號不用。
- 這四欄漏了會提醒，`gate_check.py --order --strict` 會擋。
- 想用句型就寫「當 <觸發>，系統應 <反應>」「在 <狀態> 時，系統應 <反應>」。
- 選用 `追溯` 欄：這條驗的是 `TRACES_TO` 的哪個編號；沒有寫 `—`。寫了，`trace_report.py` 就不必猜。
- 可有可無的不寫成 AC，寫在第 2 欄最後一行「有空再做：…」。

結果不寫在工單，寫在 TASK REPORT 的 ACCEPTANCE 表。成品類交件另附常識閘門表（`docs/07`）。同一個 commit 給使用者看兩份以上成品，報告寫 `CANDIDATE_ID`（`PO_ACCEPTANCE` 的 candidate_id）。接手演練、要用 `metrics_report --run --compare` 比的單，`run.json` 寫 `sampling`（`complete`、`scenario`），不然結果是 UNKNOWN。

## 核准的檢查指令

Strict 建議寫。派工雜湊會鎖住它：做的人用它留紀錄（`evidence_record.py run --order <本工單>`），總監重跑的也是這一行（`evidence_record.py verify --rerun --order`）。

```text
CHECKS:
- AC-1: ["python", "-I", "-m", "unittest", "tests.test_parser"]
```

一條 AUTO 一行，JSON 字串陣列，不經 shell。` #` 後面是註解；要保留 ` #`，整項用反引號包起來。格式錯、重複、指到不存在或不是 AUTO 的 AC，`gate_check.py --order` 不過。

## 寫 AUTO 條件時逐項想過

用得到的，寫成 AC 或測試：

- 很深的巢狀（例如 1000 層括號）、空字串、極長輸入
- 重複的符號（`--5`、`+++`、`((((`）
- 極大數字、溢位、除以零
- 不是字串的輸入（None、數字、list）、Unicode、全形數字和運算子
- 錯誤訊息照工單的語言，不漏出 traceback、RecursionError 這類原文
- 要求「不當掉」時，至少一條用極端輸入驗
- 讀檔的工具，用 `templates/weird_inputs.py <資料夾>` 產生怪檔案逐一餵過（空檔、BOM、控制字元、超長行、深層巢狀、錯誤編碼）
- 期望值由獨立的來源或手算表產生，不邊寫程式邊抄
