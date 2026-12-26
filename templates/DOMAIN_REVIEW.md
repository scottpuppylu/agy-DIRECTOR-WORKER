# DOMAIN_REVIEW — <候選或版本> 領域審查（發版前）

發版前，由和作者無關的人或模型，拿領域知識檢查成品「對不對」，不只是「照規格做了沒」。存成 `DIRECTOR/reviews/DOMAIN_REVIEW_<版本>.md`（或放在 `DIRECTOR/`、`DIRECTOR/evidence/`）。`gate_check.py --final` 會讀這個檔。工單寫 `DW_RULES = 4.0.0` 以後的專案，沒有這份檔就判 FAIL（`✗ NO_DOMAIN_REVIEW`）。真的不需要領域審查時（例如純文字整理），在 `DECISION_REGISTER.md` 記一列「DOMAIN_REVIEW 不適用」，並寫原因（4.0.0，R-01）。

兩種獨立都要有（IEEE 1012）：

- **技術獨立**：審查者用的模型或資料和作者不同。同一個模型會偏好自己寫的東西（自我偏好，arXiv 2404.13076），所以審查者模型和作者模型相同就不算審查。人來審，模型欄寫 `HUMAN`。
- **管理獨立**：審查者不受被審者指揮。`MANAGED_BY` 寫審查者聽誰的，不能是作者。總監（協調者）自己做的成品也一樣送審：這時 AUTHOR 寫總監，MANAGED_BY 寫 PO 或其他不受總監指揮的人。
- **先便宜、後昂貴**：測試、數字檢查這些便宜的先跑完、全過，才請人做領域審查。`CHEAP_CHECKS` 寫跑過的指令和結果；空著印 `~ WARN DOMAIN_REVIEW_NO_CHEAP_CHECKS`，寫了沒過的（exit 不是 0、FAIL）判 `✗ DOMAIN_REVIEW_BEFORE_CHEAP_CHECKS`。

```text
CANDIDATE      = <審查的版本：40 位 commit，或 PO_ACCEPTANCE 的 candidate_id；要和 DELIVERY.json 的 candidate 相同>
SNAPSHOT       = <審查者實際讀的檔名> sha256=<64 位>   # 檔案放在本檔旁邊；發版時內容變了就判 DOMAIN_REVIEW_SNAPSHOT_CHANGED
DOMAIN         = <哪個領域，例如：比賽規則、會計公式、醫療劑量>
REVIEWER       = <審查者：人名代號或 session 名稱>
REVIEWER_MODEL = <審查者用的模型；人寫 HUMAN>
AUTHOR         = <作者：做出這份成品的 worker 或 session>
AUTHOR_MODEL   = <作者用的模型>
MANAGED_BY     = <審查者聽誰指揮；不能是 AUTHOR>
VERDICT        = <PASS | FAIL | PARTIAL>   # 只有 PASS 能發版
CHEAP_CHECKS   = <送審前已經通過的便宜檢查：`指令` exit=0；有一項沒過就先別送審>
```

## 審查範圍
- 看了什麼：<檔案、畫面、輸出、資料>
- 依據什麼判斷對錯：<規則原文、公式出處、手算表、真實資料、參考實作；寫出處>
- 沒看的部分：<照實寫；沒有寫「無」>
- 少了什麼：<這個領域該有、成品卻沒有的；沒有寫「無」>

## 發現
| 編號 | 位置 | 問題 | 依據 | 嚴重度 | 分類 |
|---|---|---|---|---|---|
| D-1 | <檔案:行號或畫面> | <哪裡和領域知識不符> | <出處> | <阻擋 / 要修 / 建議> | <立即修 / 先建模型 / 等資料> |

- 依據要來自被測程式以外的來源（規格、文獻、手算、真實資料）；程式自己算出來的值不能當依據。
- 分類：**立即修**＝錯在哪、怎麼改都清楚；**先建模型**＝要先把領域規則寫成獨立的計算或測試才判得出對錯；**等資料**＝要有真實資料才判得出來，先記下來，不猜。

沒有發現也要寫一列「無」並說明看過哪些情境。

## 給總監
- 結論一句：<這個版本在領域上能不能發>
- 要 PO 決定的事：<沒有寫「無」>
