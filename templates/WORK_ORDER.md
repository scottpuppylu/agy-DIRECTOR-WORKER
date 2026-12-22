# WO-<編號> — <短名>
**<一句話目標>**

```text
LANG           = <director_work.json 的 language.user>   # 回報、TASK REPORT、訊息都用這個語言
ISSUED_BY      = 總監  <YYYY-MM-DD HH:MM，讀 date>
REVISION       = 1    # 開工後每改一次 +1，並在 H 節加一列
TRACES_TO      = <這張工單服務的初衷卡、需求或決定編號，逗號分隔，例如 B-2, DD-03；有初衷卡時至少一個 B 編號（docs/12）；沒有寫 NONE>
BRIEF_REVISION        = <選用：初衷卡版次；不用就刪掉這兩行>
BRIEF_FINGERPRINTS_V1 = <選用：gate_check.py --brief BRIEF.md 印的 {"B-2": "<64 位雜湊>"}>
PRIMARY_WORKER = session「<名稱>」
MODEL / EFFORT = <模型> / <medium|high|xhigh>（理由見 docs/05）
FALLBACK       = <同 session 新對話，從 RESUME_STATE 接續 | 其他 worker>
GOVERNANCE     = <Direct | Standard | Strict>
DW_RULES       = 4.0.0   # 照哪一版規則寫的；沒有這行的舊單在寬限內 C0 缺漏只印 WARN，寬限結束（DW4_GRACE_END）後擋下，代理跑 prior_art_check.py add-header 補上（docs/06b）
RESEARCH_CLASS = <ROUTINE | NEEDS_RESEARCH>   # NEEDS_RESEARCH 要先交 C0 才能開第 1 輪（docs/02，4.0.0）
PRINCIPLE_CHECK = <原則對照：DECISION_REGISTER A 段每條標「原則」的列逐條寫，例如 PO-03 無衝突；有衝突先用白話給 PO 看，PO 定了才排；沒有原則列寫 NONE>   # 4.0.0，G-21
PRIOR_ART      = <選用：C0 寫成獨立檔時的路徑（templates/PRIOR_ART.md）；寫在 C0 節就刪掉這行>
BASE_REF       = <remote/branch @ commit，例：origin/main @ <fetch 後的 commit>>   # 開工前先 git fetch，寫 fetch 後遠端分支的最新 commit；落後時 gate_check.py --order 印 WARN BASE_REF（docs/02）
NEW_BRANCH     = <分支名>
WORKTREE       = <路徑>
WORK_DIR       = <放報告、RESUME_STATE.md、輸出的資料夾>   # 開工時 TEMP、TMP（及 TMPDIR）設成 WORK_DIR/tmp；scratchpad 和系統暫存資料夾算工作區外（docs/02）
BUDGET         = <US$0 | PO 核准的金額>
HEAVY_RESOURCE = <無 | 需先 TEST REQUEST：類型、預估分鐘>
ORDER_LIMITS   = <選用：files=3 lines=200 test_lines=400；不寫＝不查大小（3.0.0 B4，scope_check 執行）>
WORKER_LIMIT   = <80 輪或 context 60%，先到先停（預設，可改）>   # 到上限就停：寫 HANDOFF.md、回報 lead，lead 開新的 worker 接續（docs/02，2.2.5）
CONTINUES_ROUNDS_OF = <補救單：接續哪些缺陷的修正輪數，缺陷 ID 逗號分隔；不是補救單寫 NONE>   # 輪數跨工單累加，換工單不歸零（round_check.py --across，docs/07，4.0.0）
```

兩個 `BRIEF_` 欄位是選用的：寫了以後，工單依據的初衷卡列被改掉時，`gate_check.py --order / --match --brief BRIEF.md` 印 `~ BRIEF_STALE`（舊條件驗過，新條件待重驗）；只是提示，不改結果。不寫照樣通過。

## A. 背景
需求、已知事實（附證據等級）、限制。只寫 worker 需要知道的。

## B. 目標
- MUST HAVE：
- OPTIONAL：
- 不做（OUT OF SCOPE）：<這次明確不做的範圍；沒有就寫「無」，不可留空>
- 可呼叫的入口：<交付物是函式庫或工具時，一個公開、測試可直接呼叫的函式：輸入路徑或資料 → 輸出結果，
  例 `report.build(path) -> Report`；不能只能從命令列用。不是函式庫或工具就寫「不適用」>

可以改和不准碰的路徑（`tools/scope_check.py` 直接讀這兩份清單）：

```text
SCOPE:
- <相對 repo 根目錄的路徑或 glob，一行一個>
FORBIDDEN:
- <不准碰的路徑或 glob；沒有就寫 NONE>
```

`*` 不跨資料夾，`**` 跨資料夾，沒有萬用字元的名稱連底下全部都算。沒有斜線的（`*.js`、`setup.py`）符合任何資料夾，和 gitignore 一樣；只要根目錄就寫 `/*.js`。路徑後面可以加「（新）」這類全形括號說明。兩邊都符合時以 FORBIDDEN 為準。不要寫「相關檔案」這種話。

選用：一定要改到的路徑。`scope_check.py` 會查每一條都有對到改動，沒對到就印 `MISSING` 並判越界；每一條都要在 SCOPE 裡、不在 FORBIDDEN 裡（`gate_check.py --order` 會查）。不需要就整段不寫。比的是最後結果（2.2）：改了又改回的不算；總監審查時用 `scope_check.py --order 本工單 --repo <repo> --candidate <候選 commit>`。

```text
REQUIRED_CHANGES:
- <一定要改到的路徑或 glob，例如 src/parser.py>
```

## C0. 既有做法調查（RESEARCH_CLASS = NEEDS_RESEARCH 時必填，開工前交）
ROUTINE 只限：改錯字、改設定值、重跑既有流程、照已核准的設計做小修。其他做新東西的工單（程式、工具、流程規則、範本格式、素材、畫面設計、資料集）都是 NEEDS_RESEARCH，例如：專案第一次碰的技術類型、效能或品質門檻、演算法或領域公式、前一張工單回報做不到、需求方問「別人怎麼做」、修正第 1 組沒過、要花錢的外部工具（觸發詞見 `tools/vocabulary.json`）。
兩樣都查：別人怎麼做（做法、業界慣例、論文）和現成成品（開源專案、現成素材、內建功能）。也可另寫一檔（`templates/PRIOR_ART.md`），檔頭寫 `PRIOR_ART = <路徑>`。
至少 1 個候選在專案外面（「連結」是 http(s) 網址；專案內的檔案不算），看過不用的也算，理由寫清楚。授權只有判定「直接採用／推薦」的要填（5.0.0，KI-155）。
兩個合法出口（同一行寫在本節）：`C0: NONE_FOUND`，下面附 `搜尋工具:`（至少兩種）、`關鍵字:`、`最接近:`；只驗收、重跑、閱讀的工單寫 `C0: N/A <理由>`。檢查：`python tools/prior_art_check.py check <本工單>`。

- QUESTIONS：<要回答什麼>
- 候選（至少 3 個；查不到寫「未找到」，不編）：

| 候選 | 連結 | 授權 | 最後更新日 | 星數或使用量 | 有沒有人維護 | Windows 能不能用 | 安裝風險 | 判定 | 理由 |
|---|---|---|---|---|---|---|---|---|---|
| <名稱> | <網址> | <授權> | <YYYY-MM-DD> | <數字> | <是／否> | <是／否> | <低／中／高與原因> | <直接採用 / 推薦 / 觀察 / 不採用> | <為什麼；落選也寫原因> |

- LIMITS／BASELINE／NOISE_FLOOR（同條件重量一次的差距）／REFERENCE_SAMPLES：<...>
- DECISION：<採用哪個做法、為什麼>
- BORROWED_FROM：<最後自己寫時必填：借用了誰的做法>

## C1. 不誤擋（SCOPE 列了會擋下動作的檔案時必填：hook_guard.py、guard_rules.json、stop_gate.py、safety_gate.py、delete_guard.py、dispatch_check.py、_runtime.py）
`dispatch_check.py --order` 沒有這段就 `FAIL FB_MISSING`（5.0.0，KI-156）。不動判斷的工單寫一行 `誤擋: N/A <理由>` 即可。
- 目的：<這條規則要防的事，一句話>
1. <一定要放行的呼叫或內容，貼近邊界的>
2. <...>
3. <...>
- 為什麼提醒不夠：<一句話>

完工前跑 `python -I -X utf8 tools/rules_purpose_check.py check`（沒輸出才算過）和 `replay --calls tools/samples/normal_work_calls.jsonl`。

## C. 執行前檢查
repo 與分支、工作樹乾淨、未提交修改、相關規範、相依、實際行為、能否重現、基準測試。路徑不存在先搜尋，不假設。
製作類工單先做既有資產盤點：未合併分支（`git log --all -- <路徑>`）、需求方提供過的檔案、舊報告；結果寫進 TASK REPORT 的 DONE（docs/02）。

## D. 實作要求
沿用現有架構；最小但完整；處理例外；必要的向後相容；補上直接相關的測試；不做無關重構。每項修改做成開關，方便批次驗證（docs/02）。

- 行數上限（2.2.5）：<每個檔或函式的行數上限，或「無」>；worker 自檢時自己量，結果寫進 TASK REPORT。
- 程式／AI（5.0.0，KI-189）：<程式做的步驟：跑測試、收證據、計數、比對、格式檢查，寫成指令 | AI 做的步驟：設計、審查、找根因、寫說明>；能用程式做的不交給 AI（docs/06b「程式先、AI 後」）。
- 測試計畫（5.0.0，KI-160）：<開發中跑哪些單支測試 | 什麼時候跑一次全套（預設：這張單的改動全部做完後）| 專案有自己的測試原則就寫「照專案：<出處>」>（docs/06b「測試原則」）。
- 新增任何上限（大小、筆數、深度）都寫理由，並拿真實資料的最大值確認擋不到（2.2.5）。
- 程式最上層攔下所有例外，使用者看不到 Traceback；錯誤訊息不回顯控制字元、不顯示原始 Python 例外文字，該報的問題照報（2.2.5）。

## E. 驗收條件
| ID | 類型 | 測試層級 | 測試類型 | 要求 | 驗證方法 | 預期來源 | 預期 | 參考樣本 |
|---|---|---|---|---|---|---|---|---|
| AC-1 | <AUTO / REVIEW / PO> | <單元 / 整合 / 系統 / 驗收> | <功能 / 效能 / 視覺 / 安全 / 相容 / 可用性 / 穩定> | | | <SPEC / LITERATURE / HAND_CALC / REAL_DATA / REFERENCE_IMPL / PROPERTY / SELF> | <數字帶單位> | <視覺或真實資料比對用的樣本；沒有寫 —> |

- `AUTO`：有指令可以重跑。總監自己重跑後判定；驗證指令用 `evidence_record.py` 留紀錄。核准的指令寫在下面的 `CHECKS:`（選用，Strict 建議寫），一條 AUTO 一行，JSON 字串陣列、不經 shell；` #` 之後是註解，要保留 ` #` 就把整個項目用反引號包起來；派工雜湊會鎖住它，總監用 `evidence_record.py verify --rerun --order` 跑的就是這一行，worker 用同一個指令記錄（`evidence_record.py run --order <本工單>`）：

```text
CHECKS:
- AC-1: ["python", "-I", "-m", "unittest", "tests.test_parser"]
```

- `TESTS_LOCKED`（3.0.0，Standard / Strict 必填，除非 `strength` 是 light）：開工前先寫好驗收測試，用 `python -I tools/safety_gate.py --lock-tests <測試檔...> --repo <repo>` 印出清單貼在下面；路徑有空白時工具會加引號。沒有測試檔的工作（例如只改文件）寫 `- NONE  # 原因`；`#` 後面一定要有原因，只寫 `TESTS_LOCKED:` 底下空白也是 FAIL。鎖住的測試檔變了，`gate_check --order` 判 FAIL；`--match --candidate <commit>` 從候選 commit 讀檔比對，worker 改了測試再 commit 也會被抓到。測試有問題時回報 BLOCKED，不要自己改：

```text
TESTS_LOCKED:
- tests/test_parser.py sha256=<--lock-tests 印的 64 位>
```

- `REVIEW`：要有人看成品。開工前寫明誰看、從哪個角度看、看多大範圍、看哪些常識閘門項目（docs/07）。worker 最多填 `READY_FOR_REVIEW`。
- `PO`：PO 保留的判定，例如最終驗收。worker 和總監都只填 `PENDING_PO`。同一個 commit 給 PO 看兩份以上成品時，報告寫 `CANDIDATE_ID: <PO_ACCEPTANCE 的 candidate_id>`（2.2）。
- 接手演練、要用 `metrics_report --run --compare` 比較的工單：run 資料夾的 `run.json` 要寫 `sampling` 標記（`complete`、`scenario`），否則比較結果是 UNKNOWN（2.2，`tools/README.md`）。
- 邊界與壓力清單（2.2.3，L-048）：寫 AUTO 條件時逐項想過，用得到的寫成 AC 或測試案例：
  - 遞迴／巢狀深度（例如 1000 層括號）
  - 輸入長度（空字串、極長輸入）
  - 重複的一元運算子或符號（`--5`、`+++`、`((((`）
  - 極大數字、溢位、除以零
  - 不是字串的輸入（None、數字、list）
  - Unicode 與全形字元（全形數字、全形運算子）
  - 錯誤訊息不漏出程式語言的原生訊息（traceback、RecursionError）或英文訊息，照工單規定的語言與格式
  - 需求寫「不當掉／不崩潰」時，至少一條 AC 用極端輸入驗證（例如上面的深度或長度）
  - 怪檔案（2.2.5）：讀檔的工具拿 `templates/weird_inputs.py <資料夾>` 產生的空檔、BOM、控制字元、超長行、深層巢狀、錯誤編碼逐一餵過
  - 期望值由獨立的 oracle 或手算表產生，不由寫程式的人邊寫邊抄（2.2.5）
- 選用的 `追溯` 欄（加在表的最後一欄）：這條 AC 驗證 TRACES_TO 的哪些編號，例如 `DD-03`；沒有寫 `—`。不加這欄也照樣通過；加了之後 `trace_report.py` 每個編號一列，不必猜哪條 AC 服務哪個需求。
- 4.0.0 的四欄（R-02，`DW_RULES = 4.0.0` 的工單才檢查；缺欄或空白是 `~ WARN AC_FIELDS`，`gate_check --order --strict` 判 FAIL）：
  - `測試層級`：單元、整合、系統、驗收，選一個。`測試類型`：功能、效能、視覺、安全、相容、可用性、穩定，選一個。層級和類型分開寫，不混在一欄。
  - `預期來源`：預期值從哪裡來。SPEC（規格原文）、LITERATURE（文獻）、HAND_CALC（手算表）、REAL_DATA（真實資料）、REFERENCE_IMPL（參考實作）、PROPERTY（性質，例如排序後長度不變；要寫出處，例如 `PROPERTY（規格第 3 條）` 或填參考樣本，沒寫算 SELF）算獨立來源；SELF 是把程式自己的輸出抄回來當答案。全部都是 SELF 會出 `~ WARN ORACLE_SELF_ONLY`。上面「期望值由獨立的 oracle 或手算表產生」就寫在這一欄。
  - `參考樣本`：視覺檢查、REAL_DATA、REFERENCE_IMPL 要寫比對用的樣本（參考圖、資料檔、參考程式的版本）；沒寫是 `~ WARN AC_NO_REFERENCE`。其他 AC 寫 `—`。
  - `預期` 裡的數字要帶單位（`200 ms`、`5 %`、`3 個`；L-400-22），結束碼與版本號除外；整欄同一單位時可以另加一欄 `單位`。沒帶單位是 `~ WARN AC_UNITLESS`。
  - 需求句可以用 EARS 句型寫：「當 <觸發>，系統應 <反應>」「在 <狀態> 時，系統應 <反應>」。
  - 選用的「維持條件」（5.0.0，KI-148）：修錯或改行為時，寫清楚哪些原本的行為不能跟著變：「維持條件：當 <情況>，系統應繼續 <原本的行為>」。可以當一條 AC 寫進上表；不寫也照樣通過，工具不檢查。

結果不寫在這裡，寫在 TASK REPORT 的 ACCEPTANCE 表。成品類交件另附常識閘門表（docs/07）。

## F. 安全與版控
照 docs/08。驗收條件和規格不准改，有問題回報 BLOCKED 由總監裁決（docs/02）。總監派工時記下本檔雜湊，交件時比對；改了會被查出來，但工具擋不住改動。本工單特別禁止：<...>

## G. 交付與停止規則
- DELIVERABLES：<檔案、commit / tag、審查包>
- 完成：一則 TASK REPORT 給總監（templates/TASK_REPORT.md）。
- 自己開的背景工作等到做完或逾時才交件，中間狀態寫檔，不用訊息說「我在等」（6.0.0）；真的卡住、或發現危險照樣馬上回報。
- 說「沒有／找不到／沒在執行」要寫查了哪裡、怎麼查；影響刪除或重做的，換一種方法再查一次（`docs/06b`，6.0.0）。
- STOP_AFTER_ROUNDS: 2
- STOP_RULES：同一根因到上一行的輪數還沒進展就停；超出 SCOPE 先問；超過測試上限 10 分鐘先停下回報；回報「做不到」或 GAP 時附 REFERENCES_TRIED（試過哪些外部做法、結果）。說「工具做不到」之前，先查官方文件和介面；查不到就寫「未查證」。
- 先用 DW 現有工具（2.3.0）：檢查、比對、等待、狀態整理先找 `tools/README.md`，自己寫的要說明為什麼現有工具不夠。
- 根因研究（2.3.0）：`ROOT_CAUSE_STUDY.md` 每一節先放「測試條件 vs 參考條件」表，再寫 WHERE / ALTERNATIVES / DECISION。
- 放寬量測標準前先做一次盲測；確認前舊標準照用（2.3.0）。
- 宣告一組做完前，核對資料夾、程式、提示詞是同一組（2.3.0）。
- 和真實影片對照（2.3.0）：每一種情境類型、在成品內並排；呈現方式（HUD、各階段鏡頭、切鏡時機、重播）也和真實轉播並排；設計原創，不複製別人的素材或標誌。
- 到 WORKER_LIMIT 就停（2.2.5）：寫 `HANDOFF.md`（`templates/HANDOFF.md`：做完什麼、還剩什麼、下一步、檔案路徑），回報 lead；lead 開新的 worker 從 HANDOFF.md 接續。
- RELEASE：<milestone | hotfix | none（預設）>（4.0.0，docs/02「發版」；hotfix 只給 P0／P1）

## H. 變更紀錄
只有總監能改本工單。REVISION 1 不用寫；之後每改一次加一列，再把新的雜湊告訴 worker。

| 版本 | 時間 | 誰改 | 原因 | 影響的 AC |
|---|---|---|---|---|
