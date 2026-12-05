# 凍結清單

凍結代表「不准無意中改變」，不代表「已驗證正確」（docs/07 第 5 節，4.0.0 R-03）。每一項寫 `CORRECTNESS`：

- `VERIFIED`：領域審查（`templates/DOMAIN_REVIEW.md`，VERDICT = PASS）或獨立的 oracle（規格原文、手算表、真實資料、參考實作）證明過它是對的。最後一欄寫證據檔的路徑（相對於本檔所在資料夾），檔案要存在。要改它，照舊先解凍（凍結依據那個決定的主人同意）。
- `INHERITED_UNVERIFIED`：接手時就是這樣，沒人驗證過。意思和「特性測試」（characterization test）一樣：把現在的行為記下來，防止無意中改到，但不代表它是對的。領域審查指出它錯了，可以直接修、不必先解凍（DW5）：用新的版本 ID 改，並在工作日誌和決定紀錄（DECISION_REGISTER）各記一筆「依 DOMAIN_REVIEW <檔名> 修正 <ID>」。
- 舊清單沒寫 CORRECTNESS 的項目，一律當成 `INHERITED_UNVERIFIED`。

檢查：`python -I tools/frozen_check.py FROZEN_LIST.md`。缺欄、VERIFIED 沒證據、證據檔不存在、證據是沒通過的 DOMAIN_REVIEW → FAIL；INHERITED_UNVERIFIED 印 `~ WARN FROZEN_UNVERIFIED`。`gate_check.py --final` 看到 `DIRECTOR/FROZEN_LIST.md` 也會印同樣的提醒。

固定輸出（golden 檔、快照）可以用快照測試工具保存，當作 VERIFIED 的證據格式：Python 專案推薦 syrupy 或 ApprovalTests（專案已經有就用，沒有不必裝）。快照只證明「沒變」；要算 VERIFIED，快照的內容本身還要經過領域審查或獨立 oracle 比對。

| ID | 對象（檔案、函式、雜湊基準） | 凍結日期 | 凍結依據（決定編號） | CORRECTNESS | 驗證證據（DOMAIN_REVIEW 或 oracle 路徑；沒有寫 NONE） |
|---|---|---|---|---|---|
| FZ-01 | <檔案、函式或雜湊基準> | <YYYY-MM-DD> | <決定編號> | INHERITED_UNVERIFIED | NONE |
