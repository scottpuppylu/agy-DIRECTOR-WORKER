# CHANGELOG

版本號在 `VERSION`。專案導入時把版本號和 commit 一起記進 `DIRECTOR_OPERATING_RULES.md`（`BOOTSTRAP` 第 1 步），升級時讀這份，照「遷移」做。

- **MAJOR**：已經通過的舊檔案或舊設定會變成不通過，例如工具檢查的格式改了、`director_work.json` 的 `schema_version` 升級。一定附遷移步驟。
- **MINOR**：新增規則、文件、工具或選項，舊檔案照樣通過。
- **PATCH**：修正文字、修 bug，規則不變。

## 6.0.0 — 2026-12-24

MAJOR：整合和優化，並修實際專案用 5.1.0 時遇到的問題（KI-340～437；409 使用者說「這個不用」，415 使用者說「自主權過大也先拿掉好了」，兩件不做）。重點有四個：使用者提的要求自動追到成品裡、使用者的同意由總監讀懂而不是用關鍵字猜、檢查要說清楚查了什麼和沒查什麼、工單改成六欄。工單六欄都要有內容；舊工單照樣能用，沒有的欄位標「沒查」。5.1.0 會擋的都還會擋，放寬的只有「行為改變」寫明依據的那幾件。變體呼叫的幾個函式回傳格式有改，合併前先看「遷移」。

### 新增

- `tools/request_ledger.py` 和 `DIRECTOR/REQUESTS.md`（KI-347、KI-342、KI-343）：使用者提的每個要求一列，自動核對有沒有真的進到使用者拿到的版本。做出來沒人決定的成果、關著沒人管的開關、講過兩次還沒有檢查的糾正，也會列出來。工具只提醒；給使用者的正式版，還有要求沒結果（已修、不做＋決定編號、負責人＋叫醒時機）就不發，由總監檢查。使用者不用填表。
- `request_ledger.py` 另外查三種沒有登記的東西：
  - KI-373：每個工作樹裡改了沒提交、七天沒動的檔。結束回合時最多花 4 秒，沒查完會說，下次接著查。
  - KI-374：寫在程式碼裡的開關，照專案填的 `requests.switch_patterns` 查。沒填就在 `NOT_CHECKED` 寫明沒有查。
  - KI-375：表更新之後使用者又說了什麼，下一輪開頭列一次，由總監讀有沒有新要求（`tools/heard.py`）。
- `tools/have_it.py`（KI-340、KI-341）：派「做新東西」的工單前，自動查檔案、未合併的分支和紀錄裡有沒有做過，結果寫進工單；使用者說停做的東西又出現時會指出。
- `tools/consent.py`（KI-351、KI-372）：記錄使用者的同意。原話由程式從對話紀錄照抄。一次的同意只算一次、只算他看過的那個提交、說完 12 小時內有效；他說過「以後都不用問」的可以登記，之後就不再問（KI-418、KI-421）。
- `tools/check_scope.py`（KI-348）：檢查印出查了幾項、哪些沒查；查到 0 項視為檢查壞了。專案自己的檢查可以宣告範圍。
- `tools/notices.py`（KI-359）：回覆結束時的提醒到不了代理，改放待送信箱，下一輪開始時送達。
- 提醒只從一個出口說（KI-388）：一次工具呼叫最多 3 行，這次動作的先說，其餘下次接著說，不會丟；沒事不印。擋下的訊息不受影響。
- 每個檢查留下有沒有用的紀錄（KI-395）：`notices.py report` 列說過幾天、處理掉幾次；同一個問題隔天還在又沒人接，會請總監處理或寫明不處理的原因。只給建議，不自動關。
- 工具多久沒用看全部工具（KI-385）：`tool_use.py` 和 `doctor.py` 從對話紀錄算，以前只看綁在步驟上的，沒裝 hook 的專案看不到。
- 到期的事會自己提醒（KI-386）：派工沒人回、複審日、定時檢查；`gate_check.py --hash` 印的 DISPATCH 行自動帶 `ACK_BY=`（`ack_hours`，預設 6；專案暫停和用量停止的時間不算）。收尾時列出這個對話自己還開著的背景程式和預覽伺服器。`doctor.py` 多查：規則檔的 `@檔案` 載不進來、使用者最近選的權限模式和設定檔不一致。
- `tools/dw.py`（KI-386）：一個入口，七個指令（`start`、`dispatch`、`list`、`done`、`health`、`usage`、`pretest`），幫你叫該跑的工具，先說到期的事，最後說哪些沒查。原來的工具和參數照用。
- 反覆看紀錄和乾等（KI-426）：`poll_hint.py` 多看 Read 工具和「等 45 秒再看」；做完會通知的背景工作，第 2 次看就提醒。順便做別的事、使用者問起、工作已結束、查原因都不提醒。`report` 多一行占多少。
- 改了設計或決策、對話裡外部查詢 0 次，提醒一次（KI-403）：看改了哪種檔和真的查過幾次，不看字；小修不提。`hints.design_files`、`design_min` 可改。
- 提醒送到（KI-405）：對話壓縮後，還沒處理的重送一次；派出去的工單沒跑過派工前檢查，收尾時列出來；`dw.py` 列這個專案接了哪些防護、哪些沒接。
- `selftest.py --near [BASE]`：只跑地基和直接用到這次改動的測試，並寫還有幾組沒跑；不是發版證據。`--docs` 改成自己找出所有會讀文件的測試。
- 等同一個東西的合成一件（KI-396）：各工作線的 `WAITING_ON:` 寫同一個名字，就排成一組，擋最多、等最久的先看（`request_ledger.py waits`）。
- 狀態檔和正本不一致會列出來（KI-394）：例如工單已結案，接續檔還寫沒做完。
- 交件訊息固定三段（KI-399）：你要的做到沒、我替你決定了什麼、還有什麼沒做；`request_ledger.py handover` 從紀錄帶草稿，每項決定附一句能改回去的話。TASK REPORT 多一欄 `DECIDED_FOR_PO`。
- 給使用者的話裡，往後的日期要寫來源（KI-400）：工作途中和收尾只提醒；看不到「明天」這種用字寫的日期。
- `tools/series_check.py`（KI-345、KI-350、KI-368）：列出回傳格式變了的函式和五個版本裡叫用它的每一行；合補丁前先跑各版本自己的測試；找出改了內容卻沒換版號的補丁。
- `tools/wait_for.py`（KI-361）：等背景工作，做完、死掉、沒動靜、時間到都會結束，並說明是哪一個。
- `selftest.py --docs`（KI-350、KI-362）：動到必讀文件時跑的一組測試，含必讀大小。
- 刪資料夾的同意更準（KI-372、KI-418）：
  - 使用者的話裡要有資料夾的名稱或完整路徑。句號、`./`、`..`、`/`、`~`、句子裡的單一字母都不算；整個磁碟不能用同意放行。單一字母的名稱寫成 `` `b` ``、`./b` 或清單裡自成一行就算。
  - 名稱怎麼寫都認得：`old_data/`、`./old_data`、反斜線、完整路徑。以前結尾多一條斜線就會誤擋。
  - 記錄同意時一起記下資料夾裡有哪些檔。之後多出來的檔不算在內，刪之前會停；把多的搬走，原本的同意還能用。只比檔名，不比內容；檔案太多、6 秒看不完的，只比看得到的部分。
- 平台版在 `VARIANT.json` 多兩個選填欄位：`hook_files` 寫自己的掛鉤檔在哪（KI-405、KI-422），`dw.py`、`migrate_check.py`、`install.py rollback` 照它看，不再說防護都沒接；`scratch_folders` 寫自己的暫存夾名稱（KI-369）。沒寫就和以前一樣。
- 平台版可以寫自己記同意的指令（KI-418）：`VARIANT.json` 的 `consent_command`，例如 `"adapters/other/consent.py"`，後面可以接固定的字；提示裡印的就是它，沒寫就是 `tools/consent.py`。讀對話的模組可以多給 `id_of(entry)`（任何一行的編號，不管誰寫的）和 `WORTH`（使用者的話所在的行一定有的字）。
- 平台版還可以在 `VARIANT.json` 寫這些，沒寫就和以前一樣：
  - `rollback_command`：自己的退回指令，連平台的部分一起退；升級完印的就是它（KI-418）。
  - `hook_files` 寫 `{"none": "理由"}`：這個平台沒有掛鉤檔。健康檢查照實說沒查，不算接上（KI-405）。
  - `compact_window` 寫 `{"none": "理由"}`：這個平台沒有對話壓縮門檻的設定，升級就不問要不要改（KI-360）。
  - `read_and_go`：自己有哪些看字的檢查，可以由總監讀過放行（KI-404）。
  - 讀對話的模組可以多給 `calls_of(entry)`（這一行跑了什麼、結果如何）和 `same_host(kept, source)`（兩個檔是不是都是平台自己的對話）。讀不懂時，記同意會改看這個專案的 git 設定檔有沒有動過，並印 `NOT_CHECKED`；要看「檢查跑過沒」的就拒絕（KI-018）。
  - 動手前先問一次的平台，叫用時加 `"look": true`：先問不用掉次數，真的做才算；問過之後看不出有沒有做，就算用掉（KI-372）。
- 對話紀錄的專案資料夾是連結（junction、symlink，例如搬到別的磁碟）時，記錄過的同意照樣算數（KI-380）：兩邊都用真實位置比對，只認平台自己 `projects/` 底下列出的連結，別處的檔案、別的專案的同意仍然不算。同一類的比對一起改：`delete_guard.py` 的保留／回收清單、`usage_line.py` 的收尾檔、`audit_log.py` 的紀錄檔、`inject_scan.py` 的排除清單。
- 印給人照跑的指令，路徑都加雙引號（KI-381）：專案路徑有空白時照樣能跑。改了 `heard.py`、`guard_check.py`、`release.py`、`prior_art_check.py`、`audit_log.py`、`gate_check.py`。
- `REQUESTS.md` 同一列兩欄寫同一個開關、提交或檢查時，只看一次、只提醒一次（KI-382）。
- `tools/selftests/test_*.py`：新測試組放這裡，`selftest.py` 會自己找到並一起算。
- `selftest.py --jobs N`（KI-379）：同時跑 N 組，組別和檢查不變；每組跑完就印進度；一組當掉算那一組失敗，其他照跑。`release.py` 預設同時跑 6 組。
- `selftest.py --part K/N`、`--without-git`、`--learn`（KI-391）：雲端測試分成幾份並行，沒有 git 的那一輪只跑會找 git 的組；名單和分法都由程式從實際紀錄算出，漏一組就失敗。檢查一個都沒少。
- 專案有什麼，一個指令看完（KI-390）：`dw.py health --map` 列出每樣東西的類別、用途和狀態，全部從檔案讀。平常只說多了什麼、少了什麼，和值得整理的事實（兩個檔有相同的一段、已被取代還有人用、沒人提到的工具、連到不存在的檔），每件說一次；只列出，不刪不搬。要新增工具、測試或規則的工單，會列出最像的現有項目，寫一行「併入」或「另開」。
- 合併前先試（KI-401）：交件時自動試合各工作區還沒合併的分支，先說誰和誰撞在哪些檔；不動分支和檔案。沒撞在一起只代表文字合得起來，功能要另外測。
- 同樣的測試不重跑（KI-393）：專案把自己的檢查登記成可沿用後，內容、指令、環境都沒變就引用上次通過的紀錄。失敗過的、每第 10 次、發版前的全套都照跑。
- 開新對話就自動看換手清單（KI-394）：對不上的列出來，不擋開工。用 `setup_project_settings.py --resume-inject` 安裝時一起裝上。
- 額度重置後隔多久醒，專案可以自己定，最少 1 分鐘（`project_rules` 的 `wake_margin`，附使用者說的那一行）；沒定照舊 2 到 3 分鐘。
- 派工前列出最像的三個同類檔，交件多一行「同類查了哪些」（KI-392）；列出以前的結論，再犯過的排前面，一條都沒有也會說用什麼找的（KI-420）；引用決定編號的那一行和當時的原話並排（KI-420）。都在 `dispatch_check.py --order`，也能單獨用 `have_it.py siblings`、`lessons`、`decisions`。
- 一本帳（KI-420）：七種事實各一份正本，`docs/02` 寫清楚放哪、誰寫、什麼時候寫。
- 子代理做太久會提醒（KI-425）：超過 150 步或壓縮第二次，提醒它做完手上這件、寫交接、結束，也讓總監看到；只提醒一次，不擋存檔、不中途砍。`rule_hints.py long-agents` 列出超過的。
- 防重犯（KI-420）：同樣的錯記一條結論、為什麼、靠什麼守住；動手前先對（`docs/02`「不再犯同樣的錯」、`templates/ANTI_REPEAT_INDEX.md` 多三欄）。
- 照專案規則要登記（KI-421）：讓位的那一條要對得到使用者說過的話；六件先問的事，規則檔的字只當線索。
- 新工單範本（KI-416）：六欄加 14 張說明頁，用到哪一頁才附哪一頁，由總監照表挑；還沒證明送得到的平台，14 頁全部附上。表頭和驗收表的寫法沒變，舊工單照樣能用，5.1.0 判不過的一樣判不過。
- `regress_all.py --kept`（KI-407）：列出上一版提供的每一樣東西（工具、選項、規則、設定、範本、文件章節、測試、檢查），逐項核對還在不在；搬走或改做法的要在 `tools/KEPT.json` 寫去處和依據，沒寫的不能發版。另拿上一版自己的自測來跑新工具，每一次呼叫兩版都做、逐筆比；真的工單逐欄弄壞也比一次。上一版擋、這一版放過的，要有使用者原話或真的誤擋例子，否則不能發版（KI-419）。只有舊版才會做的呼叫，也把同樣的輸入直接給兩版比，不留「沒比到」。專案整合時也能用。
- 動作紀錄完整保留代理看到的訊息，最多 2000 字；原本 500 字，6.0.0 的訊息較長，結尾會被截掉（KI-407）。
- 升級斷掉能接著做，也能退回（KI-422）：`install.py` 認得出上一次斷掉的安裝，再跑一次就接完；安裝時印的那一行 `~ BACK` 一個指令退回，新紀錄留著、專案的檔案不動、「以後都不用問」的同意停用。升級時順便建空的問題總表和防重犯索引。同一秒做好幾次、或電腦時鐘往回調，備份也不會互相蓋掉，退回一定用最後那份。
- 升級時問一次（KI-360、KI-422）：DW 以前寫的 25 萬門檻要不要改、專案關掉的檢查要不要繼續關，列成一份一次問完；沒回答就照使用者原本的設定，紀錄在 `DIRECTOR/UPGRADES.md`。
- 「停下前先檢查」可以用設定接上（KI-405）：`setup_project_settings.py --stop-gate`，或設定檔寫 `stop_gate_hook: true`；`--stop-gate-only` 只加這一個掛鉤，其他設定不動。升級的專案有掛鉤、但沒接這個檢查的，只問一次要不要接，不接照常能用。
- 裝完自動試跑專案自己的檢查一次（KI-405）：跑不起來的列出來，安裝照樣完成。
- 舊版本號只認「規則包的名稱後面緊接著的版本」（KI-404）：同一行只是剛好有別的版本號，例如 `DW needs Python 3.11.0`，改成提醒請人讀，`migrate_check.py --write` 不再改它；以前會把 Python 的版本改掉。
- `doctor.py --local-checks`（KI-370）：專案自己的檢查載不起來或格式不對時指出來，不再默默跳過。

- 前幾版留下的小限制（KI-402）：
  - 機密寫進檔案後，整個資料夾搬走或複製，新位置的檔照樣不能印出來；`mv .env b.txt` 也一樣。搜尋整個資料夾時，真的會印出機密那一行才擋。
  - 單一對話檔是連結時，刪除或改寫它實際的檔也會擋。
  - `git push 遠端 :分支` 照舊不放行，訊息會寫出可以放行的同義寫法；使用者點名的遠端分支，在 `--hook pre-tool` 也能刪了。
  - macOS 的喚醒排程多一個雲端工作 `macos-wake.yml`，用真的 launchd 跑一次；候選分支改到喚醒工具時自動跑。
  - 修正 macOS 喚醒：以前時間到會先把自己的排程登出，系統就把它自己也關掉，指定要打開的東西沒有打開、排程檔也留著；現在先打開、先刪檔，最後才登出。已在真的 macOS 15 上跑過：準時響、有打開、排程有清掉。

### 行為改變

- KI-430：`git filter-branch --all`、`python -c` 裡用 `shutil.rmtree` 刪除、寫在指令裡的 Python 去推送，以前不會停，現在和直接打指令一樣先問。
- KI-433：掛鉤收到的資料開頭有 BOM 或是 UTF-16 時，守門以前讀不懂就放行，強制推送也會過；現在讀得懂，照平常檢查。
- 用量數字變準（KI-389）：`usage_report.py` 以前把接續或分岔的對話重複算，一個實際專案 3026 次呼叫其實是 1703 次；現在和 `usage_mix.py` 同一種算法，舊版印的數字可能偏高。
- 推送前的檢查少問 git 幾次（KI-387）：一次推送從 5 次降到 3 次，同一行裡同樣的問題只問一次；判斷不變。

安全（KI-408～410）：
- 使用者答「不可以」不再被當成同意。放寬安全設定和驗收，要有總監讀完上下文後的判斷，外加一格原話出處；程式只查有沒有記、原話對不對得上，不從字面猜意思。
- 暫停旗標的檔名只有一個來源。舊安裝看 `PAUSE.flag` 的也擋得住；`pause_ctl.py --hook pre-tool` 沒給資料夾時自己找專案的 `DIRECTOR`。
- 外掛工具第一次用時停一次，請代理看清楚它會不會花錢、寄出、刪除、公開。名字帶這些字的，總監用 `consent.py tool` 登記是哪一類才會執行：`查詢`、`可還原` 以後不再問；`花錢`、`送出`、`刪除` 每一次都要對得到使用者的同意。`view_`、`show_`、`fetch_` 這類開頭但帶這些字的（`view_update_settings`）也一樣先停、等登記；`get_`、`list_` 等 5.1.0 就不問的照舊不問（KI-419）。
- 在一個對話裡的同意，不會直接用到使用者也在用的另一個對話（KI-418）：他可能在那裡說了先不要。總監讀過那邊的話才算。只說過一次的同意，工作線不能拿來用，和 5.1.0 一樣：工作線回報，由使用者說話的那個對話執行。長期同意各對話都算。
- 停下的訊息只寫走得通的路（KI-418）：`cp`、`sed -i`、`>`、`find -exec` 這類寫法記不了同意，會說明原因和可以改用的寫法。
- 登記同意的指令，真的執行才算（KI-417）：報告、搜尋、提交訊息、註解提到它的名字，不再被停；here-document 裡的 Python 用 subprocess 真的跑，以前漏掉，現在照停。看不出會不會執行的照停，並寫出是哪一段。`--hook pre-tool` 也會查是誰在登記。
- 對話紀錄一行一行讀（KI-427）：以前核准規格時會把整份紀錄放進記憶體，2 GB 的紀錄會用掉 13 GB 以上；現在不到 100 MB。讀不到就說沒查。測試也不再讀使用者真的對話。
- 沒有裝 git 的電腦，在 repo 外面也能記錄使用者的同意；記不了時說明原因，不再直接當掉（KI-418）。`status_gen.py --help` 在不是 UTF-8 的主控台也印得出來。
- 待辦寫「卡住 等回覆」算有寫原因，不再被當成沒做完（KI-407）。
- `status_gen.py` 會讀送件帳（KI-424）：訊息寄出卻沒有送達的工作線，寫成「已寄，沒送達」，不寫正在做。
- 同意一次只算一次（KI-418）：綁當時的提交編號，多了新提交要先告訴使用者；用過就結束（同一個指令 10 分鐘內重跑算同一次）；他說完 12 小時後失效，和 5.1.0 一樣。
- 以後都不用問的，要登記（KI-421）：`consent.py grant --always` 對得到使用者說過的那一則訊息才能登記，寫明遠端和分支；隔天、新對話、工作線都照用，他後來又說的話仍要先讀。規則檔裡的字誰都能寫，只當線索，不會讓任何動作放行。強制推送、改歷史、刪整個資料夾不能登記；花錢的要有上限；別的專案不通用。
- 要先問使用者的動作，沒有同意的紀錄就停，不分模式（KI-418）：推送、公開或送出、刪除、花錢、放寬安全設定。5.1.0 的提醒模式只提醒；平台設成不詢問時，詢問模式也等於放行。查詢、試跑、找得回來的刪除和這次工作自己建的檔不停。五個版本共用 `hook_guard.asks_first`。
- 使用者說「做完就發」（KI-418）：做完、檢查通過、內容沒再變、他沒改口，就直接發，不受 12 小時限制。程式從對話紀錄確認檢查真的跑過。
- 「同意那一格」只有一種格式：同意／不同意／不確定、依據哪一句原話、訊息編號、涵蓋範圍。不同意和不確定都不放行，要再問使用者。原話太長放不下時會寫還有幾句沒看、用 `consent.py show` 看，看完才能記同意。
- 工具名字只用來決定要不要先問，不再決定擋不擋；刪除類和 5.1.0 一樣（工作線擋、總監詢問）。Antigravity 的 `call_mcp_tool` 先取出裡面真正的工具名。

專案規則最大：

- 這一版新增的預設都可以由專案改掉：`director_work.json` 的 `project_rules` 寫哪一條、怎麼做、依據在哪個檔。照專案的做，不擋，記一筆 `rule_override`，`doctor` 會列出來。

查了才算過，存檔不擋（KI-411、KI-412）：

- 工單的等級寫法認不得（例如 `SDD Strict / Gate 0-1`）時，照最嚴的 Strict 查，並說出來；5.1.0 會當成不用查。升級前就有的舊工單只標 `NOT_CHECKED`，不擋手上的工作，也不算通過。版本寫法認不得的一樣。沒給證據資料夾時，`--match` 會列出哪幾條的證據沒有讀。
- 工單的範圍、禁止範圍、驗收寫「相關檔案」「適當」這類字，和 5.1.0 一樣不通過（KI-419）。真的就叫這個名字時，總監讀過記一句理由就通過。專案有設修正輪數上限時，句子裡寫的輪數照查；講的是別的輪數，就用 `STOP_AFTER_ROUNDS` 單獨寫。

- 檢查工具什麼都沒查到（空資料夾、空檔、沒有可比的東西）時印 `NOT_CHECKED` 和原因，結束碼 3，不再印 PASS 或 OK。讀不到檔案照舊是 2，沒通過是 1。共 17 支工具改了；`dispatch_check.py --order` 和 `pre_tr.py --dry-run` 仍是 0，但寫明沒有查。
- 用量到停止線、暫停、重複呼叫時，`git add`、`git commit` 和寫接續檔都照常執行；密鑰檢查照舊。
- 掛鉤收到的內容前面有位元組順序記號（BOM）或是 UTF-16 時照樣讀得懂。Windows PowerShell 在主控台是 UTF-8 時會自己加 BOM，5.1.0 的守門讀不懂就放行，強制推送也擋不住。去掉記號還是讀不懂的，和以前一樣不擋，只在 `.dw_state/hook_input_unread.jsonl` 記一行（時間、哪個掛鉤、多長，不記內容）。
- 守門的程式自己壞掉時（KI-419），只有讀檔、存進度、修復照做，其他先停，總監也一樣。5.1.0 語法錯或規則檔壞時，推送和刪檔都照跑；檢查途中出錯時，工作線連讀檔都停、總監只是被問。掛鉤改由 `safe_hook_guard.py` 起動，更新設定時會自動換過去；`safe_hook_guard.py --restore` 換回上一個好的版本，由總監執行。
- 看文字判斷的檢查（KI-404）：擋得到的照舊擋，擋下時多印一行指令 `READ_AND_GO`。總監讀過、確定沒有問題，用 `consent.py judged J-編號 同意 --note "理由"` 記一句就放行；理由寫進規則改動紀錄，內容一改就要重讀。工作線和子代理不能用；花錢、公開、刪除、放寬安全、換大方向、動到使用者明說要的，照舊要他本人同意。用在哪 16 種檢查，見 `tools/README.md`「看文字判斷的檢查」。
- 狀態檔集中一處（KI-371）：專案有 `DIRECTOR/` 就全部放 `DIRECTOR/.dw_state/`，沒有就放 git 根目錄；以前 hook 在哪個資料夾啟動就寫哪裡。舊位置的檔第一次用到時抄過來合併，原檔不動；抄不成就繼續用舊的。每個工作資料夾各自一份，`state_dir` 自己指定的照舊。
- 沒人記得跑的檢查改成自動跑：登記的檔（`project_rules`）寫進設定當場試讀，讀到 0 筆會說（KI-420）；`doctor.py --local-checks` 真的把專案自訂檢查跑一次；換對話接手時對換手清單，換帳號或平台卻沒有新清單會說（KI-394）；`KNOWN_TRAPS.md` 在交件時掃這張單改過的檔（KI-405）。
- 專案自己的要求清單、凍結清單也能登記（`project_rules` 的 `requests_file`、`frozen_file`，KI-420）；沒登記的照舊用 DW 的檔名。
- 三個小工具（KI-371）：注入掃描包在專案自己的程式裡，不再誤報沒裝；`status_gen.py --config` 可以直接讀 `director_work.json` 的 `status`；`--margin` 可以寫 `180s`、`3m`，只寫數字照舊。
- 交接小考的答案和紀錄數字不同（版次 2 對版次 3）算答錯（KI-404）；5.1.0 只比字，會算對。
- 只提醒的字詞檢查改看事實（KI-404）：例行工單的範圍寫了還不存在的檔、計畫表沒寫工單或證據的列、兩張工單用同一個工作資料夾、總待辦寫「未完成」被當成完成，都會說。只認得固定字的，會寫明請自己再讀一遍。

待辦和歸檔：

- 待辦只有寫明 `BLOCKED`、`卡住：` 或加上 `UNBLOCK_AT` 才算卡住；內文提到「卡住」的不算，會提示怎麼標。
- 成果的狀態欄寫了決定的字（已放進、不用…）才算決定了；「不用急，之後再看」不算。
- `resume_archive.py` 只搬標了完成的段落。沒標的列成 `ASK`，確定做完了用 `--done 起-迄` 指定。

不靠加詞表，多看紀錄（KI-383）。5.1.0 會擋的字句檢查全部照舊，另外多查事實：

- 驗收：`gate_check.py --strict` 也查 `PO_ACCEPTANCE:` 指到的紀錄在不在、有沒有綁定成品和 PO 的回覆。
- 時間：紀錄欄位（`UPDATED:`、`ts:`、`RAN` 等）晚於現在，就算同一行寫著計畫的字也擋。
- `dispatch_check.py --order` 一次查完欄位、驗收和範圍，不用再另外跑 `gate_check.py --order`（KI-384）。
- 6.0.0 的工單，六欄、「想過」和索引的重點空白，或只寫「無」「-」「x」「待確認」，派不出去（KI-398、KI-384）。他直接給做法就寫「照他說的：原話」，只跑驗證就寫「不用，只跑驗證」；`DW_RULES` 是舊版的工單不受影響。
- 沒裝 hook 的專案，`doctor.py` 會說明為什麼沒有使用紀錄，並列出要由總監自己安排的工具（KI-385）。
- 停下來時印的那一行可以放心照貼（KI-418）：只寫要記的那一個動作，每個字都加好引號，PowerShell、cmd、sh 都不會執行到裡面的東西；加不了引號的寫成 `--words64`。以前會把整行照印，貼上去就把被擋的指令跑掉。
- 對話紀錄沒寫那句話是誰送的（舊版 Claude Code），別的對話送來的也長一樣，所以不能拿來記同意；規格的核准從「已核對」改成 `UNVERIFIED`（`why=NO_SENDER`），只警告、不擋。使用者要做的：更新 Claude Code，或在選項卡上點選一次，就算已核對；平台自己的掛鉤當場收到過那句話的，用 `consent.own_proof` 接上也算（KI-018）。
- `guard_check.py` 在裝好的專案裡不再固定失敗：專案沒有 `docs/`，改用一行說明哪些文件沒比對，對到的測試照查；基板倉庫裡手冊寫錯或不見照樣失敗（KI-186）。
- 平台版倉庫跑基板的文件測試，不再要求它自己的 README、CHANGELOG 照抄基板的句子；沒看的印 `NOT_LOOKED_AT here:`。
- 電腦很忙時答案不變：`consent.py` 直接讀檔找紀錄位置，不等 git；`hook_guard.py` 分得出「git 逾時」和「真的沒有這個遠端」，逾時不放行，並請你再跑一次；`pause_ctl.py stop` 讀不到程序清單時說沒停任何東西，不再印 `DONE`。

使用者的同意（KI-351、KI-372）：

- 程式不再用詞表判斷「同意」或「不要」，舊的詞表全部刪除。它只查四件事：話真的是使用者說的、原文對得上、動作和對象一樣、核准後使用者有沒有再說話。沒登記長期的，照 5.1.0：一次一件、一個對話、12 小時內。
- 六件先問的事：花錢、公開、刪除、放寬安全、換大方向、動到他明說要的。動手那一刻停，有同意紀錄才過，每個模式都一樣。前四件程式看得到；後兩件由總監停下來問。
- 初衷卡第一版使用者確認；之後總監依他的話更新、重算指紋再派工；用 `spec_gate.py approve --director --quote "他說的那句"` 自己存檔，不用他再回一句，並列出要告訴他的改動；總監加或改寫 `PURPOSE.md` 也不再問，改掉的舊句和新句會列給他看並記進紀錄；拿掉任何一句（條目、段落、標題）才問（G55，比 5.1.0 寬，登記在 `KEPT.json`）。here-document 裡的 Python 真的推送，現在照推送停；只印出那幾個字的不停。刪掉他明確要的、花錢、公開、刪除、放寬安全、縮小他的決定權，要重新確認（KI-406）。
- 小東西（改錯字、換顏色、調數字）總監可以自己修，不開工單；碰到六件先問的事、登記過的核心檔、他說過重要的都不算小。
- 核准之後使用者又說話，動作前停一次並列出全部沒讀的話；總監讀完記一次「仍有效／改了／取消」就繼續。使用者不用多做事。
- 使用者在代理工作到一半時打的字、從手機送來的訊息，現在都讀得到。
- 一次刪好幾個檔（`Remove-Item a.txt,b.txt`、`@('a','b')`、管線、迴圈、`cmd /c del a,b`）和刪一個檔一樣先問；git 裡有的乾淨檔、不存在的檔、自己這次建的檔照樣不問（KI-418）。以前逗號連寫會被當成一個不存在的檔名。
- 升級留下的備份資料夾 `adapters/名稱.bak-…` 不再被當成另一個平台（KI-192）。
- 刪除類的動作，對象名稱要出現在使用者的話、他回答的那則訊息、選項卡或清單檔裡。
- 強制推送、改寫歷史、`git reset --hard`、`git clean`、刪主分支或已發布的標籤，和以前一樣，有同意也不能放行；後兩個 git 指令會說明改用存檔點或只還原點名的檔案。刪一個點名的資料夾，5.1.0 有同意也擋；現在他看過內容清單、同意並記下那一次，才放行。

收尾和派工：

- 收尾檢查改看事實，不看用了哪些字（N13）：這一輪改過成品，之後沒有跑過、看過，就停一次；寫「沒測：原因」也可以。git 忽略的檔和 git 外的程式也算成品；`DIRECTOR/` 紀錄、git 沒收的文件、執行輸出、暫存資料夾不算；草稿跑過、看過才複製到位的，算驗證過；發訊息不算看過成品。說「已上線」但沒驗證會停，以前不會。沒改東西、說做完時，貼的輸出在這個對話裡沒有任何工具跑出來過，或拿來當證明的是這個對話沒讀過也沒寫過的舊檔，和 5.1.0 一樣停一次：寫「出處：從哪裡來的」或「沒測：原因」就放行。引用同一個對話較早的輸出、用「…」縮短、使用者自己貼的、只是解說、沒貼輸出，都不停；對話壓縮過、紀錄不完整時不停，會說沒有核對。比 5.1.0 寬的有兩種，都是 5.1.0 的誤擋：驗證過但回覆沒貼輸出、驗證之後只改錯字，不再停。讀不到對話紀錄時照 5.1.0 看字。`po_source_strict` 照舊有效。交件的檢查（`gate_check.py --final`、`--report`、`delivery.py`）照樣擋。
- KI-344、KI-354：叫別人動手改專案檔案要有工單；派出去沒寫工單時 `rule_hints.py` 會提醒。工作線、子代理、沒登記的對話改到專案的檔案又對不到工單，`hook_guard.py` 每個對話停一次（`NO_ORDER`），寫明是什麼就繼續，總監收到一行。登記過的核心檔（`runtime.roles.core_files`）沒有工單就一直停。查資料、寫文件、跑測試、總監改小東西不停；專案可以用 `project_rules` 的 `order_first` 關掉。總監轉達時加了使用者沒說過的條件也會提醒。
- KI-379：逾時、單獨重跑才過的測試組會登記；同一組第 2 次沒寫原因、第 3 次沒有工單，就不算通過（`repeat_groups.py --flaky`／`--why`／`--fixed`）。
- PowerShell 的 `-ErrorAction SilentlyContinue` 這類參數值不再被當成檔案：以前 `Copy-Item a b -ErrorAction Stop` 會把 `Stop` 當成目的地，真正寫到的 `b` 反而沒查（受保護的檔也一樣）。
- KI-420：`gate_check.py --final` 找不到已知問題總表、防重犯索引，或一列都讀不出來，印 `NOT_CHECKED`；用 6.0.0 工單的專案會擋，舊專案只提醒；放在別處或沒有，用 `project_rules` 寫明。`plan_check.py`：換掉標了「地基」的舊結論要有使用者原話；沒給索引或總表會說沒查。
- `gate_check.py --final` 多查給使用者的交件訊息（KI-399、KI-400）：少一段、有決定沒告訴他、日期沒寫來源，用 6.0.0 工單的專案會擋，舊專案只提醒。
- KI-423：`release.py` 少了已知問題總表、少一列、有一項沒負責人，或上一版有的檢查和標籤不見了，一律停，不再印 SKIP；派工前的提醒遇到太大的總表會說沒有讀。
- 總監可以自己修小東西（使用者 12-22：「小東西甚至可以讓總監自己修」）：`consent.py small --why 改了什麼 檔案` 記一句，`--hook pre-tool` 就放行那幾個檔和它的提交。核心檔、六件先問的事照停。
- KI-363：工單檔不存在就不派出；工單編號和別張重複，或蓋掉已做完的工單時指出，並給下一個空號。
- KI-355：語言檢查也看工作途中的說明，不只看最後一則。
- KI-357：接續檔開頭比內文舊、要求清單很久沒有人更新時提醒。
- KI-360：壓縮太頻繁，或壓縮後離門檻太近時提醒，並附建議的門檻。沒寫過門檻的專案預設 40 萬（原本 25 萬）；已經有數字的專案不會自己變，沒加 `--window` 也不再改回預設值。
- KI-426：以前照說明裝的 `poll_hint.py` 掛鉤，重跑設定時換成新的範圍；專案自己訂的範圍和 hook 不動。
- KI-361：自己把工作丟到背景（`&`、`nohup`）時提醒，因為平台不會通知它做完。
- KI-376：清掉工作樹之前，列出會跟著刪掉的、被 git 忽略的檔；只有可重建的不提。刪掉含 `.git` 的資料夾之前，也列出別處靠它的工作夾、沒推上遠端的提交、暫存和沒提交的修改。
- KI-371：待辦內文提到以前的額度，不再被當成在等額度重置。

規格閘門：

- KI-352：`spec_gate.py approve --from-chat` 自己找這個對話的紀錄，可以事後補記；原話是在更早的對話說的，會到這個專案更早的對話找，並先列出他之後在這裡說的話給總監讀。有紀錄卻哪裡都找不到那句話，不算同意，會列出來請總監再問一次。平台沒有紀錄時照舊記成 UNVERIFIED、不擋（KI-223）。只有代理自己說的，仍然不行。
- KI-354：關閉紀錄可以只對一個對話有效。
- KI-365：專案在 `tools_not_used` 寫明不用規格閘門和原因時，印 `NOT_USED`，不報 FAIL。

其他工具：

- KI-358：變體把動作紀錄和注入掃描合成一個 hook 時，`setup_project_settings.py --apply` 不再把它換掉；寫入後少了原本會跑的程式會報 `FAIL`。
- KI-364：暫停時可以 `git add` 和 `git commit`，先存檔再停；開暫停時列出還沒交件的工單。
- KI-365：`doctor` 認得 `permissionDecision: deny` 這種擋法。
- KI-366：密鑰遮罩不再遮一般程式碼，例如 `token=token`、`new RegExp(...)`、型別註記。
- KI-367：規則工具放在別的資料夾名稱時，使用紀錄照樣算；`known_issues_check.py --repo` 接受中文層名；`doctor` 說明用的是哪一份設定檔。
- KI-369：代理可以刪自己這個對話暫存夾裡的子資料夾。只限對話紀錄裡查得到是它自己建立的、而且沒有報告、送審包、接續檔或工單提到的；別人的、搬進來的、腳本產生的照擋。PowerShell 的 `-ErrorAction SilentlyContinue` 這類參數照參數讀，不再當成第二個路徑；看不懂的參數照擋。
- KI-346、KI-349：安裝和升級不再把規則檔裡的檔名當成版號，標題行也會列出要改的舊版號。

總驗收找到、這一版修好的：

- 比 5.1.0 寬的地方：初衷卡還沒核准時，小修直接放行，不用先談需求（KI-354）。依據使用者的話：「小東西甚至可以讓總監自己修」。只看事實：已經提交過的文字檔、不是登記的核心檔、不是要先問使用者的六件事、一次 3 行以內、還沒提交的小修合計 3 個檔 10 行以內；只含這種小修的 `git commit` 也放行。新檔、整份重寫、超過的照舊等初衷卡。每個對話只提醒一句。平台版的掛鉤在擋下之前先問 `spec_gate.small_fix(call, director)`。
- 最終檢查和交件草稿不再把 DW 自己的範本檔、安裝備份當成給使用者的交件訊息；照安裝清單認，不看檔名（KI-399）。`have_it.py` 找做過的東西時也一樣。
- `migrate_check.py --write` 不再把 5.1.0 專案的禁改清單改窄（KI-314）：`README.md` 從 5.1.0 起就是「任何資料夾」，只有原本更舊的專案才改成 `/README.md`；做完的工單、升級後才寫的工單都不動；不知道原本哪一版時只提醒、不改。
- 退回說明改成「照安裝時印的那一行 `~ BACK`」（KI-422）：四個平台版的備份名稱帶編號，照舊說明打 `--version 5.1.0` 找不到。現在打了會直接印出那個平台要跑的完整一行；那一行弄丟了，試跑 `install.py rollback` 會再印一次。
- 取消一個時機不必用固定寫法（KI-342）：決策登記新增或改過的一列，只要提到有人在等的編號（任何前綴），`request_ledger.py check` 就問還算不算數。總監讀過用 `request_ledger.py mentions --key M-… --answer 算數｜不算` 回答一次，之後不再問；答「不算」就列出在等它的事。程式不猜那句話的意思；原本三種固定寫法照舊直接列。
- 密鑰遮罩把 5.1.0 抓得到的抓回來（KI-366）：沒加引號、沒有數字的密碼（`DB_PASSWORD=mysecretpassword`、`API_KEY=prod.key.live`、`password=correct_password(1)`）照樣遮。預設都遮，只有看得出是程式碼的才不遮：值和名字相同、冒號後面的型別、`new X(...)`、讀環境變數、函式呼叫、`None`／`true` 這類空值和真假值，以及 `id-token: write` 和網址裡的埠號。`.env`、`.ini` 這類檔只放過 `${X}` 這種引用；分不出來就遮。
- 測試版發得出去：`1.2.0-beta.1`、`1.2.0-rc.1` 通過 `release.py`，在 GitHub 標成測試版（不是最新版），也不改儲存庫說明。`+` 後面只放平台編號，寫成 `+beta.1` 會停下並印正確寫法。測試版的序號每個版本從 1 開始；大版本的升級說明仍和上一個正式版比。
- `dw.py done` 自己找證據資料夾去對；報告寫的證據找不到，列在「沒查」而且不說 OK。檢查沒過時，原因那幾行也直接印出來，不必加 `--all`。
- 交件草稿的「還有什麼沒做」列出有主的延後、還開著的待辦、等使用者決定的題目（KI-399），不再只看要求表。
- 安裝時建的空表算合格，`dw.py list` 不再說它讀不到；表裡有資料但欄位對不上，照舊算沒過。
- 安裝時專案紀錄還沒建好，防重犯索引、已知問題、要求這三張表在第一次派工前自動補建（`dw.py dispatch`、`dispatch_check.py --order`），不用再裝一次。
- 升級時問「這個檢查要繼續關著嗎」，寫清楚關掉以後仍然不放行的：強制推送、會丟掉東西的 `git reset --hard` 和 `git clean`、格式化磁碟，同意了也不由 AI 做，要使用者自己執行；會刪掉拿不回來的東西時每次先問。
- 安裝和檢查時的掛鉤測試不再拿走等著送的提醒：以前第一次會假失敗（`HOOK_FAIL`），提醒也跟著不見。
- 升級後的 `NEXT` 印出全部要做的事：平台版在 `VARIANT.json` 寫 `setup_command`，升級就多印一行可以直接跑的指令，換上那個平台自己的部分，不用去變更紀錄裡找。
- 工單的基準寫 `HEAD`，派工時自動換成當下的提交編號，雜湊用換好的內容算；以前提交之後變成自己比自己，超出範圍的提交也會過。已經派出的不改，收件時 `scope_check.py` 會講。還沒有任何提交的專案，派工時提醒先提交一次。
- `stop_gate.py leftovers` 照專案自己設的接續檔上限（`resume.max_bytes`）；升級問到關掉的提醒，寫出那條提醒在說什麼；寫明沒有待決頁的專案，不再要求補 `PO_PAGE_PINNED`；`request_ledger.py later` 也列出表裡還缺一格的項目，和 `check` 一致。
- 三張空表只在專案還沒派過工時補建；派過工的專案少了哪一張，照舊寫「沒查」，不用空表蓋過去。防重犯索引是空的，派工時也寫「沒查」。
- KI-434：提醒不再說「這個動作會執行」。別的檢查同時擋下時，兩句話會互相矛盾，真實對話裡碰到兩次。現在只說「這一項檢查不擋」。`loop_guard.py` 的重複提醒也一樣。
- KI-437：檔名裡有 `$` 的檔案（例如 Word 留下的 `~$報價單.docx`）可以點名同意刪除，不用使用者自己動手。檔名要用單引號或跳脫字元寫；變數和萬用字元仍然不算點名。

### 規則檔改動

- `PURPOSE.md` 初衷 9（KI-413）：總監和使用者一起把成品想出來，主動查別人怎麼做、提更好的做法和不同意見；以前的規則偏「照他說的做」，成品會被他說得出來的程度限制。
- `docs/02_work_orders_gates.md`（KI-397）：同一串事手動做到第三次，總監判斷要不要做成固定做法；先查有沒有現成的。
- `PURPOSE.md` 整份更新：初衷 11 條、核心 12 項。依據使用者 12-22 的決定：改不改由總監依他的需求滾動決定，不必每次等他改；縮小他的最終權力、開始花錢、放寬安全底線仍要他先同意。
- 規則逐句重看（KI-414）：重複的只留一處，細節搬到用到時才讀的檔；`docs/03_communication.md`、`docs/09_memory.md` 等都有改寫，搬走的逐筆寫在 `tools/KEPT.json`。
- `docs/02_work_orders_gates.md`：使用者的要求和做過的東西、檢查要說查了什麼、一個修正放進多個版本時的順序、只重跑失敗的和受影響的測試（KI-340～350、KI-368、KI-370）。
- `docs/04_quota_efficiency.md`：壓縮太頻繁時怎麼調門檻；使用者說額度已刷新時怎麼記（KI-360）。
- `docs/05_models_effort.md`：模型名稱更新為 Opus 5.6；批次換模型只動要換的那幾條。
- `docs/06b_on_demand_procedures.md`：程式內的東西怎麼刪、背景工作與等待、使用者的同意怎麼記（KI-351、KI-356、KI-361、KI-364、KI-372）。
- `docs/06b_on_demand_procedures.md`、`templates/WORK_ORDER.md`：說「沒有／找不到」要寫查了哪裡，影響刪除或重做的換一種方法再查一次（KI-377）。
- `docs/07_quality_gates.md`：下載、上傳、匯出要看到檔案、大小合理才算完成（KI-378）。
- `docs/08_safety_rules.md`：核准一次一件、一個對話、12 小時內，做完、取消或東西又改過就結束；程式內的物件也算刪除。
- `docs/07_quality_gates.md`、`docs/06b_on_demand_procedures.md`、`docs/02_work_orders_gates.md`、`docs/04_quota_efficiency.md`、`docs/14_user_guide.md`：工具細節和檔案清單搬到 `tools/README.md`，一字不改，原處留一句和去處。
- `docs/12_chat_to_product.md`、`docs/12a_before_brief.md`：核准規格的指令不用再指定對話紀錄檔（KI-352）。
- `docs/13_bootstrap_details.md`、`docs/15_upgrading.md`：`REQUESTS.md`、過渡補丁怎麼移除、升級後同意要重新記一次。
- `templates/AGENTS.md`：寫明修缺陷先寫假設再動手；整理規則時漏了這半句，補回來（KI-407）。
- `tools/guard_rules.json`：G01、G02 改指向 `consent.py`；暫停時放行 `git add` 和 `git commit`（KI-364、KI-372）。

### 從 5.x 升級

- 5.x 的專案直接升級：舊設定、舊工單、舊指令照樣能用，不用搬東西。5.1.0 有的功能都還在；換了位置或改了做法的，逐筆寫在 `tools/KEPT.json`。
- 換上檔案後，重跑一次專案原本的 `setup_project_settings.py` 指令（`install.py` 會印出來）。
- 要退回 5.1.0：照安裝時印的那一行 `~ BACK` 跑。弄丟了就跑 `python -I -X utf8 tools/install.py rollback --to <專案>/DIRECTOR/tools`，它不改東西，會再印一次；細節在 `docs/15_upgrading.md`。
- 5.1.0 時手動放的 `DIRECTOR/tools/local_checks/request_ledger.py` 已經內建，留著不會重複提醒；移除方法見 `docs/15_upgrading.md`。
- 以前在對話裡的同意不會自動帶過來，要用時由總監記一次原來那則訊息，不用再問使用者。放寬過安全設定的專案，總監讀過原話，那句話真的講到這個開關，就在 `PO_PENDING.md` 那一筆補上判斷和出處；找不到原話就再問一次。
- 自己寫腳本讀檢查工具結束碼的專案：0 才是通過；3 是「什麼都沒查到」，以前這種情況是 0。想維持 0，在 `project_rules` 把 `nothing_checked` 設成 `off`。
### 遷移

- 變體：`spec_gate.chat_evidence` 多一個 `read` 參數並多一種結果 `READ_FIRST`；`hook_guard.person_lines` 和同意詞表已刪除；`hook_guard.danger_hit` 多一個 `call` 參數。外掛工具的提問在 `hook_guard.mcp_question`，規則的處置多一種 `look`；只做存檔的呼叫由 `hook_guard.saving` 認出，各版本的用量和重複檢查用 `_runtime.is_saving`；沒查到東西用 `_runtime.nothing_checked`（結束碼 3）。平台沒有可讀的對話紀錄時，`consent.py` 會說 `TRANSCRIPT_UNREADABLE`，救不回來的動作請向使用者確認一次。

### 延後

- `git push --dry-run` 只是試跑（KI-431），這版和 5.1.0 一樣會停下來問。要放行得有使用者的話或真的誤擋過，目前都沒有。
- 總監讀錯使用者的意思，程式抓不到；補救是保留原話，並在交件時列出依哪句話做了什麼（KI-428）。
- `series_check.py callers` 只看 Python 的回傳值、參數和常數，看不到工具印出的文字格式改變（KI-429）。
- `.dw_state` 在沒有設定檔的專案仍以當下資料夾為準，可能散在幾個資料夾（KI-371）。
- `inject_scan` 讀 DW 自己的文件時照樣提醒，不放寬；`reset_time.py --margin` 的單位仍是秒，設定檔是分鐘（KI-371）。
- 同一台機器有兩個以上專案時，共用鎖登記仍要自己設定（KI-371）。
- 機密檢查仍看不到程式自己寫出的檔、`git diff` 印出的內容，和 `find -exec cat` 這種先列檔再印的寫法（KI-402）。
- 對話檔的連結只認 `projects/` 專案資料夾底下第一層的 `.jsonl`；硬連結認不出來（KI-402）。
- 只有刻意繞過才會漏的：有人手改同意紀錄或對話登記檔；自己寫程式假冒使用者的對話標記；把刪除藏在 `[IO.File]::Delete`、`cmd /c "del 甲;乙"` 的第二個檔裡；把密碼直接寫在函式呼叫裡（`decode('…')`）（6.0.0 驗收）。
- 編號寫成範圍（`LO-150～LO-159`）或小寫時，對要求清單會漏認，請逐個寫（6.0.0 驗收）。
- 一個變數裝了好幾個自己產生的檔再刪，會多問一次（6.0.0 驗收）。
- 12-24 在 Codex 實測查到、這版還沒修的五件事：
  - KI-440：平台不准寫 `.git` 時（例如 Codex 的 workspace-write 沙箱），使用者的同意記不下來，同意過的推送和刪除仍會被擋。遇到時請使用者自己執行那個指令。
  - KI-441：Codex 版會擋下一行裡串好幾個只讀的命令，請拆成一個一個跑。
  - KI-442：設定了用量檔但讀不到時，每次工具呼叫都會提醒一次 `USAGE_UNKNOWN`；只是提醒，不會擋。
  - KI-443：`RESUME_STATE.md` 的 TODO 還是範本那一行（`<待辦>`）時，收工檢查會當成有事沒做完而攔下；5.1.0 也這樣。把那一行換成真的待辦，或沒有待辦時改成 `- [x]`，就不會攔。
  - KI-444：在 Claude Code 以外的平台，`doctor.py` 可能說 `hook_guard`、`audit_log` 沒接，其實已經接好；請以 `dw.py health` 的「GUARDS 接了」那一行為準。

對齊初衷：初衷 5（成品要真的對：要求追到使用者拿到的版本、檢查說清楚沒查到的）；不誤擋（同意不看措辭、暫停時能存檔）；使用者不用多做事（同意過的不重問、要求清單由總監維護）。

## 5.1.0 — 2026-12-19

MINOR：修實際專案用 5.0.1 時遇到的問題，共 52 項（KI-288～339；其中 KI-338 量過後確認不用改）。重點是少誤擋、少要使用者自己下指令、裝了的工具真的會用到。沒有新的必填欄位。舊工單的路徑寫法和安裝指令的結束碼有改變，升級前先看「遷移」。

### 新增

- `tools/tool_use.py` 和 `tools/TOOL_WHEN.json`（KI-318、KI-319）：自動記下專案實際跑過哪些工具，`doctor` 列出「這一步該跑、但沒有人跑過」的工具和 hook。只提醒，不擋，也不用使用者做任何事。
- `tools/local_checks/`（KI-303）：專案自己的檢查放這裡，升級不會動到；`stop_gate` 和 `dispatch_check` 會自動一起跑。
- `guard_wrapper` 設定（KI-305）：專案有自己的守門腳本時寫在這裡，`setup_project_settings.py` 不再把原本那支裝回去。
- `waivers` 可以寫「專案決定不用這一項」（KI-306）：要有理由、依據和期限，`doctor` 顯示 WAIVED。安全類的擋下不能豁免。
- `inject_scan.exclude` 設定（KI-300）：排除測試用的語料檔。
- `selftest.py --quick` 和 `--changed [基準]`（KI-331）：平常只跑一部分，約一分半。結尾寫明沒跑的有哪些，並標 `NOT_RELEASE_EVIDENCE`；`release.py` 不收這種結果，發版一定跑完整測試。
- `tools/migrate_check.py`（KI-332）：升級前先列出這個專案哪些舊寫法要改。預設只讀；加 `--write` 才改，改之前先備份。
- `language.terms_ok` 設定（KI-334）：專案自己的專有名詞（清單或檔案），語言檢查不再指出。
- 已知問題表可以寫 `導入日期`（KI-333）：導入前的舊列合成一行提醒，不逐列報錯；發版時照樣逐列檢查。
- `tools/samples/local_checks/`（KI-335）：專案檢查的範例，預設不啟用。
- `runtime.stop_gate.wake_margin_min` 設定（KI-323）：額度重置後隔幾分鐘才醒，由專案決定。
- 安裝和升級會列出專案自己改過的檔案與差異（KI-303），以及規則檔裡還寫著舊版號的行（KI-308）。

### 行為改變

收尾檢查（`stop_gate.py`）：

- KI-289：N13 只擋「現在已經完成」的說法。引用、計畫、條件句、部分完成、單獨出現的字都不算。
- KI-290：每週重置時間過了以後，N17 用「上次＋7 天」推出下一次（註明是推算），只提醒；完全讀不到重置時間才擋。
- KI-291：重置時間同時寫 UTC 和本地時間；待辦的時間早於它要等的那次重置，會指出是哪一項。
- KI-292：BLOCKED 的項目過了時間會重新算成待辦；`[-]` 是「取消」；寫在一行中間的勾選框會被指出。都只提醒。
- KI-293：「使用者說過」要附來源的提醒，略過停止原因和有引號的轉述。
- KI-294：過期的計時器，以及第二份計時器登記檔裡還開著的項目，收尾時列出來。只提醒。
- KI-288：交給別的工作線、寫了 WAITING_ON 和 CHECK_BY 的項目算「等待中」，不算「還能做卻沒做」。

指令檢查（`hook_guard.py`、`guard_rules.json`）：

- KI-299：使用者在對話裡同意過的 `git push 遠端 分支` 和 `git worktree remove 路徑`，代理可以直接執行，不用使用者自己去終端機打。同一個動作 12 小時內有效，三種模式都適用，並留下紀錄。只認使用者本人打的字；強制 push、`git reset --hard`、`git clean` 照擋。因此 `permissions.deny` 不再放 `git push *` 這一條，改由 hook 判斷；重新套用設定時會自動拿掉舊的。
- KI-296：G51、G57 只在機密真的會顯示出來時才擋；指派、假值、`$maxTokens`、PowerShell 內嵌程式不再誤擋。寫進檔案、同一行又印出來，會擋。擋下訊息寫出比到的片段，值遮住。
- KI-297：`.clixml` 憑證檔列入保護；讀進變數再用可以，顯示出來就擋。
- KI-298：刪除代理自己建立的檔不再提醒；萬用字元或整個資料夾會刪到別人的檔時，列出那些檔名。
- KI-312：MCP 的終端類工具和 Bash、PowerShell 一樣檢查；`doctor` 列出 hook 沒管到的工具。
- KI-295：搜尋樣式是文字，不是檔名（5.0.0 已修，這版補測試）。

其他工具：

- KI-314：SCOPE、FORBIDDEN、REQUIRED_CHANGES、TESTS_LOCKED、`protected_tests` 裡沒有斜線的項目，比對任何一層資料夾（和 `.gitignore` 相同）；`/名稱` 只指倉庫根目錄；路徑後面的全形註解會忽略。
- KI-313：使用者關掉 Spec Gate（有驗證過的紀錄）時，`gate_check` 和 `dispatch_check` 印一行 `SPEC_GATE: OFF`，不再報 FAIL。
- KI-304：`setup_project_settings.py` 記住設定檔位置；找不到、有兩份、或參數沒作用時會說明。參數沒作用時印 `NO_EFFECT`，結束碼是 1。
- KI-302、KI-317：報告的 RAN 行有未知變數或佔位字時，列為 UNVERIFIED，不再被無關的指令「證明」；報告不能拿自己的內容當證據；該跑測試卻沒有 RAN 行會提醒。只有 UNVERIFIED、沒有失敗項時，整體仍可能是 PASS，並寫 `unverified=N`。
- KI-300、KI-315：`inject_scan` 抓得到 `print .env`、`cat .env`，不再誤報 `process.env`、`output tokens` 和檔頭 BOM；警告寫欄位名和前後文。
- KI-301：`poll_hint` 只算真的被讀的檔案。
- KI-307：沒有必讀清單時不再編檔名；壓縮次數用實際紀錄；裝進專案的 selftest 只檢查安裝。
- KI-316：`waiver.py` 指定的檔案不存在會報錯；`doctor` 的舊 worktree 提醒合併成一行。
- KI-320：對話壓縮後留下的摘要不算使用者說的話，不能拿來當核准。
- KI-321：`delete_guard` 只靠最後一段名稱找到引用時會註明，並指出可以改用 `--no-basename`；資料夾名稱很短（例如 `red`）時不會讓人以為真的有人在用。
- KI-322：日誌的時間寫法不一致時提醒一次，不擋。
- KI-324：對話摘要或接續檔超過長度上限時，寫明哪一部分沒放進去、去哪裡看。
- KI-325：喚醒排程設好後會從系統讀回來確認，訊息寫明幾點醒。
- KI-326：完成宣告的判斷換成 110 句標過答案的句子來測：「應該完成了」「第一步做完了，還有三步」不擋；「搞定了」「都修好了」沒有附證據時提醒一次。
- KI-333：完成度表的錯誤訊息寫出可以填什麼、到哪個資料夾找檔案。
- KI-336：`regress_all.py` 分得出「這項測試在別的版本」和「這項測試不存在」；`--layer-repo` 可以到別的版本查。
- KI-337：專案安裝的狀態列不再蓋掉使用者自己的狀態列，兩個都會顯示。
- KI-339：使用者用很長的完整路徑同意移除工作樹時也認得。
- KI-327：同一個對話裡，前一個指令把密鑰寫進檔案，後一個指令再把那個檔案顯示出來，現在會擋。檔案搬過或複製過也認得。把檔案直接交給程式用、刪掉、改寫成別的內容都不擋。紀錄只存路徑和加鹽的指紋，不存內容，24 小時後失效。
- KI-328：使用者在對話裡點名同意後，代理可以刪本機分支、刪遠端分支、推標籤，不用再由使用者自己下指令。同意 12 小時內有效。主分支和已發布的標籤仍然不能刪；使用者說「已合併」時，會先確認提交真的在別的分支裡。
- KI-329：對話紀錄資料夾改成連結之後，用量統計和檢查規則照樣讀得到；同一個資料夾只算一次。
- KI-330：`proc_tree.py` 找不到程序編號時寫明 `NOT_FOUND`，並提醒 Git Bash 的編號和 Windows 的不同。

### 規則檔改動

- `docs/06b_on_demand_procedures.md`：補上等待中的項目怎麼寫、完成宣告只擋哪幾種句子、每週重置後的推算、過期計時和時間寫錯的提醒（KI-288、KI-289、KI-322～326）。
- `docs/15_upgrading.md`：升級步驟加上先跑 `migrate_check.py`，並寫明 `selftest.py` 在專案裡只驗安裝（KI-307、KI-331、KI-332）。
- `tools/guard_rules.json`：G01、G02 改成使用者在對話裡同意後由代理執行，強制推送仍然不行（KI-299、KI-328）；G45、G54 加上對話紀錄不能改寫；G50、G51、G57 補上漏掉的密鑰寫法，並拿掉誤擋的情況。

### 遷移

- 換上檔案後，重跑一次專案原本的 `setup_project_settings.py` 指令，hook 的範圍和權限清單才會更新。專案自己加的設定不會動。
- 如果印出 `NO_EFFECT`，把那個沒作用的參數從指令拿掉再跑一次。把這支放進自動流程的專案要留意結束碼 1。
- 舊工單如果只想指根目錄，`src` 改成 `/src`，`README.md` 改成 `/README.md`。不改的話範圍會變大：`src` 也包含 `web/src/`，FORBIDDEN 的 `README.md` 也會擋子資料夾的同名檔。
- 用 `status_gen.py` 產生過 `status.py` 的專案，重新產生一次（KI-301）。
- 變體如果自己呼叫 `hook_guard` 的 `reason` 或 `decide`，要先呼叫 `released`，否則 KI-299 不會生效。

### 延後

- KI-289、KI-326 靠字詞判斷，少見的句型仍可能判錯；判錯時只提醒一次，不會一直擋。
- KI-325 的喚醒排程在 macOS 上沒有實測。
- KI-327 看不到程式自己寫出的檔案、整個資料夾搬移，以及 `grep -r` 搜整個資料夾時印出的內容。
- KI-328 只認得明講「分支」的同意；`git push remote :branch` 這種寫法仍然擋，請改用 `git push remote --delete branch`。專案若自己啟用 `--hook pre-tool`，D01 仍會擋遠端分支刪除。
- KI-329 只處理資料夾連結，單一對話檔的連結不處理。

對齊初衷：初衷 5（成品要真的對：沒有跑過的不能說跑過，裝了沒用的會被指出）；不誤擋（收尾檢查、機密檢查、刪檔提醒都拿掉不該擋的情況）；使用者不用多做事（同意過的 push 由代理執行）。

## 5.0.1 — 2026-12-13

PATCH：只修 bug，規則不變，舊檔案和舊設定照樣通過。5.0.0 在 GitHub 的 runner 上有共用測試失敗或跑到一半被切斷（本機全過），原因是 runner 環境和本機不同；另修一個盲審檢查在 Windows 短檔名下的誤判。

### 新增

- 沒有新規則、新工具或新選項。

### 行為改變

- `transcript_audit.py`（KI-280）：判斷一次讀取是不是在盲審包裡時，兩邊都先換成實際路徑。Windows 的 8.3 短檔名（例如 runner 的 `RUNNER~1`）和它的長檔名原本被當成兩個資料夾，包裡的讀取會被判成「在包外」。新增回歸測試 `test_ki_280_blind_short_name`（修前失敗、修後通過；沒有短檔名的地方，例如 Linux，用符號連結當同一個資料夾的第二個名字，所以不會略過）。
- selftest（KI-279）：在 UTC 時區的機器上結果和本機相同；KI-113 在變體裡不再略過；KI-014 的兩項在 Linux 不再略過（回歸檢查把略過算失敗）；CI 裡只有 python3、沒有 git 的步驟，KI-113 和 KI-062 改成略過而不是失敗。
- selftest 的 5.0.0 版本檢查（KI-281）：VERSION 是之後的 5.0.x PATCH 時，5.0.0 那段只要還在、有日期、內容完整就算過，第一個標題改成檢查這個 PATCH 的版號（和 4.0.1 在 5.0.0 之下的檢查同一個做法）。原本寫死「VERSION 要是 5.0.0、第一個標題要是 5.0.0」，版號一改成 5.0.1 就有 3 項失敗。
- CI 工作時限（KI-279）：Windows 120 分鐘、Linux 60 分鐘。5.0.0 每個 Python 版本要跑 21～32 分鐘，原本的 45／30 分鐘會在中途切斷。
- README 系列表換成這一批的版號：基板 `5.0.1`、`5.0.1+cld.6`、`5.0.1+ds.12`、`5.0.1+cdx.18`、`5.0.1+agy.11`。

### 遷移

- 不用做任何事。變體把 `BASE_SYNC.json` 的 `base_version` 改成 `5.0.1`，同步 `tools/transcript_audit.py`、`tools/selftest.py` 和 `.github/workflows/selftest.yml`，再拿掉為這些 CI 問題加的覆寫即可。

### 延後

- 沒有新的延後。5.0.0 經決定延後的 KI-027、KI-149～151、KI-278 仍照決定表延後，這版沒有動到。

對齊初衷：初衷 5（成品要真的對：測試在 CI 和本機都要真的測到，不放寬比對）；不誤擋（盲審檢查不再把包裡的讀取誤判成包外）。

## 5.0.0 — 2026-12-13

MAJOR：部分舊設定和舊工單會變成不通過，見「遷移」和「從 4.x 升級」。

### 新增

- `rules_purpose_check.py`：每條會擋下的規則都要寫目的、為什麼只提醒不夠、3 個以上不該擋的反例；`replay` 拿正常工作紀錄一次跑過所有檢查，誤擋要是 0。
- `pack_check.py`：盲審包檢查（檔名不洩漏版本或結論、單檔 ≤ 50 MB、特寫部位占畫面比例）。
- `lesson_ids_check.py`：教訓 G 編號只有一個來源，不重號。
- `base_sync_check.py --base-commit`（登記檔也可寫 `base_commit`），另有 BASE_WORKTREE_DIFFERS、BASE_UNPINNED_DIRTY 兩種警告（只警告，不影響結果）。
- doctor：hook 腳本不存在或安裝缺檔報 NOT_ENFORCED，安裝檔被改過報 WARN；另報本週用量門檻實際值與待辦狀態。
- inject_scan 預設安裝（`--no-inject-scan` 可關），發現可疑內容時寫進 audit 紀錄。
- `ci_timeout.py`：CI 每個 job 的時限由專案自己設（`director_work.json` 的 `ci.timeout_minutes`，可分 windows／linux／個別 job），`setup_project_settings.py` 會一起寫進 workflow；沒設時只替沒有時限的 job 補 90 分鐘，`setup_check` 印一行「可依實測調整」，不擋。DW 自己的 Windows job 改為 45 分鐘。
- `.github/workflows/repeat.yml`：在 CI 上把指定的 selftest 分組連跑 N 次（只能手動開，預設是 KI-064 的兩組、20 次），收集偶發失敗的證據。
- `memory_size_check.py --chain` 摘要多 `crlf_bytes`（用 CRLF 取出時的大小）和 `margin`（上限減它）；餘裕不到 2,048 多印一行提醒，`--min-margin BYTES` 讓餘裕不足算 FAIL（KI-066）。
- `setup_check.py`：專案有 `CLAUDE.md`／`AGENTS.md` 時，用 CRLF 量總監每輪讀的鏈（規則包必讀檔＋專案規則檔的 DW 段落），餘裕不到 2,048 印 `CHAIN_MARGIN` 提示，不算失敗（KI-066）。
- `regress_all.py`：一次跑完所有登記的回歸測試（`tools/REGRESSIONS.json`；變體自己的測試放 `adapters/<x>/REGRESSIONS.json`，和基板的一起讀，同名報 REG_DUPLICATE）。每個測試有自己的暫存子資料夾；數不出結果的測試組算失敗（REG_NO_COUNTER，KI-208）。`--new` 把新加的測試各跑 3 次，`--since 版本` 指定「新」是從哪一版之後算（KI-004）。
- 發版多一個 regress 步驟（KI-004）：`release.py` 跑 `regress_all.py --new --count 3 --since <上一版>`，結尾不是 `REGRESS: PASS` 就停下。上一版取 CHANGELOG 裡這一版下面的版本標題，所以 VERSION 已經改成新版時，這一版加的測試照樣算新的。沒有 `tools/regress_all.py` 的專案跳過。
- `release.py` 的 version 步驟比對 CHANGELOG 標題日期（KI-195）：這一版的標題寫了日期，又不是發版當天，就停下，訊息寫出要改成的日期。重跑（tag 已在 HEAD）不再比對；標題沒寫日期的不擋。
- 新的路徑規則 G45：`DIRECTOR/brief-history`（鎖定的規格快照和核准紀錄）只由 spec_gate 自己的工具寫；其他寫入，工作線拒絕、總監詢問（KI-211）。核准和 `gate_check --snapshot` 會寫 `brief-history/HASHES/`（一檔一個 `.sha256`，5.0.0 KI-233），之後 `spec_gate check`／`gate_check` 發現檔案被改、少了或多了，報 APPROVAL_BROKEN（KI-219）。變體自己寫核准紀錄後也要更新這份清單。
- `hook_guard.check_rule`、`rule_strength`、`decision_output`／`denial`，`_runtime.toml_key`、`seal_git_env`、`parse_iso(text, local=False)`，`audit_log.default_log_path`，`memory_size_check --must-read ROOT [--beginner]`：原本各變體自己複製的程式，第 2 批收回基板共用。
- G40 也保護 `**/AGENTS.md` 和 `**/AGENTS.override.md`（工作線拒絕、總監詢問）。G54（刪除 session 對話紀錄）也在小白安裝裡，路徑跟著 `CLAUDE_CONFIG_DIR`。
- `gate_check --report-skeleton` 寫出 5.0.0 報告的全部欄位，並和 `templates/TASK_REPORT.md` 比對，留著骨架預設字的欄位算失敗（SKELETON_PLACEHOLDER，KI-216）。
- 第 3 批 L1（守門解析）：
  - 變體規則可用 `refines` 指向基板規則，擋下時顯示變體自己的出口（KI-249）。
  - `rules_purpose_check check` 也檢查變體 `VARIANT.json` 的 `block_rule_modules`（KI-251）。
  - 同一行重設變數時，`>` 後的 `$NAME` 用當時的值（KI-229）。
  - 沒加引號的 heredoc 內文也代入變數（KI-231）。
  - 寫入的檔名只列一次（KI-230）。
- 第 3 批 L2（對話紀錄與核准）：
  - 新增 `quota_report.py`：依本機日期區間列出額度花在哪，分專案、主對話／子代理、模型、上下文大小、跑測試和等待；`--reader` 可讀其他平台的紀錄（KI-190）。
  - 新增 `transcript_reader.usage_calls`，平台 reader 要提供它才讀得到額度（KI-190）。
  - APPROVAL_BROKEN 的訊息列出所有合法寫入者（KI-247）。
- 第 3 批 L3（程序樹、喚醒、安裝檢查）：
  - 新增 `wake_os.py`：一次性的系統排程喚醒，`arm`／`list`／`disarm`／`wakes`／`fired`，每一步都寫稽核（KI-238）。
  - 新增 `proc_tree.py`：子孫程序關在 Job／程序群組裡、照快照結束程序樹、只挑本 worktree 的程序、偵測被打斷的 IN_FLIGHT（KI-237、KI-177）。
  - 新增 `variant_info.py`：讀各變體 `VARIANT.json` 的同一個欄位（S5）。
- 第 3 批 L4（測試、CI、發版）：
  - CI 跑新測試三次時用 `--since previous`（KI-242）。
  - test_ki_100、test_ki_197 在每個 Python 版本都不再 SKIP（KI-243、244）。
  - `known_issues_check --changelog-deferred` 的輸出先遮蔽私人資料（KI-245）。
  - 新增 `_runtime.ensure_gitignore`、`_runtime.suite_hooks`；`.gitignore` 加 `.DS_Store`、`Thumbs.db`（KI-256、257）。
  - 變體可在 `VARIANT.json` 寫 `readme_words`，不必覆寫 README 測試（KI-255）。
- 第 3 批 L5（規則登記與提醒，說明見 `docs/07`〈規則登記與提醒（5.0.0）〉）：
  - 新增 `rules_registry.py`、`RULES_REGISTRY.json`：每條規範句登記它怎麼落實（S7）。
  - 新增 `hints.py`：提醒管道，一行、一輪一次（S10）。
  - 新增 `rule_change.py`：規則／設定改動清單、CHANGELOG 對齊初衷檢查、專案規則讓位紀錄（S6、KI-161）。
  - 新增 `rule_hints.py`：規則提醒，只提醒、不擋（KI-176、178、180～183、185）。
  - 新增 `check_future_time.py`：紀錄裡晚於現在的時間（KI-179、P-20）。
  - 新增 `check_inventory.py`：接手盤點、程式開關和計畫的差集（KI-184）。
  - 單一寫入者的測試，dwlock 沒改（KI-171）。
- 第 3 批 L6（先找現成、計畫表）：
  - 「先找現成」的檢查拆到 `prior_art_check.py`，`gate_check --order` 的訊息不變；新增 `lookup`，從 deps.dev 讀候選的星數、授權、Scorecard（S8、KI-129、KI-137、KI-145）。
  - 新增 `plan_rows_check.py`：計畫表裡沒有去處的列（PLAN_ORPHAN_ROW、PLAN_WAIT_OWNER_NO_REASON、PLAN_NOT_ONE，KI-152）。
  - 工單範本加「程式／AI」「測試計畫」兩欄和選填的「維持條件」（S13、KI-159、160、189）。
- 第 3 批 L7（文件收尾）：收件匣第 161～168 條；常駐服務、工具分工表、單一合併者、子代理只用最後回覆交件、PO 訊息時間寫法（KI-132～139、141）。
- 第 3 批整合（C3W）：
  - 規則提醒接進 hook：`hook_guard`（PreToolUse）、`audit_log`（PostToolUse）、`stop_gate`（Stop）都會印 `HINT` 行；擋或不擋和沒有提醒時一樣（KI-176）。
  - `resume_inject` 和 Stop 會提醒被打斷的 IN_FLIGHT 工作（H-177，一個 session 一次）；系統排程的喚醒沒發生時，開工印 `HINT WAKE_MISSED`（KI-177、238）。
  - 收尾檢查對計畫表沒有去處的列印 PLAN_ORPHAN_ROW 提醒，不擋（KI-152）。
  - `doctor --health`：大小上限（記憶索引 6,144 B、規則檔 200 行）、專案規則讓位、紀錄裡晚於現在的時間，都只是 WARN／INFO（KI-170、161、179）。
  - `rule_hints` 用 `transcript_reader` 讀對話紀錄；主機注入的行不算 PO 說的話（KI-178、253）。
  - `spec_gate approve` 核准成功時，也用 `rule_hints.record_approval` 記一份，給 H-185／H-185S 引用（KI-185）。
  - `handoff export／verify --inventory`、`--code-inventory PLAN` 加跑接手盤點，只報告（KI-184）。
  - status 在 PO 頁旁的 PO_PENDING 有總監可自己決定的事時印 `~ WARN PO_PENDING_SELF`（KI-183）。
  - `scope_check` 在 DIRECTOR_STATE.md 沒寫 `MERGER:` 時提醒 `~ WARN MERGER`（KI-139）。
  - 發版完成時印兩行 `CHECK_AT`（24 小時、7 天後複查，KI-176）。
  - `dispatch_check --report`：交件報告的 RESEARCH 寫了 C0 調查卻沒有 `BORROWED:` 抄誰表，印 `~ WARN BORROW_TABLE_MISSING`，不擋（KI-155）。
  - 送審文字和盲審包裡先替審查者下結論的句子（「不要標」「最多算 minor」「設計就是這樣」）印 `~ WARN PREJUDGE`／`REVIEW_REQUEST`，不擋（R-2，KI-172）。
  - 核准要寫它涵蓋哪些項目（`rule_hints.py approve --items`），沒列的項目不算核准；沒寫項目只警告（R-4，KI-185）。
  - `base_sync_check --shared 檔...`：標了 `DW-SHARED` 的共用段落各份要一樣；一份都沒有是 `SHARED: EMPTY`（R-10，KI-254）。
  - `templates/DECISION_REGISTER.md` 加「錯了的代價」欄（R-3）。
  - 停或不停的對照表：只能停的三種、不准停的理由，寫進 docs（R-5）；把程式判斷改成 AI 判斷前，要先用同一批案例對照，放行不能比標準答案寬、人工關卡不能漏（R-8）。

- C3L5B（規則落實，說明見 `docs/07`〈規則登記與提醒（5.0.0）〉）：
  - 新增 `guard_check.py`（基板）：BOOTSTRAP 第 11 步說的防護檢查，不必再由各專案自己寫；項目有 registry、text_only、ar_repeat、claims，加 `--director` 再查設定、check-ignore、setup_check、round_check 和 GUARDS.md 的 `run:` 列（KI-162）。
  - 規則登記多一種落實方式 `standard`：寫出範本或格式檔；新規則照 R-6 的順序選：能刪就刪 → 檢查 → 標準 → 判斷（KI-162、R-6）。
  - 新增 `tools/RULE_IDS.json`：基板和變體共用的規則編號登記，G 加數字歸基板，變體用自己的前綴；`rules_registry.py check --ids FILE` 可換一份（KI-192）。
  - 新增 `guard_claims.py`、`tools/GUARD_CLAIMS.json`：docs/14 防護一節的每條說法對到真的驗它的測試（54 條：49 條有測試；5 條沒有可觸發的行為，docs/14 已改寫成照實的說法：兩條核准規則標成判斷型，三列落差寫明「沒有這項防護」）（KI-186）。
  - 稽核列出的 135 條只寫成文字或只做一半的規則全部登記：9 條接到既有的檢查或測試，126 條登記成判斷型，寫理由和驗證情境；基板原本 7 條 text 列改成判斷型（KI-187）。
  - 判斷型規則的驗證方法（R-7）寫進 docs/07：一組照常給規則、一組完全不給（對照組），每種寫法每組至少 5 次，看做到的比例和變異。5.0.0 只寫方法，不實跑。
  - KI-130 兩列沒人負責的追溯項（DD-4112）寫進文件並加回歸測試：之一「一個 run 一個資料夾，資料夾已存在就報錯，附狀態檔」寫進 docs/07 第 4 節；之二「開工門檻和安全底線分開，已開始的工作不會被門檻中斷」寫進 docs/04〈週額度收尾〉。兩條都寫了目的、3 個反例和合法出口，鎖住的是既有行為（`evidence_record.py` 從不覆寫；`usage_line.py` 到停止線只擋新的重工作，到豁免上限才擋其他），沒有新增擋下規則。
  - docs/14 防護一節原本 7 條說法沒有能觸發的行為（GC-01、07、13、14、35、36、39），逐條處理：GC-01（安全帶不是剎車）、GC-07（不是安全邊界）對到既有測試（讀機密被擋、標出的指令照跑附提醒、doctor 報 OS 隔離 NOT_ENFORCED）；其餘 5 條在 docs/14 改成照實的寫法（判斷型、沒有這項防護），`GUARD_CLAIMS.json` 標 `rewritten` 並用 `doc_says` 鎖住這些字。沒有為了讓說法成立而新寫防護工具。`guard_claims.py` 的 UNMAPPED 行會標出已改寫的條目。
  - `guard_check.py` 的 ar_repeat（AR-074）：在沒有 `adapters/*/REGRESSIONS.json` 的 checkout 裡看不到變體的測試，原本會把「已完成的列都是變體列」的條目誤判 MISSING；現在列成 NOTE（說明要在含變體的 checkout 用 `--rules` 判），基板或全部層的已完成列照舊要回歸測試。
  - KI-148：工單範本選用的「維持條件」一行補回歸測試 `test_ki_148_order_template_keeps_condition`（這一行在、寫明選用且工具不檢查、登記成判斷型、沒有工具讀它）。

- 第 1 批補記（C3W 對 `rule_change.py changelog --since v4.0.1` 時發現漏記）：`tools/guard_rules.json` 每條規則加上 `purpose` 目的句，G01、G02、G10、G12、G20、G21、G30、G41、G42、G51、G52 是既有規則補目的；新增 G55（專案初衷只由 PO 定，不由代理改，KI-167）、G56（記憶檔封存不刪，錯的那份使用者同意後仍可刪，KI-167）。`docs/11_claude_desktop.md`「開 worker 的限制」改成「開不開由 PO 決定」，「結束工作線」說明確認視窗是使用者自己選的權限模式，不是 DW 加的步驟（KI-036）。

- C4B（第 4 批基板：四條變體線提出的基板要求，v410/C4V_BASE_ASKS.md）：
  - C4B B6（KI-264）：基板 `tools/selftest.py` 加 `--only NAME[,NAME]`（可重複），只跑 main() 裡這幾組，摘要尾端多 `; only=<n> group(s)`；名字打錯、不是 main() 會跑的組、或清單是空的，結束碼 2，不會安靜地跑 0 組算通過（和 `selftest_deepseek.py --only` 同一做法）。
  - C4B B1（KI-259）：`rules_registry.py` 的目的表也讀各變體 `adapters/<x>/VARIANT.json` 的 `block_rule_modules` 列出的模組（BLOCK_RULES 的 id、`路徑:id`、`模組名:id` 都算），變體可以在自己的 `RULES_REGISTRY.json` 登記自己的 block／ask 列。那份表要完整：目的、為什麼只提醒不夠、合法出口（exit／allowed／way_out）、3 個以上反例（從不擋的除外）；缺一項，該列判 RULE_NO_PURPOSE 並寫出缺什麼。
  - C4B B2（KI-260）：`rule_hints.py` 的 H-182（子代理提示詞沒寫專案語言）可由變體登記自己的子代理工具：`adapters/<x>/VARIANT.json` 的 `agent_tools`，每筆 `{"tool": 工具名, "prompt_field": 欄位或欄位清單}`（例如 Codex 的 `spawn_agent` 讀 `message`）。預設照舊是 `Agent`／`Task` 讀 `prompt`；格式不對的條目不採用，`agent_tools(problems)` 會列出來。
  - C4B B9（KI-266）：`rule_change.is_project_rule_file` 除了原本的檔名清單（PROJECT_RULE_NAMES），也讀變體在 `adapters/<x>/VARIANT.json` 的 `rule_files` 路徑樣式（依路徑段比對、不分大小寫；`**` 可跨任意層，也可以是 0 層；`~/` 是使用者家目錄）。Antigravity 的 `.agent/rules/*.md`、`.agents/rules/*.md` 等改了也會記成 rule_change（KI-161 ④）。新函式 `rule_files(problems)`、`rule_file_match(path, pattern)`；格式不對的條目不採用並列出。
  - C4B B5（KI-263）：`guard_check.py` 的 settings 項讀變體 VARIANT.json `settings_replaced`（`[{"item": "hooks.PostToolUse", "by": "post_tool_hook.py"}]`；item 也涵蓋「ITEM <腳本>」項，by 相對於該 VARIANT.json 所在資料夾）。宣告了且檔案在：不判缺；沒宣告、或檔案不在：照舊 MISSING。格式錯的項目印 NOTE、不取代任何東西；設定報告其他問題行照算。
  - C4S（KI-270）：上面 settings 項在真實安裝上永遠判 MISSING。原因是真實 setup 報告第一行的 `repo=... mode=REPORT` 表頭（和 SKIP 行）被當成問題行，而 KI-263 的測試用的是沒有表頭的假報告。現在會略過這兩種行；NOT_IGNORED、FAIL、沒人取代的項目照算。測試用真實 setup 報告的表頭。
  - C4S（KI-271）：selftest `test_ki_265_ki219_follows_variant_approval` 的「基板預設仍是 approve --from-chat」改讀 `spec_gate.BASE_APPROVAL_HOW`，不讀本 checkout 的 approval_how；以前在宣告 approval_how 的變體（agy）checkout 跑會 FAIL。
  - C4S（KI-272）：`rules_registry.py` 認 self-test 名稱時也認 unittest 類別方法（縮排、async），和 `known_issues_check`（KI-269）一致；變體 block 列的測試欄可直接寫測試名。
  - C4S（KI-273）：`setup_check.py` 的「keys no tool reads」不再把變體自己讀的 director_work.json key 當打錯字。變體在 VARIANT.json 寫 `config_keys`（key 名稱清單，例如 `["danger_guard"]`）；沒宣告的 key 照舊提醒；`config_keys` 不是名稱清單時不算宣告，並印出提醒。以前 cld 的選用 key（danger_guard 等）一寫進設定，guard_check 的 setup 項就判 MISSING。
  - C4S（KI-274）：`setup_check.py` 認得 `trunk`（worktree.py／gate_check.py／handoff.py 讀它的主幹分支名），範例設定 `director_work.example.json` 不再被提醒「keys no tool reads: trunk」；值要是分支名或 null。`schemas/director_work.schema.json` 補上原本缺的 9 個 key（guard_profile、guard_mode、guard_review、runtime_guard、lang_hook、session_map、pause_flag、audit_log、ci），兩份清單由測試保持一致。
  - C4S（KI-275）：`setup_check.py` 認得工具真的會讀、原本被當成打錯字的 9 個頂層設定：guard_only、inject_scan、loop_guard、loop_config、resume_inject、resume_max_bytes（setup_project_settings.py）、order_limits、protected_tests（safety_gate.py，gate_check／scope_check 經它讀）、plan_table（plan_rows_check.py、stop_gate.py），並檢查各自的型別；`release` 區塊不再擋 release.py 本來就讀的 director、ledger、decisions、ledger_repos、ledger_registry；order_limits／protected_tests 沒設 strength 也會檢查。schema 同步補上，測試直接讀工具原始碼，工具新讀一個 key 卻沒登記就會失敗。變體在 VARIANT.json config_keys 宣告的 key 由變體自己檢查型別，基板不再套自己的型別（例如 dsh 的 loop_guard 是設定物件），schema 的 loop_guard 允許 true/false 或物件。
  - C4（帳本 red/green）：`known_issues_check.py` 比對完成列的 commit 是否改到本列時，也認證據格寫的回歸測試名：commit 新增或刪除的行含這個測試名（`test_ki_…`）就算改到本列（列只寫了來源文件、commit 加的是本列的測試）。證據格沒寫的測試名不算，原本的檔名、函式名比對不變。
  - C4（帳本 red/green）：`regress_all.py --ledger` 對完成列要求登記回歸測試時，證據寫 `red:N/A（理由）` 與 `green:N/A（理由）` 的列（沒改程式：文件盤點、CI 報告、評估結論）不再報 REG_DONE_KI_NO_TEST；N/A 沒寫理由的照舊報。
  - C4（帳本 red/green）：`regress_all.py` 判斷「main() 有沒有跑這個測試」時，也讀 main() 呼叫的同一檔函式（往下一層）：測試清單放在 `all_groups()` 這類函式裡（cld `selftest_claude.py`）不再誤報 REG_NOT_IN_SUITE；哪個清單都沒列的測試照舊報。
  - C4（全套測試）：`quota_report.py` 在 parse_args 前就把輸出換成 UTF-8，非 UTF-8 主控台（cp1252 / cp950）跑 `--help` 不再 UnicodeEncodeError；`hook_guard.py` 的 pretool-json HOOK_ERROR 拒絕改走 `decision_output()`，決定 JSON 只在一處寫；4.0.0 R-05 文件檢查跟上 KI-162 改寫後的 docs/06b 與 tools/README 字句（規則不變）。
  - C4B B7（KI-254）：`tools/hook_guard.py` 的 `BUILTIN_ALLOWED` 用 `# DW-SHARED dw-builtin-allowed` … `# /DW-SHARED dw-builtin-allowed` 標成共用區塊（值不變），`base_sync_check.py --shared` 會拿 agy 的 seatbelt_hook.py 副本來比：不再 SHARED_SINGLE，內容不同時 SHARED_DIFFERS。
  - C4B B8（KI-265）：`test_ki_219_brief_history_hashes` 不再寫死 `approve --from-chat`，改讀 `spec_gate.approval_how("approve")`（變體 VARIANT.json approval_how，否則基板方式）；新測試在帶變體核准方式的副本裡跑它。只改測試。
  - C4B T1（KI-267）：`known_issues_check.py --require-clear --decisions FILE` 與 `release.py --decisions FILE`（或設定檔 `"decisions"`）給「不做／延後」一條合法出口：證據欄寫的決定編號（DD-x）在決定表裡狀態是「有效」，這列就不擋，印 `NOTE KI_DECIDED`；決定表沒有這個編號、狀態不是有效（例如已撤銷）、證據欄沒寫編號、「等資料」或未結，照舊 KI_NOT_CLEAR 並寫出原因。決定檔不存在或沒有決定表 → 停（exit 2）。不帶 --decisions 時行為不變。真實總表：KI-131、144（DD-4111）、149～151（DD-4113）都是 KI_DECIDED。
  - C4B T2（KI-268）：`release.py` 的帳本步驟可帶變體 repo 與 registry：`--ledger-repo LAYER=DIR`（可重複；或設定檔 `"ledger_repos"`：`{"cld": "../cld"}` 或 `["cld=../cld"]`，相對 repo）讓變體列的 commit、紅綠 commit、`adapters/<x>/selftest*.py` 測試名在那個變體的 checkout 裡查；`--ledger-registry FILE`（或 `"ledger_registry"`）把 REGRESSIONS.json 的測試名也算找到。沒寫 LAYER=、又寫一次 base、資料夾或 registry 不存在 → 停。不帶時行為不變。真實總表帶 4 個變體＋registry：KI_EVIDENCE_NOT_FOUND 24→8、KI_COMMIT_UNVERIFIED 24→0（剩下 8 條是示範時總表不在 repo/DIRECTOR/ 的檔案路徑，加 repo 當 root 後 0）。

### 行為改變

- 新的詢問：本機 `git tag -d／-f`（G53）、印出環境變數值（G57；PATH、TEMP、USERPROFILE 等一般設定照樣放行）。
- 刪除 session 對話紀錄一律拒絕（G54），訊息會指向「改用封存」。
- G50 的萬用字元判斷收窄（KI-082b）：`cat *.json`、`cp *.json out/`、`grep -n x *.json` 這類只寫副檔名的指令，在沒有機密檔的資料夾不再被擋；`cred*.json`、`.en*`、`*.pem`、`~/.claude/*.json`，以及實際展開到 `credentials.json` 的 `*.json` 照樣擋。
- director 沒有紀錄時，原本的詢問改成拒絕；訊息附合法做法（`delete_guard --record` 或明確列出檔案）。
- stop_gate 讀不到待辦時擋一次（TODO_UNKNOWN），合法收尾只警告；「等使用者開 session 或操作」不算合法收尾。
- wake_windows 預設改為 `"auto"`，照用量紀錄的窗口；讀不到時任一個 WAKE_AT 就算數並警告。
- worktree 預設位置改為 `<上層>/<repo 名>-wt`；舊的 `wt` 照常可用，並印一行可直接執行的搬移指令（`git worktree move`），舊位置永久相容。
- bootstrap 改寫 `/DIRECTOR/`；DIRECTOR/ 沒有自己的 .gitignore 時寫一個內容為 `*` 的。
- base_sync_check 讀不到檔時報 cannot run，不再丟出 traceback。
- selftest 也隔開使用者自己的 `~/.gitconfig`（和 XDG 的 git/config）：測試裡的 git 一律用空的全域設定（`GIT_CONFIG_GLOBAL` 指向 `os.devnull`），本機的 alias、hook 路徑、autocrlf 不再影響測試結果，和 CI 一致（KI-062，C1C 裁定 1）。
- PO 簽核欄位（C1A 裁定 5、28）：報告或裁決寫 ART_PASS／已驗收時，`PO_ACCEPTANCE:` 要寫日期和 PO 原話出處（例如 `PO_ACCEPTANCE: 2026-12-11 DIRECTOR_LOG.md#L120 「可以，收」`），或 PO_ACCEPTANCE.json 的路徑；只寫日期或 PENDING_PO 不算。一般模式仍是 WARN SELF_ACCEPTANCE；`gate_check.py --report／--verdict --strict` 時 SELF_ACCEPTANCE 和 DOWNSTREAM_SYNC（KI-174）改成失敗，訊息附合法寫法。
- 指令名稱是變數時（C1A 裁定 6）：`$NAME` 在同一行有設定或是已知直譯器變數（`$PYTHON`、`$env:GIT`）就代換後照常檢查，不再擋 `& $py`；同一行沒設定的改成詢問，不是拒絕。`eval "$cmd"`、`curl ... | bash`、`cat s.sh | sh`、`powershell -EncodedCommand` 改成拒絕（原本完全沒檢查），訊息附合法做法：寫成腳本檔再執行。
- 用真實對話紀錄重播時找到的漏洞：`G="rm -rf build"; $G`、`G='git push origin main'; $G` 原本整行放行，因為代換後被當成一個叫 `rm -rf build` 的指令。現在照 bash 的規則把值拆成字，刪除和 push 規則照常擋；`"$G"` 加引號時 bash 只當一個字，維持原樣。值裡用到同一行前面設定的名稱（`D=tools; G="python $D/x.py"; $G`）也會代換後檢查，用到沒設定的名稱就詢問。
- 刪除檢查（C1A 裁定 19～21）：沒有 delete_guard 紀錄時，拒絕訊息直接寫出要跑的那一行（路徑已填好）；萬用字元、變數、`xargs rm` 拒絕時寫「展開成明確清單」，能展開就列出檔名；暫存、scratchpad、快取照樣放行。G11（MCP 刪除）也要先有紀錄，director 沒紀錄時從詢問改成拒絕，目標名稱寫成 `<工具名>:<id>`。`xargs` 的選項（`-0`、`-I {}` 等）不再被當成指令名稱，後面的指令照常檢查。
- rule_copies 比對副本內容（C1A 裁定 29）：去掉格式後 8 字以上的副本行算雜湊，說法不只一種時印 `WARN COPIES_DIFFER versions=n` 和每份一行 `VERSION 雜湊 檔:行`；只是警告，exit code 不變。
- 真實對話紀錄當重播語料（C1A 裁定 4）：`rules_purpose_check.py corpus` 可吃整個資料夾，指令裡的 here-doc 內文、密鑰、email 也遮掉；`--out` 在 git 工作樹裡就拒絕，紀錄只放本機。
- 必讀鏈瘦身（KI-066、KI-067）：README、BOOTSTRAP、docs/01、03、06、12a 和 `templates/AGENTS.md` 改得更短，規則不變；小白鏈用 CRLF 量的餘裕從 1,053 B 增到 2,000 B 以上，一般鏈約 3,600 B；`AGENTS.md` 的 DW 段落從 2,643 B 減到 2,400 B 以下。
- docs/12a 第 4 點補回「代理可以記錄 PO 的核准（要有原話出處），但不能自己核准」（C1A 裁定 16）。
- 守門 hook 照 shell 的方式切指令行（KI-212）：`${HOME}`、大括號展開、`xargs -I {}`、`sudo -u`、`then`／`do`、pipe 交給 `xargs`／`-exec` 的檔案、同一行先設的變數都看得到，G50（機密檔）不再漏讀；`grep -e`、`--include "*.md"` 這類樣式不再被當成檔案。讀 `.ssh` 資料夾被擋時，訊息寫出只讀公鑰的寫法。
- 指令裡直接寫的程式碼也檢查寫入（KI-219）：`python -c`、`python - <<EOF`、`node -e`、`perl -e`、`ruby -e` 等寫入 CLAUDE.md、設定檔、守門檔或 brief-history，和 shell 寫入同樣判定；路徑算不出來時，只對擋下規則算成寫入它提到的受保護檔，訊息附合法寫法。
- `$(...)`、反引號、`$'...'`、`bash -c 腳本 名稱 參數`、PowerShell `foreach` 能從同一行算出內容的，就照內容檢查；算不出來的，機密規則（G50）當成讀了這行提到的每個機密檔，沒提到就放行（KI-220）。`X="a b"; f=$X` 不再讓 hook 當掉（KI-226）；`F=CLAUDE.md; echo x > $F` 照 G40 擋（KI-227）。
- `sort -ro 檔`、`less -No檔` 這類短選項群組裡的輸出字母也算寫入（KI-225）；`tree -R -L` 會寫 `00Tree.html`，`less` 長選項不分大小寫（KI-081）。
- hook 自己出錯時不再放行（KI-228）：檢查過程丟出例外，原本以 exit 1 結束、平台當成允許；現在是 HOOK_ERROR，工作線和清理線拒絕，總監詢問，訊息寫出錯誤類型、行號和出口，並記進擋下紀錄。
- 核准（KI-209、KI-210、KI-223）：使用者的話以最後一次提到為準，「不要核准規格」、問句不算核准（NEGATED_WORDS）；很久以前說的話不能核准之後的規格卡（STALE_WORDS）；讀不到對話紀錄時記成 UNVERIFIED，不再擋住。核准訊息寫各平台自己的核准方式（變體在 VARIANT.json 或 APPROVAL_HOW 設定，KI-214）。
- 暫停（KI-213）：`hook_guard --pause-flag` 和 `pause_ctl` 用同一個判定，暫停和 LOOP 訊息都以一個 `Allowed:` 出口結尾。hook 的詢問訊息也和拒絕一樣以 `Allowed:` 結尾（C1A 裁定 13）。
- `setup_project_settings.py --lang-hook-user --apply` 寫的是使用者自己的 `~/.claude/settings.json`：代理執行時 G44 詢問（KI-196）；不加 `--apply` 時印出一行可直接跑的指令（C1A 裁定 9）。hook 指令用單引號寫，doctor 和 setup 兩種引號都讀得懂（KI-205、KI-206）。
- `approve --from-chat` 沒有對話紀錄時記成 UNVERIFIED，approve／check 警告，gate_check 報 WARN（C1A 裁定 11）。
- `known_issues_check.py` 讀證據欄的大括號檔名（`x_{red,green}.log`）和全數字的短 commit（KI-224）。
- 第 3 批：PowerShell `-EncodedCommand` 先解碼，再照一般規則判斷；只有解不開才擋，並附出口（KI-241）。`bash -c`、`pwsh -Command` 字串裡，以及解碼後文字裡的 `>` 寫檔，都算這一行的寫入。
- 第 3 批：git 長選項縮寫照原選項判斷。`git branch --lis`、`git tag --lis`、`git branch --show-cur` 這類唯讀縮寫不再被當成改動（KI-252）。
- 第 3 批：直譯器裡啟動的其他程式，和執行時才組出的寫入路徑，在擋下紀錄裡記成 `unseen`。只記種類和次數，不記內容，也不擋（KI-236、257）。
- 第 3 批：brief-history 的雜湊改寫進 `HASHES/` 資料夾（一檔一個，合併不衝突），舊的 `HASHES.json` 照讀（KI-233）。
- 第 3 批：兩個核准同時寫時，後到的等 5 秒；前一個還沒寫完，就報 `INVALID HISTORY_BUSY`，什麼都不寫（KI-232）。
- 第 3 批：舊資料夾沒有雜湊清單時，第一次核准前會先核對舊的核准紀錄，對不上就報 APPROVAL_BROKEN、不收（KI-234）。
- 第 3 批：`check` 多一種警告 AUDIT_GAP，不擋（KI-235）。
- 第 3 批：`stop_gate.py wake --write` 會在系統排程器上排一筆一次性排程；以前只寫 `WAKE_AT`。設定和關掉的方法見 `docs/06b`〈額度重置後的喚醒〉（KI-238）。
- 第 3 批：`pause_ctl.py stop` 改用 proc_tree。PID 已被別的程序用掉的，列為 `REUSED`，不結束（KI-237）。
- 第 3 批：doctor 依 `VARIANT.json` 的 `hooks` 檢查每個 hook 有沒有裝；缺少的報 `NOT_ENFORCED install`（exit 1），並印出 `重建:` 那一行（S5）。
- 第 3 批：`release.py` 多了下面幾個步驟，任一步不過就停：
  - attribution：規則進 repo 之後的 commit 沒寫 AI 工具尾行（`Co-Authored-By:` 或 `AI-Tool:`），就停。這條規則進 repo 之前的 commit 只警告（KI-128）。
  - size：必讀鏈超過 24 KB，或規則檔超過 200 行（KI-170）。
  - rules：DW 自己的規則檔改了，這版的 CHANGELOG 段卻沒寫到它，或沒有「對齊初衷」那一行（KI-161）。
  - manual：規則包裡有把操作交給使用者的句子（KI-040）。
- 第 3 批：manual_step_scan 會把「儲值」「付款」「pay」「top up」當成交給使用者的步驟（exit 1，KI-258）。CI 的 selftest job 多了一步 manual_step_scan，命中就失敗（KI-257）。
- 第 3 批：`audit_log.py` 的事件種類多了 hint、rule_override、rule_change、wake。使用者專案的規則檔被編輯時，會多寫一行 `rule_change`，不擋（S10、KI-161）。
- 第 3 批：單獨的 surrogate 字元寫入時存成 U+FFFD（以前整行不寫）。`verify`／`head`／`recover` 遇到這種字元時，報 `BROKEN … lone surrogate`（exit 1），以前會直接 Traceback（KI-257）。
- 第 3 批：工單的 C0 候選至少要有一個專案外的 http(s) 連結。找不到時寫 `C0: NONE_FOUND` 並附搜尋紀錄；只驗收的工單寫 `C0: N/A` 加理由。
  - 一般工單（ROUTINE）沒寫 C0，不提醒。
  - 寫了 C0 但沒有外部連結，只印 `~ WARN C0_NO_EXTERNAL`（S8、KI-129）。
- 第 3 批：DIRECTOR_LOG 出現 `DW4_GRACE_END` 那行之後，沒有 `DW_RULES` 的舊工單會被擋下，代碼 `DW_RULES_MISSING`。用 `prior_art_check.py add-header` 補上檔頭（KI-145）。
- 第 3 批：BOOTSTRAP、README 的開工提示，以及 docs/12、12a、13 裡的步驟順序、題數、選項數、回報長度，從規定改成建議。「一到三題」這類題數在 hook 裡只當提醒（KI-194）。
- 第 3 批：`gate_check.py --resume` 遇到晚於現在的紀錄時間，判 FUTURE_TIMESTAMP（P-20）。doctor 只顯示這件事，不算失敗（KI-179）。
- 第 3 批：`gate_check --snapshot` 和核准用同一把鎖；另一個核准正在寫時，報 `HISTORY_BUSY`（KI-232）。
- 第 3 批（R-1）：這一版新加的檢查，結果都會寫出讀了多少：
  - `rules_registry check` 印 `rows=N`。
  - `plan_rows_check` 每個檔印 `rows=N`。
  - 什麼都沒讀到的判 `EMPTY`，不判 PASS／OK，結束碼不為 0。
  - 適用的檢查：`RULES_REGISTRY: EMPTY`、`plan_rows_check` 的 `EMPTY`、`MANUAL_SCAN: EMPTY`（exit 2）、`REPLAY: EMPTY`、`SHARED: EMPTY`。
- 第 3 批：下面這些都只是提醒，結束碼不變：
  - PREJUDGE、REVIEW_REQUEST
  - BORROW_TABLE_MISSING
  - MERGER
  - PO_PENDING_SELF
  - WAKE_MISSED
  - 所有 `HINT` 行（`--strict` 時 BORROW_TABLE_MISSING 會算失敗）

- C3L5B：
  - `guard_check.py` 改用基板這份。專案自己寫過一份的，以基板為準（KI-162）。
  - `guard_check.py` 遇到只寫成文字（form text）的規則列，列成 MISSING，結束碼 1（KI-162）。基板自己已沒有 text 列。
  - `guard_check.py` 多一項 `claims`：docs/14 防護一節多了沒登記的說法、登記的測試不再驗它，就失敗（KI-186）。
  - `rules_registry.py check` 新的失敗：`RULE_ID_COLLISION`（變體用了基板沒定義的 G 編號、登記過的撞號，或基板用了變體前綴）、`RULE_ID_PREFIX`（變體自己的擋下規則編號沒帶前綴）（KI-192）。
  - `rules_registry.py check` 新的失敗：判斷型（judgment）列沒有 `verify` 判 RULE_FIELD（KI-187）。text 列不受影響，仍由 guard_check 列出。

- C4B（第 4 批基板：四條變體線提出的基板要求，v410/C4V_BASE_ASKS.md）：
  - C4B B1（KI-259）：變體 `RULES_REGISTRY.json` 裡自己規則的 block／ask 列，表完整時不再判 RULE_NO_PURPOSE（以前一律判）；表不完整的，RULE_NO_PURPOSE 的訊息改成寫出缺哪幾項。
  - C4B B3（KI-261）：DW 自己的執行狀態資料夾 `<專案>/.dw_state/`（rule_hints 每輪狀態與核准紀錄、hints 每輪狀態、喚醒計時、wake_os 紀錄、loop_guard）現在會自己忽略自己：寫狀態的地方都先經 `_runtime.ready_state_dir`，它用 `_runtime.ensure_gitignore` 在 `.dw_state/.gitignore` 加一行 `*`。所以 `git status`、`worktree.uncommitted`、`handoff`、`scope_check` 不再把 Hook 自己寫的狀態算成工作檔，不必另外安裝，每個 worktree、重新 clone 後都一樣。原本就有的 `.gitignore` 行保留；名稱不是 `.dw_state` 的狀態資料夾（專案自己設定的 state_dir）不動。新常數 `_runtime.STATE_IGNORE_LINE`（`.dw_state/`）給變體的 setup 寫進專案 .gitignore 用。
  - C4B B4（KI-262）：`hook_guard.py --hook pre-tool --hook-format pretool-json` 以 Claude Code 的 PreToolUse JSON 回答（擋下 = permissionDecision deny，提醒 = additionalContext；平台會丟掉 PreToolUse 純文字 stdout）。rule_hints 的「一輪一次」提醒改成**真的印出後才記為已顯示**：`rule_hints.for_event(..., pending=[])` 只給不記、`rule_hints.delivered(pending, state_dir)` 再記；hook_guard 印出後才記，所以同一事件的第二個 hook（cld spec_gate_hook）不會搶先用掉、也不會被沒送達的項目用掉。exit2／json 不變。cld 同步時把 `--danger-guard` 項目加上 `--hook-format pretool-json`。
  - C4B T3（KI-269）：`known_issues_check.py` 的 test_names 也認 unittest 類別方法（縮排的 `def test_...(self)`、`async def`），變體的 unittest 自測（cdx selftest_cdx.py）裡的測試名不再是 KI_EVIDENCE_NOT_FOUND；只出現在字串或註解裡的名字照舊不算。

### 從 4.x 升級

- **install 第一次裝到已有檔案的資料夾**：第 2 批起不用加旗標。資料夾是空的或只有 DW 自己的檔，就直接裝；有專案自己的檔時，`--execute` 先把整個資料夾備份，再把那些檔收編成專案自己的（之後 `install check` 顯示 `~ LOCAL`），最後一行印出備份資料夾的位置。不想收編就加 `--clean-stale`：舊檔不放進新資料夾，備份照樣保留，不會刪。`--adopt` 和 `--clean-stale` 同時給才會 FAIL，而且什麼都不改。
- **director 沒有紀錄的刪除**：症狀是由詢問變成拒絕。修法：先 `delete_guard --record`，或改成明確列出要刪的檔案。
- **docs/10 第 156～160 條的教訓編號**：改為 G-22～G-26。舊報告裡的編號保留原樣，新引用請用新編號。
- **自己寫 brief-history 的變體或專案工具**：寫完核准紀錄後呼叫 `spec_gate.record_hashes(資料夾, [檔名])`，不然 `spec_gate check` 報 APPROVAL_BROKEN。症狀：核准後下一次 check 就報 APPROVAL_BROKEN。
- **發版**：`release.py` 會跑新測試 3 次，並比對 CHANGELOG 標題日期；發版那天把 `## 5.0.0 — 日期` 改成當天再 commit。
- **brief-history 的雜湊（第 3 批）**：新的核准寫在 `HASHES/<檔>.sha256`，舊的 `HASHES.json` 照讀，不用搬。自己寫 brief-history 的工具一樣呼叫 `spec_gate.record_hashes`，不要直接寫 HASHES 檔。症狀：合併時 HASHES.json 衝突，或報 HISTORY_BUSY。
- **變體的 hook 和擋下規則（第 3 批）**：
  - 在 `adapters/<x>/VARIANT.json` 寫 `hooks`，列出這個變體裝了哪些 hook，doctor 會照這份檢查。
  - 有自己擋下規則的變體，要登記 `block_rule_modules`。寫法見 `docs/02` 的變體擋下規則那段。
  - 症狀：doctor 報 `NOT_ENFORCED install`，或 `rules_purpose_check` 報缺欄位。
- **舊工單的 DW_RULES 檔頭（第 3 批）**：寬限期結束時，總監在 DIRECTOR_LOG 寫一行 `DW4_GRACE_END`。在這之前，先用 `prior_art_check.py add-header` 補上舊工單的檔頭。
- **commit 的 AI 工具尾行（第 3 批）**：從規則進 repo 那次 commit 起，每個 commit 都要有 `Co-Authored-By:` 或 `AI-Tool:` 尾行，人自己寫的寫 `AI-Tool: none`。沒寫的話，release.py 的 attribution 步驟會停下。

- **規則登記表（C3L5B）**：
  - 專案或變體自己的 `RULES_REGISTRY.json` 裡，每個 judgment 列補一個 `verify`：寫會用到這條規則的情境，和要看什麼（寫法見 docs/07 R-7）。症狀：`rules_registry.py check` 報 `form judgment needs verify`。
  - form text 的列改登記成檢查、standard 或判斷型。症狀：`guard_check.py` 報 `MISSING text_only`。
  - 變體自己的規則編號改用自己的前綴（AG／CDX_／DSH_／CLD_）。症狀：`RULE_ID_COLLISION`／`RULE_ID_PREFIX`，訊息寫出改名建議。

### 遷移

照上面「從 4.x 升級」逐條做；升級的一般步驟（怎麼升級、升級後檢查、變體跟上基板）在 `docs/15_upgrading.md`。

### 已修

- KI-232（P2）：spec_gate 同時核准沒有上鎖 → 同一資料夾一次只有一個核准在寫（HISTORY_BUSY）。
- KI-233（P2）：brief-history HASHES.json 合併時會衝突 → 改成 `HASHES/` 一檔一個。
- KI-234（P2）：舊資料夾第一次核准時沒核對就收進雜湊 → 先核對舊的核准紀錄。
- KI-235（P2）：HASHES.json 和紀錄一起被刪掉，事後檢查失去依據 → 在 git 裡另記一份稽核紀錄，雜湊不見時警告 AUDIT_GAP。

### 已知限制

- 容器的 443「只放行 IPv4 目的 IP」只有靜態檢查（selftest 讀 `init_firewall.sh` 的規則），沒有做網路實測（KI-186，總監裁定接受）。
- KI-144（不做，DD-4110，決定編號 L0-144）：`audit_log` 的欄位不改成 OpenTelemetry `gen_ai.*` 命名，因為沒有工具讀這些欄位。要遙測，請直接用平台內建的 OpenTelemetry 匯出。
- KI-131（不做，DD-4110，決定編號 L0-131）：`trace_report.py` 不加 `--impact`，因為實際工單沒有填追溯編號，沒有東西可列。決定被推翻時，用 `rule_copies.py` 找出所有要跟著改的地方。
- 第 4 批的 D07～D09（KI-149～151）延到下週（WO-410-71，RULING 12-12）。這三項仍列在下面的「延後」。

### 延後

- 沒有（已知問題總表沒有未結的列）。

這段由 `known_issues_check.py --changelog-deferred` 從總表產生；經決定延後或不做、在總表已關閉的列在下一段。

### 經決定延後或不做（總表已關閉）

5.0.0 發版時，已知問題總表 278 列中 271 列已完成並附修前失敗、修後通過的證據；下面 7 列依決定表延後或不做，在總表裡已關閉：

- KI-027（P0，延到下一版）：cdx 在真實 Codex Desktop 上的實測還沒做（hook 自動信任、真實對話、Stop hook 路徑、hook 逾時加長後要不要重新信任、workspace-write 沙箱會不會擋寫設定）。目前只用合成輸入驗過。
- KI-149、KI-150、KI-151（P2，延到下一版）：一個使用中的專案同步 4.0.x 的剩餘工作：一份提案和 BRIEF 定稿、容器登入與小工單實測、一條被引用規則的出處補寫和它的回歸測試。
- KI-278（P2，延到 5.0.x）：實跑發現三處說明不足：`stop_gate wake --write` 會直接建立作業系統排程，指令旁沒寫明；手動刪掉 `.dw_state/wake_os.json` 後要重跑才恢復狀態；cld 的 brief 沒經過 spec_gate 時顯示 UNVERIFIED，但沒寫下一步。三項都不影響安全。
- KI-131、KI-144（P2，不做）：`trace_report --impact` 和 OTel gen_ai 欄位，評估後決定不做。

對齊初衷：初衷 5（成品要真的對：每條防護都有修前失敗、修後通過的證據）；不誤擋（每條擋下都有合法出口）；第 3 批：規則有人執行、改動留紀錄、專案規則最大、提醒只提醒不擋（PO 12-11、12-12），每條擋下都有出口和反例，檢查要寫出讀了多少、讀到 0 不算通過。

## 4.0.1 — 2026-12-05

PATCH：只修 bug，規則不變，舊檔案和舊設定照樣通過。4.0.0 在 GitHub 的 Windows runner 上有 3 項共用測試失敗（本機全過），原因都是 runner 環境和本機不同：

### 新增

- 沒有新規則、新工具或新選項。

### 行為改變

- `run_worker.sh`、`worker_clone.sh`：沒有 TMPDIR 時，Git Bash 下改用 `cygpath -m "$TEMP"`（Windows 路徑）當暫存資料夾。原本的 `cygpath -u` 會得到 `/tmp/...`，而 Git Bash 的 `/tmp` 是由同一使用者第一個還在跑的 MSYS 程式決定的，不同的 bash 可能指到不同資料夾；runner 上 TEMP 不存在時還會出現 `could not find /tmp`，錯誤訊息也說不出真正的資料夾。
- selftest（container）：產生的資料夾和 TEMP 比對改成「是不是同一個資料夾」（`os.path.samefile`），8.3 短路徑（`RUNNER~1`）和長路徑都算同一個；另加一項檢查，傳出去的路徑要是 Windows 路徑，不是 `/tmp` 路徑。
- selftest（B8g 突變測試）：Windows 啟動程式時也會找啟動者自己的資料夾，runner 的 Python 旁邊有 `python3.exe`，所以拿掉後備時 `python3` 還是找得到，測試抓不到。突變測試改成照 POSIX 的方式只在 PATH 找程式，另加一項正面對照：沒拿掉後備時要能跑。
- selftest（dns_allow）：UDP 拿到的空埠不一定能綁 TCP（Windows 有只排除 TCP 的連接埠範圍，綁了會 WinError 10013）。改成兩種都綁得到才用那個埠，綁不到就換埠重試。

### 遷移

- 不用做任何事。變體把 `BASE_SYNC.json` 的 `base_version` 改成 `4.0.1`，拿掉為這三項 CI 修正加的覆寫即可。

### 延後

- 沒有。

對齊初衷：初衷 5（成品要真的對：測試在 CI 和本機都要真的測到，不放寬比對）。

## 4.0.0 — 2026-12-05

> 補記（5.0.0，KI-113）：tag `v4.0.0` 指向的公開發版 commit `a046408`（一個 commit，接在上一個公開 commit `5f8c8f6` 之後）和開發時凍結的基板 `80942a9` 是同一棵樹（tree `0f9a0ae`），檔案內容一模一樣；開發歷史不公開，所以 commit 編號不同。其他文件或報告寫 `80942a9` 的地方，公開 repo 對應的是 `a046408`。

MAJOR：有三項會讓照舊做法從通過變成不通過或被擋：共通規則搬到 `AGENTS.md`（N10）、說完成要附實際輸出（N13）、總監只派工和審查（DW6）。這三項在「行為改變」標 BREAKING，怎麼改見「遷移」；其餘是新增的規則、工具和範本，舊檔案照樣通過，只多提醒。最高原則改成「做新東西前先研究別人的做法和現成成品」；每輪必讀的上限沒有放寬；新工具只用標準庫，外部套件（lingua、psutil、Vale）都是選用。

### 新增

- 先研究再動手（P-RESEARCH）：工單加「C0 既有做法調查」節和 `RESEARCH_CLASS`／`PRIOR_ART` 欄，新範本 `templates/PRIOR_ART.md`；`gate_check --order` 查 C0 至少列 3 個候選；`round_check` 在第 2 組修正前沒有 C0 時提醒。
- 語言只設一處（P-LANG）：`director_work.json` 的 `language`；新工具 `lang_check.py` 查換了語言、繁中夾簡體、大陸用語；`setup_project_settings --lang-hook` 寫兩個語言 hook；gate_check、handoff、release、dispatch_check、doctor、resume_inject 都帶語言行或提醒。字表由 `lang_vocab_gen.py` 從 OpenCC 字表產生。
- 白話檢查（P-PLAIN）：`lang_check --plain` 對給 PO 看的文字提醒代號沒解釋、術語、英文太多、句子太長，只提醒不擋；新範本 `PO_GLOSSARY.md`、`PO_MESSAGE.md`、`PLAIN_READER_PROMPT.md`；本機有 Vale 時一起跑。
- 領域獨立審查（R-01）：新範本 `DOMAIN_REVIEW.md`；審查者和作者同一個模型、或歸作者管，都不算獨立。
- 驗收欄位（R-02）：工單驗收表每條寫測試層級、測試類型、預期來源、參考樣本，數值帶單位。
- 凍結不等於驗對（R-03）：`frozen_check.py` 和 `FROZEN_LIST.md`，每項寫有沒有驗過正確性。
- 輪數跟著缺陷走（R-05）：`round_check --across` 和 `CONTINUES_ROUNDS_OF` 把輪數跨工單累計，換候選也算一輪。
- 已知陷阱（R-12）：`KNOWN_TRAPS.md`；`trap_export.py` 把有檢查的陷阱匯出成 pre-commit 規則。
- 量測守衛（N9）：`measure_guard.py`，量測途中追蹤的檔被改就是 INVALID，重跑多次報範圍。
- 發版節奏（R-07）：`release.py` 同一天第 3 次發版要寫理由；工單加 `RELEASE:` 欄。
- 不穩的測試（R-08）：`repeat_groups.py` 重跑指定分組，`FLAKY_REGISTER.md` 登記；docs/07 加 CI 時間預算。
- 版本落後（R-09）：`doctor.py --version-lag` 比對最新發布版；新文件 `docs/15_upgrading.md` 寫怎麼升級。
- 多 AI 研究和下游同步（R-10、R-11）：範本 `EXTERNAL_RESEARCH_PROMPT.md`、`RESEARCH_CONSOLIDATION.md`；TASK_REPORT 加 `DOWNSTREAM_SYNC`、`RESEARCH_COST`、`CONCLUSION_CLASS`。
- 重置時間和總監自決清單（R-13、R-06）：`reset_time.py` 讀官方重置時間、算喚醒時間；docs/06b 列總監可自己決定的事和能不能撤回。
- 決策登記（R-14）：DECISION_REGISTER 加 PO 原話、總監解讀、`SUPERSEDED_BY` 和 D 節總待辦；`gate_check --final` 對應 4 種 WARN。
- 接手盤點（R-15）：docs/13 加接手既有 repo 時要盤點的清單。
- 執行期設定（B6）：`_runtime.py` 放共用設定和平台中立的 hook 輸入輸出；`director_work.json` 加 `runtime` 段，`setup_check` 認得它。
- 用量線（N3）：`usage_line.py`，到提醒線提醒、到停止線擋新的重工作，讀不到用量只提醒。
- 鎖（N4、N18）：`dwlock.py` 記鎖的主人，主人不在了才回收；效能測試獨佔，功能測試可以並行。
- 收尾檢查（N16、N17、N2）：`stop_gate.py` 在還有待辦時擋一次停下，停下前要寫好喚醒時間；`dispatch_check --overdue` 列出過了 `ACK_BY` 還沒回的派工。
- 停整棵程序（N1）：`pause_ctl.py stop`／`restart`／`hook`，停完重查有沒有剩，重啟前先看有沒有沒做完的工作；暫停時 hook 只放行讀檔。
- 迴圈擋下（N12）：`loop_guard.py hook`，同一個呼叫第 3 次提醒、第 5 次擋，短時間重複輪詢直接擋。
- 格式和樣本（N5）：`format_check.py`、`tools/schemas/` 三份格式定義、`tools/samples/` 好壞樣本，檢查工具都拿它們測。
- 寫檔不留半個（N6）：原子寫入擴到 15 支工具，NOW 行從時鐘讀，`stop_gate leftovers` 收尾時列出暫存檔、鎖、程序等遺留。
- 刪檔可救回（N7）：`delete_guard --trash`／`--restore` 丟進專案回收筒；`hook_guard` 加平台中立的危險指令規則；`.gitattributes` 固定換行；gitleaks 的 pre-commit 片段；`worktree.py merged` 列出已合併的 worktree。
- 規則有沒有載入（N11）：`doctor.py --rules-load` 列出沒有規則載入紀錄的 session 和子代理。
- 輪數檢查接在收尾（`round_check --hook stop`）：跑和 `--across` 同一套判斷，第 4 輪沒有根因研究就擋下停止；讀不到輸入或檔案印 INVALID，不擋也不算通過。
- `doctor.py` 把 `hook_guard --hook pre-tool` 算成自己的一項：實際跑一次放行和擋下，不再跟原本的 hook_guard 項目混在一起。
- docs/06b 加推薦工具清單。
- 變體版號標記改用 PEP 440 的 `+<平台>.<序號>`（例 `4.0.0+cld.2`）。舊的 `-<平台>.<序號>` 照樣能讀、排序正確，用它發版會多印 `~ WARN VERSION_MARK`；序號跨兩種標記接續；某平台有 `+` tag 之後，`release.py` 擋回頭用 `-`；`doctor.py --version-lag` 也認得 `+`。`+` 版號排在同版基板 tag 之後，所以 3.0.0 的 P2-16（變體 repo 帶基板 tag 時被擋）在用 `+` 時不再發生。（B8a）
- 變體版本同步（L-400-05）：新範本 `templates/VARIANT_SYNC.md`，以及 `base_sync_check.py --sync --latest`；算出落後幾版，超過設定或落後一個 MAJOR 時印 `~ WARN SYNC_LAG`（`--strict` 時 exit 1），讀不到就 `VARIANT_SYNC: INVALID`。（B8a）
- CI 收據（C5，預設關閉）：`delivery.py ci` 記交付 commit 每個 workflow 最新一次 run 的 id、attempt、結論和 workflow 檔雜湊；`director_work.json` 的 `delivery.ci_receipt` 開了才強制；沒有 CI 記 NOT_AVAILABLE，gh 不能用記 INVALID。（B8b）
- `usage_line.py wrap-up`：用量到收尾線時，把 PO 臨時指示寫進狀態檔，再對自己的工作樹做暫存提交（只收已追蹤檔、不推送；合併或 rebase 中、detached HEAD 拒絕）；有 `--dry-run`。（B8c）
- 轉述 PO 指示沒有出處：`dispatch_check.py --order／--report／--log` 和 `stop_gate.py check` 會警告 `PO_UNSOURCED`；`--strict` 或 `stop_gate.po_source_strict` 才擋。（B8c）
- `locks.registry`：同一台機器的專案共用一個鎖登記檔；新指令 `dwlock.py registry`；別的專案拿著 PERF 時警告 `LOCK_OTHER_PROJECT`。（B8c）
- `usage.accounts`：帳號對用量檔，加上 `usage_line.py account`；查不到帳號就是 `NOT_AVAILABLE`，不會猜。（B8c）
- `usage.exempt_pct`：過了停止線的收尾豁免上限；用完是 `OVER_EXEMPT`，只放行讀檔、狀態檔和 `final_allow` 列的指令。（B8c）
- `stop_gate.py timer-add／timer-done／timers`：喚醒計時登記；`leftovers` 會列出還沒做完的計時，鎖改用 dwlock 自己的讀法列出。（B8c）
- `_runtime.py --check`：列出只有平台知道的設定哪些還沒填；`doctor.py` 在專案有 `director_work.json` 時也逐項列出，沒填的印 WARN。（B8c）
- 限制性規則要寫理由、範圍、誰決定、何時回頭看（G-17）：docs/02 加規則，`DECISION_REGISTER` 加 `KIND: SAFETY_FLOOR | TASTE_OR_PHASE`、`REASON`、`SCOPE`、`DECIDED_BY`、`REVIEW_AT` 欄，`RESEARCH_CONSOLIDATION` 加「被規則排除的選項」節；`gate_check --final` 對品味類限制沒寫 `REVIEW_AT` 印 `~ WARN RESTRICTION_NO_REVIEW`，研究彙整缺這一節印 `~ WARN RESEARCH_EXCLUDED_MISSING`，只提醒不擋。

### 行為改變

- **BREAKING** 共通規則搬到 `AGENTS.md`（N10）：`templates/CLAUDE_PROJECT_SECTION.md` 只剩標題、一行 `@AGENTS.md` 和平台專屬的一行；`memory_size_check --chain --rules-file`、`lang_check`、`doctor` 會跟著匯入讀 `AGENTS.md`，匯入的內容也算進必讀量。
- **BREAKING** 說完成要附實際輸出（N13）：`gate_check --report` 的 RESULT 寫 PASS，卻沒寫到真的存在的證據檔、也沒貼指令輸出，就不過；`stop_gate --hook stop` 說做完卻沒附輸出，擋一次。
- **BREAKING** 總監只派工和審查（DW6）：在 `runtime.roles` 標出總監後，`hook_guard --hook pre-tool` 擋總監寫別的檔或跑會改 repo 的 git 指令（`DIRECTOR_WRITE_BLOCKED`，exit 2）。
- 修正輪數（R-05、DW6）：接續前一張工單的修正照樣累計，第 4 輪前沒有根因研究是 ERROR；換候選也算一輪。
- 寫 `DW_RULES = 4.0.0` 的工單：沒有 C0 或候選少於 3 個是 FAIL；驗收表缺新欄位是 WARN（`--strict` 擋，數值沒單位一律只提醒）；`--final` 沒有審查現在候選的領域審查是 FAIL，`--warn` 不放行。沒寫 `DW_RULES` 的舊工單只多 WARN。
- `release.py`：同一天第 3 次發版，`--execute` 沒帶 `--reason` 就停，dry run 只印 PLAN；多 `lang`、`plain` 兩步，只提醒不擋。
- 語言：`resume_inject` 第一行一定是語言行；`dispatch_check` 派工沒寫語言印 `LANG_MISSING`；`doctor` 幾處語言設定不一樣印 `LANG_MISMATCH`，只提醒。
- `hook_guard --hook pre-tool`：多了危險指令規則，符合就擋；規則可以在設定裡增減。
- 必讀：四份常駐檔的例子、清單、理由搬到 docs/06b，原處留規則句和指向；docs/01 第一句改成最高原則。
- 協調者自己的成品也要獨立審查（L-400-04）：`gate_check --final` 遇到總監自簽、沒寫審查者、沒寫 MANAGED_BY、審查者歸總監管或沒有裁決時判 FAIL 並印下一步；PO 審算獨立；4.0.0 以前的專案只 WARN；`templates/GATE_VERDICT.md` 加 `REVIEWER:`、`MANAGED_BY:` 兩行。（B8b）
- `lang_check --plain` 不再把「複合詞後面接說明」（例如「凍結項目（…）」）誤報成沒解釋。（B8b）
- 必讀瘦身（B8d）：README 的模式說明改指 docs/14、跨變體借用表搬到 docs/14、BOOTSTRAP 小白快速路徑第 1、2 點的細節搬到 docs/13、docs/03 刪掉 docs/06b 已有的重複；小白鏈和一般鏈各少約 1,190 B，常駐（docs/01、03、06、08 四份的 LF 位元組）7,997→7,924；規則一條沒刪，上限與既有測試沒改；新增 selftest 組 test_must_read_slim_400。必讀量怎麼量（B9b 補寫）：一般鏈跑 `python -I -X utf8 tools/memory_size_check.py --chain README.md BOOTSTRAP.md docs/01_roles_authority.md docs/03_communication.md docs/06_resume_lossless.md docs/08_safety_rules.md --rules-file templates/CLAUDE_PROJECT_SECTION.md`，小白鏈在 `--chain` 再加 `docs/12a_before_brief.md`；看 `CHAIN:` 行的 `bytes`（檔案在磁碟上的位元組，CRLF 工作樹照 CRLF 算，`lf_bytes` 是換成 LF 的數；規則段跟著匯入 `AGENTS.md` 一起算），上限 24,576。4.0.0 定版前（B9b）在 Windows CRLF 工作樹量到一般鏈 21,900、小白鏈 23,345（LF 是 21,622／23,057）。
- `doctor.py` 沒有 pre-tool 項目時：專案已裝了別的 hook_guard 項目、或設了 `runtime.danger`／`runtime.roles`，印 WARN（算進 warn 數）；其他專案照舊印 INFO。
- 裝了 Vale 時，已附白話的代號和名詞不再被重複提醒：代號和名詞以內建檢查為準，其他 Vale 提醒照舊併進來。（B8e）
- 換計畫不再整項搬丟、PO 的原則不再被新提案推翻（G-19、G-20、G-21）：總待辦表被取代的列沒寫搬到哪個 TODO、取消的列沒寫理由、還開著卻在等一個已經不在的 TODO，`gate_check --final` 會提醒；新增 `worktree.py unlisted`，列出沒合併、表上也沒寫的分支和工作樹，換計畫和每週複查跑一次；換架構前從程式和線上設定列「換架構功能清單」（DECISION_REGISTER F 節），不搬的沒告訴 PO 也會提醒；PO 定過的長期原則在決定表標「原則」，工單和待決頁的建議要寫「原則對照」，沒寫會提醒；都只提醒不擋。（B8f）
- Linux（Ubuntu）上的 4 個問題修好了：`status.py` 列得出程序（PROC 行）、`bootstrap_repo --add /tmp/...` 這類寫法會提醒（B9b 起照 .gitignore 語法當成錨在專案根目錄的 pattern，印 `~ WARN ANCHORED_ROOT_NAME`，不再 exit 2）、印出的指令和 `evidence_record` 改用 `python3`、`pause_ctl stop` 不再把殭屍程序算成沒停；另外 `pause_ctl stop` 改成等到程序真的離開（最多 `--settle` 秒，預設 10），`dwlock` 在裝與沒裝 psutil 的 Python 之間不再搶走活著程序的位子（程序開始時間一律用 Unix 秒），`hook_guard.py` 改為必裝，CRLF 檔的換行不再被 `git diff --check` 當成行尾空白，Python 3.12 不再印無效跳脫字元警告，selftest 不再受主機的 `GIT_CONFIG_*` 影響；README 的變體版號改寫成 `X.Y.Z+<標籤>.N`，Windows 上 `dwlock run` 的指令直接寫 `bash`（會叫到 WSL）時印 `~ WARN WSL_BASH` 提醒改用 Git Bash 的完整路徑。（B8g）
- 防護類修正（B9a）：
  - `hook_guard --hook pre-tool` 不再把 commit 訊息或 `--grep` 的引號內文字當成危險指令（D01～D03 先拆出 git 子指令，丟掉 -m／-F／--grep 等選項的值再比對）；D01 也擋刪遠端分支（`push origin :x`、`--delete`），D04 也擋 `del /s`、`rd /s`、`rmdir /s`。
  - DW6：config、update-ref、notes、gc、fetch、replace 等也算寫入，只讀的寫法照常通過（branch／tag 列出、stash list／show、worktree list、config --get／--list、notes list／show、show-ref 等）；mkdir、patch 算寫入；`write_tools` 可寫萬用字元，預設含常見 MCP 寫檔工具；有 `agent_id`（subagent）的呼叫不算總監；擋下訊息印出正確的目標（sed -i 印檔名、New-Item 印 -Path 或位置參數）。直譯器寫檔（python -c）等擋不到，寫在 docs/15。
  - `stop_gate` N13：問句、「完成一半」、「completed; next」不算說完成；附輸出要是這一輪真的跑出來的（``` 段對得上對話紀錄，或這一輪寫的檔、證據紀錄），只寫一個本來就在的檔名不算。新設定 `runtime.stop_gate.output_fresh_s`（預設 3600）。
  - `usage_line`：重置時間已過的視窗不算，全部過了就是 UNKNOWN（不擋、也不能當合法停下理由）；`final_allow` 的狀態檔比對完整路徑，不只檔名。
  - `pause_ctl` 暫停時：一行裡每一段都要是 `pause_ctl.py status|procs|stop` 才放行，串接、轉向、背景執行、拆不開的都擋；`WebFetch`、`WebSearch` 算讀取，照常放行。
- 同時搶鎖不再兩邊都拿到（B9b）：`dwlock acquire` 在一個短暫的全域 guard（鎖資料夾裡的 `_acquire.guard`）裡搶位子，寫好位子後再看一次，有衝突就撤回；剛建好、主人還沒寫進去的位子不會被當成沒人用收走。`acquire` 沒帶 `--pid` 印 `~ WARN LOCK_NO_PID`：要帶一個會活到工作做完的程序 pid，不然鎖會跟著短命的指令一起被回收。
- `worktree.py merged`（B9b）：分支還沒有自己的 commit（例如剛開的 worktree）印 `NOT_MERGED_NO_COMMITS`，不算已合併；已合併但還有未提交檔的印 `DIRTY_MERGED` 並列出檔名，不給移除提示；只有乾淨的才是 `MERGED_NOT_REMOVED`。
- 換架構功能清單（DECISION_REGISTER F 節，B9b）：「搬到 TODO」和「不搬理由」都空的列印 `~ WARN CARRY_DROPPED`；「搬到 TODO」沒寫 TODO 編號、或寫的編號不在 D 節總待辦表，印 `~ WARN CARRY_DANGLING`。都只提醒。
- `bootstrap_repo --add`（POSIX，B9b）：開頭是 `/` 的一律照 .gitignore 語法，當成錨在專案根目錄的 pattern，不再看磁碟上有沒有那個資料夾（專案還沒有 `lib/` 時 `/lib/` 也收）；只有寫成專案自己的完整路徑才當成檔案路徑。第一段是系統根目錄的資料夾、專案裡卻沒有的（`/tmp/...`）印 `~ WARN ANCHORED_ROOT_NAME`，照樣寫成 pattern。
- `handoff.py export`（B9b）：`director_work.json` 讀不到或 `language` 欄位有錯時印 `~ WARN LANG_CONFIG`，不再默默跳過語言檢查。
- 公開文字不再出現來源專案的教訓代號（B9b）：CHANGELOG、docs、範本和工具裡的這類代號都改成中性編號 `L-400-01`～`L-400-24`；`privacy_scan` 加 `lesson_code` 規則，代號又出現就是 HIT（`release.py` 用同一套規則）。
- README 和 `templates/VARIANT_README.md` 的系列表改成這一批的版號：基板 `4.0.0`、`4.0.0+cld.3`、`4.0.0+ds.9`、`4.0.0+cdx.14`、`4.0.0+agy.8`。（B9b）
- 合併後在 Linux 跑全套抓到的兩項（B9c）：`stop_gate` N13 找回覆裡寫到的相對檔名時，只看設定檔所在資料夾，目前資料夾要在工作區裡（設定檔資料夾之內；設定檔放在 `DIRECTOR/` 時是放 `DIRECTOR` 的那一層之內）才一起看，不相干資料夾裡剛好同名的新檔不再算成這一輪的輸出；selftest 的 bootstrap B13 在 POSIX 上改成 B9b 的新行為（專案外的 `/路徑` 照錨定 pattern 寫入、印 `~ WARN ANCHORED_ROOT_NAME`、exit 0），Windows 仍是 exit 2。
- `worker_clone.sh import`（B9d）：失敗時會說出 git 的錯誤訊息（以前被丟掉）；把物件搬進主 repo 時不讓 git 自動整理（gc）插在中間，免得剛搬進來、還沒掛上分支的物件被清掉；暫存的隔離 repo 放在呼叫者自己的暫存資料夾（TMPDIR，Git Bash 下也認 TEMP），不再一律放到整台電腦共用的使用者暫存區。`run_worker.sh`（B9d）：linked worktree 要用的兩個小檔以前放在 `mktemp -d` 的資料夾、用完不刪，會一直堆在暫存區；現在放在呼叫者的暫存資料夾（同上），程序結束時（正常結束、docker 失敗、被中斷）都會刪掉，但會等容器結束才刪；`--dry-run` 也會刪。
- git 指令一時失敗不再被當成答案（B9e）：工具呼叫 git 失敗（結束碼不是 0）時，一律說出 git 的結束碼和它自己的錯誤訊息，不再把空輸出當成「沒有這個檔」「沒有 remote」「沒有落後」「工作樹乾淨」或「這是主工作樹」。`doctor` 的 worktree、isolation 兩項改印 CONFIGURED_NOT_VERIFIED「git rev-parse failed: …」；`setup_project_settings` 的錯誤訊息附 git 原話；`delivery`、`gate_check`（--after-verdict、BASE_REF）、`handoff`、`measure_guard`、`readme_check`、`release`、`scope_check`、`usage_line`、`worktree merged`、`worker_clone.sh create` 遇到 git 失敗都改成停下或標成沒檢查；selftest 的 expect() 失敗時附上工具 stderr 的最後一段。新增 selftest 組 test_git_fail_400b9e。
- 不再用「可能已被別人接手的 PID」結束程序（B9e，git 一時失敗的根因）：Windows 會把剛結束的程序的 PID 很快發給新程序；以前 `pause_ctl stop` 逐一 taskkill 已被整棵樹結束掉的成員、selftest 的 test_pause 在 `finally` 再對已結束的子程序 `os.kill` 一次、test_runtime_guards_400 的清理用 PID taskkill，都可能結束掉同時在跑的另一個程序（例如另一條平行測試的 git，結束碼 15 或 1、沒有任何輸出）。現在 `pause_ctl stop` 記下讀程序表的時間，只結束「在那之前就已經存在」的程序（Windows 先開 handle 再比對建立時間，持有 handle 期間 PID 不會被重用）；其餘照舊列為 REMAINING。selftest 的清理改成帶建立時間比對，test_pause 不再對已結束的子程序再發一次 kill。

### 遷移

- 照 `docs/15_upgrading.md`〈4.0.0 遷移〉做三項 BREAKING：總監段落搬到 `AGENTS.md`、報告附實際輸出、拿掉總監的改檔權限並接 `hook_guard`；專案的 guard_check 改跑 `round_check --across`。
- 要照 4.0.0 規則審的工單，表頭寫 `DW_RULES = 4.0.0`，補 C0 調查和驗收表的新欄位；總監自己做的工單，裁決要寫 `REVIEWER:` 和 `MANAGED_BY:`，審查者不能歸總監管（L-400-04）。
- 變體新發版改用 `+<平台>.<序號>`；已發布的 `-<平台>.<序號>` 版號不用改，工具照樣讀。
- 變體：`BASE_VERSION` 和 `CHANGELOG-upstream.md` 換成 4.0.0 的版本（selftest 從這兩份讀上游版號）。

### 延後

- 整合試跑（C6，多張工單合起來試跑）：要先定合併順序和衝突規則，規模太大，排 4.1.0；在那之前照 3.0.0 的替代做法，把要合的分支開在一個整合 worktree 照常跑 CHECKS。
- 真實跨平台交接：屬於各變體，在各變體發行前做；`stop_gate`、`usage_line` 的提醒是純文字，平台要 JSON 的也由各變體轉接層包裝。

對齊初衷：初衷 5（成品要真的對：說完成要附輸出、獨立審查、凍結要驗對）、初衷 2（省額度：先找現成的、用量線、迴圈擋下）、初衷 4（中斷不丟進度：收尾檢查、喚醒紀錄、原子寫入）、初衷 3（PO 不用盯細節：語言和白話檢查），每輪必讀沒有放寬上限。

## 3.0.0 — 2026-11-28

MAJOR（PLAN §6.9：一個基板加四個 adapter；這是基板，分支 v3-base）。照常的舊檔案和舊設定大多照樣通過；會從通過變成不通過的情況列在「行為改變」，該怎麼改寫在「遷移」，這次沒做的寫在「延後」。兩個原則：每加一條規則就要併掉另一條；硬線靠工具，不靠文字。

### 新增

- `tools/_common.py`（G1）：工具共用的原子寫入（`write_bytes_atomic`／`write_text_atomic`／`write_json_atomic`）、log 尾端讀取（`tail_lines`／`tail_jsonl`）和 git 路徑判斷。waiver、gate_check、setup_project_settings、transcript_audit、line_brief、loop_guard 改用它。
- `_common.exit_code_from`／`gate_status`（G2）：從命令輸出讀結束碼。要剛好讀到一個結束碼才算數；沒有結束行、兩個不同的碼、空字串或不是文字，結果都是 INVALID，不會是 PASS。
- `tools/bootstrap_repo.py`（D6，取自 dshdw）：把只在本機用的檔（預設 `.claude/settings.local.json`，`--add` 可加 `CLAUDE.local.md` 等）寫進 git 真正讀的 exclude 檔（`git rev-parse --git-path info/exclude`，所有 worktree 共用）。在 linked worktree 裡 `.git` 是檔案，以前文件教的 `echo ... >> <REPO>/.git/info/exclude` 會失敗。寫完用 `git check-ignore` 確認才算 DONE；已被追蹤的檔是 FAIL（要 PO 決定）；`--check` 只回報。不 commit、不改 `.gitignore`。
- `memory_size_check --chain FILE...`（D4，取自 dshdw）：量一條必讀鏈（開工前一起讀的檔）。每個檔一行 `CHAIN`（位元組、CRLF 檔另列 LF 位元組、約略 token），再列出兩個檔共有、連續 3 行以上的段落（`DUP a:行-行 = b:行-行 (n lines)`；空行略過，只有標點的行不當段落開頭），最後一行 `CHAIN: PASS|FAIL|INVALID|MISSING files= bytes= (limit) lf_bytes= ~tokens= dups=`。上限預設 24576 位元組（PLAN §6.9-2 的 24 KB 必讀上限），`--max-bytes` 可改。超過是 FAIL；空檔、不是 UTF-8 的檔是 INVALID（照 G2）；重複段落只列出，不會 FAIL。除了 `--max-bytes` 不能和別的選項一起用。
- `_common.usage_number`／`usage_numbers`／`usage_partial`／`partial_line`（D7，取自 dshdw ds.7）：基板共用的用量格式。token 數必須是非負的有限數；布林值（`True` 不是 1 個 token）、文字（連 `"12"` 也不收）、負數、無限大、清單都算 0，並記下欄位名稱。只要有一個這種值，結果就是 `partial`。哪個檔、哪些欄位存用量，由各平台的轉接自己讀；遇到不是數字的值怎麼處理，統一照這裡。
- `usage_report`、`usage_mix`（D7）：改用上面的共用規則。輸出多 `partial`、`invalid_count`、`invalid_fields` 三個欄位；有壞值時多印一行 `PARTIAL usage: …`，說明總數是下限，不是實測值。以前布林值 `True` 會被當成 1、負數會照加、`"12"` 會讓 `usage_report` 噴 traceback。exit code 不變。
- selftest 新增 `test_usage_partial_300`（D7）：單元案例、兩支工具的壞值和乾淨案例、`--since` 範圍外的壞值不算，加上 6 個 mutation。
- `tools/safety_gate.py`（D1，合併 dshdw ds.7 和 agydw）：安全閘門的規則。`director_work.json` 新增 `"strength"`（light／standard／strict，預設 standard）和選用的 `"safety"` 開關。light 全關；standard 只開 `tests_first`；strict 全開（`tests_first`、`plan_gate`、`spec_review_for_standard`、`stop_after_rounds` 1、`prefer_auto`）。`--lock-tests` 印 `TESTS_LOCKED` 清單（路徑有空白就加引號），`--plan-hash` 印 `PLAN_APPROVED` 行，`--show` 印目前的設定。
- `gate_check --order`／`--match`（D1）：Standard／Strict 工單跑上面的安全閘門。`--match --candidate` 從候選 commit 讀鎖住的測試檔比對（dshdw ds.7 的做法）；`TESTS_LOCKED` 的路徑可以有空白、可以加引號（agy 的路徑解析）。`--match` 現在也收 `--repo` 和 `--config`。
- `setup_check`（D1）：認得 `strength`、`safety` 兩個欄位，並用同一套規則檢查值。
- `templates/WORK_ORDER.md`（D1）：E 節加 `TESTS_LOCKED` 欄位和寫法；`director_work.example.json` 加 `"strength": "standard"`、`"safety": {}` 和說明。
- selftest 新增 `test_safety_gate_300`（D1）：三種強度、鎖住的測試（帶空白和引號的路徑、2.2.3 一行寫法、候選 commit 裡改過或刪掉）、沒有 PO 回覆就放鬆、PO 回覆後放行、型別不對的值、strict 的 STOP_RULES、計畫核准和規格審查、三個指令、setup_check，加上 9 個 mutation。
- selftest 新增 `test_gate_fail_closed_300`（G2）：每個閘門工具在缺檔、空檔、解析失敗、逾時、子程序非 0、程式找不到時，都必須 exit 1 或 2、沒有 traceback、沒有 PASS／OK／CLEAN 結論行；另有 mutation test，把每個新檢查拿掉後要有案例變錯。
- `tools/spec_gate.py`（R6、R7、C1，硬底線）：規格閘門。初衷卡要 `LOCKED`、版次是數字、有「使用者確認時間」和「使用者確認原話」、「未決事項」每項寫「已解決」或「暫緩」加使用者原話（沒有就寫「- 無」）、「現成方案調查」至少一項；`approve` 寫 `<版次>-<sha>.md` 快照（和 `gate_check --brief --snapshot` 同一個檔）並印 `BRIEF_LOCKED` 行，`check` 核對卡在確認後沒再改過（改了是 CHANGED，回到關卡重談、重新確認）。讀不到、空檔、不是 UTF-8 是 INVALID。不靠 hook：`gate_check --hash`、`dispatch_check --log`、`worktree.py open` 都先跑它，所以小白模式（不裝 hook_guard）走這三個工具時也擋得住；總監不經過這些工具、自己開 worker 或寫檔，基板擋不到，要靠各平台 adapter 的 hook（審查 5-3）。
- `templates/BRIEF.md`：加「使用者確認原話」欄、「限制」「未決事項」「現成方案調查」三節；`templates/CLAUDE_PROJECT_SECTION.md` 的「品質」一句併入「動手前先深入找現成的，找到就採用」（R7，併進原句，沒有多一條）。
- selftest 新增 `test_spec_gate_300`：完整卡、核准前、核准後、CRLF、確認後改卡、13 種不完整的卡、已解決／暫緩、空白範本、缺檔／空檔／非 UTF-8，以及 `gate_check --hash`、`dispatch_check --log` 兩個入口。反向對照：同一組測試對 HEAD 的工具跑，53 項有 36 項失敗。
- selftest 新增 `test_director_in_project_300`（R3、G4）：預設忽略 `DIRECTOR/`、git status／`git add -A` 看不到總監的檔、linked worktree 也忽略、快速路徑的 `DIRECTOR/.gitignore`、已被追蹤是 FAIL、舊的 repo 外 DIRECTOR 照樣能用，加上文件檢查。
- `tools/handoff.py`（R5、C3，取自 baton 的做法）：換總監（換平台、換帳號）用。`export` 查 `DIRECTOR/INDEX.md` 有沒有指到規格、決策、進度、待決、日誌五個檔，再把派工紀錄、還沒派出的草稿、未關閉的待決事項、各 worktree 沒 commit 的工作、候選分支、stash、外部狀態（待決頁網址、GUARDS、工作線）寫成 `DIRECTOR/HANDOFF_MANIFEST.md`，路徑都是相對的；`verify` 比對現況，有變動是 STALE；`quiz`／`score` 是 15 題換手測試，答對 14 題才過，key 放在總監資料夾裡會被拒絕。缺檔、壞 JSON、非 UTF-8 是 INVALID（exit 2）。
- `templates/DIRECTOR_HANDOFF.md`（R5、C10）：一句提示詞「讀 `DIRECTOR/INDEX.md`，照它接手，不要重問已確認的需求。」、讀不到檔時的長版提示詞、交出和接手的步驟、換手測試和路線。`templates/DIRECTOR_FILES.md` 加 `INDEX.md` 骨架；README 和 BOOTSTRAP 第 3 步列出 `INDEX.md`；`docs/06` 一句提到 `INDEX.md`、`handoff.py`（拿掉只剩一行的「為什麼」，常駐規則大小不變），`docs/06b` 加「換總監」一節。
- selftest 新增 `test_handoff_300`（R5、C3、C10）：export 的計數和清單內容、清單沒有絕對路徑、清單不進 git、verify PASS 和三種 STALE（規格改了、多了沒 commit 的檔、多派一張工單）、INDEX 缺檔或沒指到、INVALID 四種、key 放錯位置、quiz 不洩漏答案、15/15、14/15 過、13/15 不過、缺答案、紀錄太薄時 quiz FAIL，以及文件裡的提示詞和工具列。
- `tools/delivery.py`（C2 硬底線、C4，取自 cdxdw 的交付合約和驗收紀錄，簡化成平台無關的一個檔）：`record` 要帶 `--order`，候選 commit 要是要交付的 HEAD，而且要等於那張工單最新裁決（`*VERDICT*.md`）寫的 `CANDIDATE_HEAD`（`GOVERNANCE = Direct` 的工單沒有裁決，免比），才寫 `DIRECTOR/evidence/DELIVERY.json`；候選是呼叫的人填的，所以要對回裁決驗過的那一個（審查 P1-4、5-4）。記下每個交付檔的大小和 SHA-256（commit 裡的檔取 commit 的版本，有沒 commit 的改動是 `DIRTY`；建置產物取磁碟上的）；換候選就清掉舊判定（`JUDGMENTS_RESET`）。`judge` 每個驗收條件、每個環境、每種判定各記一筆：auto（自動跑）、manual（手動 E2E）、review、po，附證據檔的雜湊。`check` 重新核對：交付 SHA、檔案大小雜湊、E2E 紀錄的 `CANDIDATE:`、證據有沒有被改、每個 AUTO／REVIEW 條件在每個環境都有 PASS（手動跑不能代替自動跑），PO 條件只印 `PENDING_PO`。缺紀錄、壞 JSON、非 UTF-8 是 INVALID（exit 2）。
- selftest 新增 `test_delivery_300`（C2、C4）：候選不是 HEAD、短 SHA、repo 外和絕對路徑、缺檔、沒 commit 的改動；紀錄內容（大小、雜湊、相對路徑）；判定的錯誤輸入；手動跑不算自動跑、一個環境不能代替另一個、最後一筆算數、PO 判定；成品變了、證據變了、E2E 跑的是別的候選、交付 SHA 被改、壞紀錄；`--final` 沒紀錄、找不到 repo 都 FAIL，`--warn` 不放行；換候選清掉判定；拿掉 SHA 比對的 mutation。`test_final_225`、`test_final_outcome_300` 會過的案例補一份交付紀錄。
- `tools/worktree.py`（D3、G6，取自 dshdw 的 worker worktree 和 cwd 檢查）：`open` 每個 worker 開一個 git worktree，放在專案旁邊（預設 `<REPO>/../wt/<工單>`，分支 `wt/<工單>`）；開在專案資料夾裡面、資料夾已存在、工單代號有怪字元都拒絕，不刪任何東西。`status` 印報告要抄的 `WORKTREE:` 行（從 git 資料夾判斷，子模組不會被當成 worktree）；`cwd` 是開工第一步，目前資料夾不是工作區（子資料夾也不算）就 BLOCKED、什麼都不寫；`temp` 把 TEMP／TMP／TMPDIR 指到 `<工作資料夾>/tmp`；`same` 用 git common dir 判斷兩個資料夾是不是同一個 repo（G6）。
- `tools/install.py`（C7）：安裝或升級 `DIRECTOR/tools/`。`manifest` 是有版號的檔案清單（每個檔的大小和 SHA-256）；`install` 預設只列要做的事，`--execute` 才裝：拿鎖（第二個安裝印 BUSY）、在暫存資料夾組好並逐檔驗雜湊、舊資料夾整個改名成 `.bak-<舊版>-<時間>` 並驗過、再換上新的，任何一步失敗就放回舊的；專案自己加的檔保留，裝過後被改的檔列 `~ EDITED`（備份裡有）。`check` 照 `INSTALL_MANIFEST.json` 核對。
- `templates/VARIANT_README.md`（D8、G8）：變體 README 範本：三段（新增、沿用上游（轉接覆寫要列理由）、拿掉（NOT_PORTED：為什麼沒做、少了會怎樣、替代做法））加一段「跟上游的紀錄」（審查 5-5）。
- selftest 新增 `test_worktree_300`、`test_loop_wait_tools_300`、`test_install_300`、`test_audit_source_300`、`test_variant_readme_300`（上面各項，含 mutation）。
- `docs/13_bootstrap_details.md`、`docs/14_user_guide.md`（plan 6.9-2、G5）：BOOTSTRAP 第 0～14 步的完整做法、README 的使用說明，原文搬過來，需要時才讀。selftest 新增 `test_chain_size_300`：常駐四份 ≤ 8 KB、`memory_size_check --chain` 量 README＋BOOTSTRAP＋常駐四份 ≤ 24 KB、每份 docs 都在檔案地圖、啟動提示詞只讀這條鏈、R4 和 D9 併進原句。
- 「隔離要能驗證」（C8，原理）：併進 `docs/07` 盲審稽核那一行，沒有新條目；各平台的檢查程式留在 adapter（cdxdw 已有）。selftest `test_optional_items_300` 檢查它和 C5、C6 的延後紀錄。

### 行為改變

- `gate_check --final`（C2，硬底線）：也跑 `delivery.py check`。沒有 `evidence/DELIVERY.json`（`NO_DELIVERY`）、交付的 commit 不是驗過的候選、交付的檔變了、找不到 repo 核對檔案、E2E 紀錄寫的是別的候選、哪個環境少了 AUTO／REVIEW 判定，都是 FAIL；`--warn` 不放行。
- `setup_project_settings` 的 `NOT_IGNORED`（D6）：提示改成 `bootstrap_repo.py`，並印出要寫的 exclude 檔實際位置（linked worktree 也對）。判定本身沒變。`BOOTSTRAP.md` 第 4、7 步改用 `bootstrap_repo.py`。
- agy adapter（G2，agy P0，`build/agy-base` 另一個 repo）：`templates/workflows/gate_verify_workflow.py` 拿不到結束碼時判 `INVALID`，不再判 `PASS`。舊版只看回覆第一行，沒有「非 0 結束碼」那行就當通過，所以命令還在跑、格式改了、空回覆、結束碼前多一行標頭都會假 PASS；新版要整段回覆裡剛好一個結束碼。agy 自己的 selftest 新增一組，8 種回覆比對：舊版 4 個假 PASS → 新版 0。agy 的 CHANGELOG 要求最上面是版本號，所以記在這裡。
- `gate_check --final`（D2，取自 dshdw，硬底線）：只有「`evidence/E2E/` 有非空的檔」不夠了，還要真的跑完而且成功。任何一份紀錄有非零結束碼（`EXIT_CODE: 1`、`exit=1`、`Command exited with code 1`），或有一行以 `FAIL`、`FAILED`、`ERROR:`、Python traceback 開頭，就 FAIL；至少一份紀錄要有 `EXIT_CODE: 0`（或 `exit=0`）或 `RESULT: PASS`（RESULT／STATUS／VERDICT 配 PASS／OK／SUCCESS），否則 `E2E_INCOMPLETE`；不是 UTF-8 文字的紀錄也是 FAIL。`--warn` 不再把 `--final` 降成 WARN。`templates/GATE_VERDICT.md` G 節、`docs/02`、`tools/README.md` 跟著改。
- `gate_check --order`／`--match` 的 Standard／Strict 工單（D1，預設強度 standard）：工單沒有 `TESTS_LOCKED` 就 FAIL（沒有測試檔的工作寫 `- NONE  # 原因`）；鎖住的測試檔變了也 FAIL。`director_work.json` 把強度調成 light 或關掉開關，沒有 PO 在 PO_PENDING 回覆就 FAIL（worker 不能自己關）；`strength`／`safety` 的值型別不對，或 `director_work.json` 讀不了，也 FAIL。Direct 工單不受影響。已知限制：把 `"strength": "strict"` 刪掉會回到 standard，工具看不出來。
- `line_brief`（G1）：讀 log 尾端時，被截斷的第一行會丟掉，不再印出半行。
- `line_brief --log-lines 0`（G1）：什麼都不印。2.6.0 會印出整段。
- `gate_check --hash`（R6）：工單（有 `GOVERNANCE =` 行的檔；審查 P2-8 起，放在 `orders/` 或檔名是 `WO-<n>` 開頭的手寫工單也算，報告、裁決、審查、請求、RESUME 檔不算）的初衷卡沒過 `spec_gate` 就不印 DISPATCH 行，exit 1。初衷卡依序找 `--brief`、工單同資料夾、工單旁的 `DIRECTOR/`、上一層（`DIRECTOR/orders/` 的情形）；都沒有就是 FAIL。報告、裁決不受影響。`gate_check --brief --snapshot` 也要求上面的內容檢查。
- `dispatch_check --log`（R6）：log 裡有 DISPATCH 行，而 log 旁的 `BRIEF.md`（或 `--brief`）沒過 `spec_gate`，就是 FAIL、exit 1，不必加 `--strict`。沒有 DISPATCH 行的 log（還在談需求、做調查）不受影響。
- 總監資料夾的位置（R3、G4）：預設從 repo 外（`<WS>/DIRECTOR/`）改成專案資料夾裡的 `<REPO>/DIRECTOR/`，但不進 git。`bootstrap_repo.py` 的預設清單多了 `DIRECTOR/`（寫進所有 worktree 共用的 exclude 檔）；git 已經在追蹤 `DIRECTOR/` 是 FAIL，要不要移出版控由 PO 決定。小白快速路徑先寫 `DIRECTOR/.gitignore`（內容 `*`），不必等工具。`BOOTSTRAP`、`README`、`docs/12` 跟著改。
- `loop_guard`（D5）：`--config` 檔可設 `wait_tools`（等 subagent 結果的工具名稱）。這些呼叫不算重複、輪流或輪詢；參數被拒、subagent 失敗沒人處理照舊報。判斷和門檻只有 `loop_guard.py` 這一份，各平台的 hook 都呼叫它。
- `transcript_audit`（C9）：重建紀錄的 `sources` 每個檔多一個 `lines`（行數），和 `sha256`、`bytes` 一起記。
- 必讀瘦身（plan 6.9-2、G5、R4、D9）：總監開工前讀的鏈從 89 KB（README 53.6 KB、BOOTSTRAP 26.1 KB、常駐 docs 9.5 KB）降到約 22 KB：README 只留啟動提示詞、接手那一句和檔案地圖（6.8 KB），BOOTSTRAP 只留第一則回覆的做法和步驟清單（7.0 KB），常駐四份 8.2 KB。啟動提示詞第 1 步改成「README → BOOTSTRAP → 每輪必讀的 01、03、06、08，其他照地圖需要時才讀」，不再要求讀完 docs/01～10；`PURPOSE.md` 改在談需求前讀。常駐規則搬走的細節（範圍、PO 訊息的晚讀與撤回、ACT、IN_FLIGHT 欄位、大型 build、git／下載細節）移到 `docs/06b`、`docs/08`，意思不變。R4（講白話、術語先解釋）併進 `docs/03` 回報那一行，D9（同一呼叫失敗兩次，先寫一行原因和下一步）併進 `docs/01` 換人那一行，都沒有新條目。selftest 的 `MUST_READ_LIMIT` 從 9550 降到 8192；檢查 README／BOOTSTRAP 字句的測試改成兩份一起查（`doc_text`：README＋docs/14、BOOTSTRAP＋docs/13）。`docs/06` 補回 63edfb0 拿掉的「其他理由見 docs/10。」（`test_must_read_reasons` 從那時起是失敗的）。
- `release.py`（plan 6.9-3）：變體版號改成「上游版號＋`-標籤.N`」整組比較，只要整組比遠端每個 tag 都大就可以。上游版號變大時序號可以從 1 重來（`v2.2.1-x.2` 之後可以發 `2.2.2-x.1`）；比遠端小的照舊停下。2.6.0 要求序號永遠不重來。工具雖然收從 1 重來的序號，DW 系列的規定是序號接續前一版（cdx.11、agy.7、dsh 的 ds.8；總監 11-28），不從 1 重來。
- 下面是 G2 的硬線「閘門拿不到結果，就是 FAIL 或 INVALID，不能是 PASS」：
  - `gate_check --po-acceptance`：空檔或不是 JSON 的檔，從 `~ UNBOUND_PO_REPLY` 註記（OK）改成 `INVALID PO_ACCEPTANCE file`（FAIL，exit 1）。檔案可讀但記錄清單是空的，照舊是註記。
  - `round_check`：空檔，或不是 UTF-8 的檔，從 `ROUNDS: PASS` 改成 FAIL（`INVALID empty file`／`INVALID not UTF-8 text`）。內容沒有 FIX_ROUNDS 的檔照舊通過。
  - `memory_size_check`：空檔或不是 UTF-8 的檔是 `INVALID EMPTY`／`INVALID NOT_UTF8`（exit 1）。多檔模式的最後一行可能是 `SIZE: INVALID`，並多一個 ` invalid=n` 欄位。
  - `audit_log verify`：空的 log 從 `OK` 改成 `INVALID EMPTY`，最後一行是 `EMPTY`，exit 1。`doctor` 把空的 log 視為「設定了但還沒驗證」（CONFIGURED_NOT_VERIFIED），和不存在的 log 一樣。
  - `dispatch_check --log`：空的 log 從 `DISPATCH_CHECK: OK records=0` 改成 `FAIL input`（exit 2）。log 有內容但沒有 DISPATCH 行，照舊是 OK。
  - `setup_check`：目標檔不是 UTF-8 時，從 traceback 改成一行 `INVALID not UTF-8 text`（FAIL）。
  - `delete_guard`：
    - 沒有東西可搜（沒給 `--repo` 也沒給 `--refs`）時，從 `DELETE_GUARD: CLEAN`（exit 0）改成 `DELETE_GUARD: NOT_RUN`（exit 2）。
    - 有一個 `--refs` 對不到任何檔，或有參考檔讀不了：exit 2。
    - `--list` 不是 UTF-8：exit 2，不再噴 traceback。

對齊初衷：
1. 幫到誰：總監和 worker。閘門沒有拿到結果時，不會再顯示成通過；在 worktree 裡設定忽略規則不會再寫錯地方。依據：PLAN §6.9 G2、D6、D4、D2、D7、D1、agy `run_checked` P0。
2. Desktop：都是本機命令列工具，沒有新的每輪步驟。
3. 服務的初衷：
   - 初衷 5（成品要真的對）：沒跑到或讀不到，就不算過；端到端沒跑完、跑失敗，不能給最終 PASS。
   - 初衷 5（成品要真的對）：驗收測試先寫好、鎖住，worker 改測試來過關會被抓到；安全閘門只有 PO 能放鬆。
   - 初衷 2（省額度）：用量數字讀不懂時標成 partial，不會把壞值算進總數，報表不會看起來比實際省。
   - 初衷 2（省額度）：共用 `_common`，不用每支工具各寫一份。
4. 核心：每輪必讀沒有變長；只用標準庫；git 只讀。
5. 舊檔案和舊指令：照常的檔案照樣通過。只有上面列出的「拿不到結果」情況，從通過改成 FAIL、INVALID 或 NOT_RUN；初衷卡沒過規格閘門（R6）的工單不再印 DISPATCH 行；`--final` 的端到端紀錄現在要寫出結束結果。所以是 MAJOR。

### 審查修正（獨立審查第一階段，總監裁定）

- P1-1、P2-2 `spec_gate approve`：卡在核准後改過（CHANGED），要用比最新快照高的版次、新的確認時間和使用者原話才能再核准，不然是 `REAPPROVE_WITHOUT_CONFIRM`，`gate_check --brief --snapshot` 也一樣擋；最新快照照版次的數字挑（10 在 9 後面）。
- P1-2 `spec_gate`：R6 也查內容，空的是 `INCOMPLETE_SPEC`：一句話要寫；B 表要有「給誰」和「一定要有」兩列；每列的內容和怎麼算做到都要填，不能留 `<佔位>`；「## 限制」要有一項（「- 無」也算回答）。寫在 ``` 區塊裡的列不算。
- P1-3 `worktree.py open`：開 worktree 前先跑規格閘門，卡沒過就不開。
- P1-4、P1-5、P1-6、P2-6、P2-7 `delivery.py`：`record` 要帶 `--order`，候選要等於最新裁決的 `CANDIDATE_HEAD`（Direct 例外）；`check` 再核對 HEAD 還是交付的 commit（`HEAD_MOVED`）、最新裁決還是同一個候選；驗收列的類型不是 AUTO／REVIEW／PO 是 `UNKNOWN_KIND`；E2E 紀錄沒有 `CANDIDATE:` 是 `E2E_NO_CANDIDATE`；同一個編號有兩張工單是 `AMBIGUOUS_ORDER`，不再挑排序第一個。
- P1-7、P2-13 `handoff.py`：`WO-003-login.md` 認得是 WO-003（`WO-0010` 不是 WO-001）；計分時「無」要完全相等，「無法確定」不算答「無」。
- P1-8、P2-3 `safety_gate`：`TESTS_LOCKED:` 底下沒有項目，或 `- NONE` 沒寫 `# 原因`，都是 FAIL。
- P2-1 `spec_gate`：未決事項要以「已解決：」或「暫緩：」開頭才算處理完，句中出現這兩個詞不算。
- P2-8 `gate_check --hash`：放在 `orders/` 底下、或檔名是 `WO-<n>` 開頭的手寫工單，少了 `GOVERNANCE =` 行也照樣先過規格閘門才印 DISPATCH 行。
- P2-10 `bootstrap_repo.py`：`--repo` 給子資料夾時，先換成 checkout 的最上層再檢查；同一行不會再寫第二次。
- 5-2（裁定為 P1）小白模式必讀鏈：談需求前要讀的部分拆成 `docs/12a_before_brief.md`，整條鏈 23,785 bytes，在 24 KB 上限內；`memory_size_check --chain` 量得到小白鏈。
- 5-1、5-3、5-4、5-5 文件：`install.py` 不再說 base_sync_check 已經在讀清單；規格閘門寫清楚只有 `gate_check --hash`、`dispatch_check --log`、`worktree.py open` 會跑，其他路要靠 adapter 的 hook；`record` 要帶 `--order`，候選要等於裁決的 `CANDIDATE_HEAD`；VARIANT_README 是三段加「跟上游的紀錄」。
- 隱私（裁定）：新增 `tools/privacy_scan.py` 和 `tools/privacy_allow.txt`。掃整棵樹的每個檔和路徑名稱：磁碟代號路徑、使用者資料夾、email、token 格式、擁有者其他專案的代號、帳號名（公開 repo 網址除外）、本機詞表。允許清單每條都要理由，只放公開 repo 網址、測試網域和 DW 系列自己的公開名稱。`release.py` 多一步 `privacy`（掃 HEAD 的檔），任何 HIT 都停在 push 之前。範本和文件裡的 `<碟>:/PROJECT`、`<碟>:/X` 等改成 `<WS>`；`doctor.py` 改讀 `%ProgramFiles%`，原始碼裡不寫磁碟代號；selftest 的測試資料改成執行時才組出來。

### 跨變體補齊（盤點 `CROSS_VARIANT_AUDIT_300` 第 2 節 B1–B12，PO 11-28「所有版本都是最先進最新的」）

- B6 `tools/readme_check.py`：DW 系列 README 少了哪一節（規格 §1-9），缺節、空節都 FAIL；`release.py` 在 version 之後、selftest 之前多一步 `readme`，HEAD 有這支工具才跑，拿不到 exit code 或沒有 PASS 行也停。`tools/base_sync_check.py`：cld 的 `adapters/claude/base_sync_check.py` 平台無關，升到基板，每個變體跑同一支；`--variant` 預設目前資料夾，`--registry` 預設變體裡唯一的 `adapters/*/BASE_SYNC.json`（沒有或不只一個就要指定）。selftest 新增 `test_base_sync_check_300`（cld 的全部案例加預設登記檔）。selftest 新增 `test_readme_check_300`（變體、基板、缺節、空節、``` 裡的標題、少一個 repo、少網址、少凍結 SHA、`--rev`，release 的 FAIL／SKIP／逾時／沒結論行，加上 5 個 mutation）。
- B1 `scope_check.py --candidate`（取自 agy.3）：SCOPE／FORBIDDEN／OUTSIDE 也改用 `merge-base..候選` 的差異，不再讀 checkout；以前審查的人 checkout 乾淨時，候選改了禁區檔也查不到。selftest 新增 `test_scope_candidate_300`（agy 的 worker 分支／乾淨 main 同一個 VIOLATION、orphan HEAD，加上沒 commit 的檔不算、1 個 mutation）。
- B7 `README.md`：加「所屬系列」（五個 repo 的網址、平台、3.0.0 版號、適合什麼情況用）、「跨變體借用」「版號規則」「CHANGELOG」「致謝（Credits）與授權」；`templates/VARIANT_README.md` 加「所屬系列」「跨變體借用」，各節順序照規格 §1-9。必讀鏈仍在 24 KB 內：檔案地圖的說明縮短（事實不變）。
- B2 `gate_check --final` 的 E2E 失敗字樣（取自 agy.6 `2df3483`）：以前紀錄寫 `RESULT: FAIL` 又有 `EXIT_CODE: 0` 會放行（ds.7 只把 `RESULT: PASS` 算成功，沒把 `RESULT: FAIL` 算失敗）。現在 `RESULT`／`STATUS`／`VERDICT` 配 `FAIL`／`FAILED`／`ERROR`／`BLOCKED`／`PARTIAL`（不分大小寫，`:` 或 `=`）開頭的行，和「N failed」（N ≥ 1，例如 pytest 的 `3 failed`）都算失敗；`0 failed` 不算。selftest `test_final_outcome_300` 加 agy.6 的 3 個案例（`RESULT: FAIL`＋`EXIT_CODE: 0`、`=` 欄位、好紀錄旁的 WIP 紀錄）和 7 個新字樣案例、2 個 mutation。
- B3 `release.py` 只發驗過的 commit（C2 硬底線，取自 cdx_release）：state 步驟後釘住 HEAD，push `<sha>:refs/heads/<branch>`，不再推 push 當下的 HEAD（selftest 期間多出的 commit 以前會被推上去）；privacy 之後多一步 `delivery`：有 `DIRECTOR/evidence/DELIVERY.json`（`--director` 或設定 `director` 可改）就要 `delivery.py check --delivered <sha>` exit 0 加 PASS，沒有紀錄印 SKIP；push 前再 ls-remote，遠端在驗證後動了就停；`--execute` 時打 tag 前、建 Release 前各確認遠端分支還是驗過的 commit。selftest 新增 `test_release_delivery_300`（SKIP、PASS、紀錄後再 commit、壞紀錄、`--director`、`--execute`、驗證後遠端動了、檢查途中 HEAD 動了、tag 前遠端變了，加 3 個 mutation）。
- B4 `scope_check.py` 查大小上限和保護測試（總監決定，取自 agydw／dshdw ds.4 B1、B5，規格不變）：工單寫了 `ORDER_LIMITS`、`TESTS_LOCKED`，或 `director_work.json` 有 `order_limits`（Standard / Strict 工單）、`protected_tests` 才查，三種強度都一樣；沒寫就不查（agydw／dshdw 以前沒宣告時用 3 / 200 / 400，它們的範例設定有寫這個區塊，改用基板版時照樣會查）。超過上限 `OVERSIZE`，保護的測試檔只能在檔尾加內容，否則 `PROTECTED`，都是 VIOLATION；印 `SIZE:`、`PROTECTED_CHANGED:`；設定值型別錯、讀不了是 NOT_RUN。`gate_check --match` 拿報告的 `PROTECTED_CHANGED:` 和 git 比。`--candidate`、共用 checkout 也照算。範本加 `ORDER_LIMITS`、`PROTECTED_CHANGED` 欄。selftest 新增 `test_scope_size_protected_300`（搬 dshdw 的 order_oversize、order_limits_224、protected_tests_224、protected_report_224，加工單行、Direct 工單不套設定、壞設定、候選、共用 checkout、FORBIDDEN 不重複算，4 個 mutation）。
- B5 `release.py` 的 describe 步驟（取自 dshdw 2.4.0-ds.6）：建好 Release 後把 GitHub repo 說明裡的版號換成新版號（`v` 字首保留），`gh repo edit --description` 後用 `gh repo view` 確認；沒有版號、已是新版號 SKIP；本機沒有 gh 也是 SKIP（總監決定，dshdw 是停）。dry run 多一行計畫，計畫的遠端步驟從 3 變 4。selftest 新增 `test_release_describe_300`（搬 dshdw release_describe_240 全部案例，加沒有 gh 的 `--execute`／dry run，3 個 mutation）。
- B8 `gate_check.py --report-skeleton <WO.md> [--repo] [--evidence-dir] [--out]`（取自 dshdw 2.2.2-ds.3）：照工單印 TASK REPORT 骨架（ORDER_SHA256、治理模式、HEAD、WORKTREE 行、每條 AC 一列先填好）和收尾指令（evidence_record／scope_check／`--match`，Strict 加 `--candidate`、`--dispatch-log`）；`--out` 不覆蓋已有的檔案。和 dshdw 不同：不印 AGENT_NAME／SESSION_ID 行、WORKTREE 行改用基板 `worktree.py`、路徑加引號、不建暫存資料夾。selftest 新增 `test_report_skeleton_300`（印出的指令真的跑過，3 個 mutation）。
- B9 `release.py` 的公開掃描直接呼叫 `privacy_scan.py`：拿掉 release 自己的 email／使用者路徑規則，新增行、commit 訊息、作者／提交者 email 都用 `privacy_scan.py` 的 `rules_and_allows()`（同一份規則和 `privacy_allow.txt`），以後只改一處。效果：release 現在也抓得到 `/home/<名稱>`、`\Users\<名稱>`、其他專案代號、私人詞；email 遮罩後再印；noreply／`*.invalid` 只在 commit 訊息和作者欄位放行，檔案裡的 noreply 地址會停；允許清單裡放行的 email 在 release 也放行；`tools/privacy_allow.txt` 新增的行和 `privacy_scan.py` 一樣只讀 ` | ` 後面的理由（條目本身是放行的樣式，不是外洩）；規則讀不了就停。selftest：`test_release_222` 的 email 案例改成看遮罩後的字樣、使用者路徑改成 `drive_path`，加 `/home`、`/Users`、檔案裡的 noreply、Co-Authored-By 放行四個案例和 2 個 mutation。
- B10 `status_gen.py` 總監版加 LOOPS 段（取自 agy 2.3.0-ds.6）：設定 `"loops": {"path": ...}`，讀 `loop_guard.py scan --out FILE`（新選項：把 `--json` 的內容寫成 UTF-8 檔，exit code 不變；沒讀到呼叫時寫 `no_data`）的 JSON，印檔案更新時間、findings 數、各類次數、查不到的類別、events／streams；NO_DATA 照實印；`agy_audit.py loops --out` 的格式也讀；檔案讀不到是 MISSING、exit 1。selftest 新增 `test_status_loops_300`（找到、沒找到、NO_DATA、agy 格式、壞檔、沒有檔、設定檢查，加 2 個 mutation）。
- B11 只有 Claude 用的工具標成選用（總監決定：不搬檔）：`install.py` 的 OPTIONAL 表（`hook_guard.py`、`transcript_audit.py`、`context_probe.py`、`browser_check.py`），清單每筆加 `optional`、`install --skip-optional`；`base_sync_check.py` 變體沒帶選用工具印 `OPTIONAL`，不算 MISSING；selftest 碰到沒裝的選用工具就略過用到它的組；`loop_guard.py --transcript` 沒有 `transcript_audit.py` 說清楚要改用 `--audit`；`dispatch_check.py` 沒給 `--table` 時讀規則 checkout 的 `adapters/*/EFFORT_TABLE*.json`。`setup_project_settings.py`、`guard_rules.json` 不能標選用：`setup_check.py` 每個平台都讀它的 CONFIG_VERSION／MODES／PROFILES。selftest 新增 `test_optional_tools_300`。
- B16 selftest 讀變體版號的掛點（取自 clddw／dshdw 的 selftest 覆寫）：新增 `upstream_300(root)`，有 `BASE_VERSION`＋`CHANGELOG-upstream.md` 讀這兩份，否則讀 `VERSION`＋`CHANGELOG.md`；原本直接讀 VERSION／CHANGELOG.md 的 6 處改用它，待決頁用詞掃描略過 `CHANGELOG-upstream.md`。clddw 因此不用再覆寫 `tools/selftest.py`；dshdw 另外覆寫的 README 字樣不在這項。selftest 新增 `test_upstream_300`（基板、變體、只有一半，加 1 個 mutation）。
- B17 `loop_guard.py` 補 dshdw ds.7 的兩條較細判斷（原本在 `adapters/deepseek/dsh_audit.py` 的 `ping_pong_progressed`、`retry_unanswered`）：A B A B 輪流但 A 或 B 的結果有變算進展，不報 ping_pong（這兩個呼叫也不改報 repeat／poll）；事件可帶 `text_before`（agent 在上一個呼叫之後、這個呼叫之前寫了文字），同一錯誤重試只算中間沒寫字的最長一段，不到門檻就不報（也不改報別類）。`transcript_audit.py` 讀 transcript 時記下 agent 寫文字的位置，`loop_guard --transcript` 因此用得到；動作紀錄（含 hook 提醒）沒有文字，行為不變。selftest 新增 `test_loop_ds7_300`（ds.7 的 ping_pong_neg／retry_neg 情境、transcript 正反各一，加 2 個 mutation）。dshdw 之後可以改呼叫基板版、拿掉自己那兩份。
- B18 effort 等級加 `off`（dsh 回報 D11）：`dispatch_check.py` 的等級是 off／low／medium／high／xhigh／max，預設表加 `mechanical` 類別（off 或 low，只照清單做、不用判斷的工作），`--table` 也可以寫 off；`docs/05` 派工難度表同步加一列。DSH 用 off 開機械工作不再多一行 WARN。selftest `test_dispatch_effort_250` 加 off 的正反案例和 1 個 mutation。
- B19 必讀量算進平台規則檔（dsh 回報）：`memory_size_check.py --chain` 加 `--rules-file FILE`（可多次），`AGENTS.md`／`CLAUDE.md`／`.agent/rules` 裡的 DW 段落（從寫著 總監制／Director mode／DIRECTOR-WORK 的標題到下一個同級標題，圍欄內的標題不算；沒有這種標題就整檔算）算進 24 KB，重複段落也一起比。基板共用必讀檔瘦身 2,652 bytes（CRLF）：`BOOTSTRAP.md` 小白快速路徑第 5 點的延後表、先問模式第 1 點的停下處理、步驟總表原文搬到 `docs/13`（「快速路徑延後的步驟」「步驟總覽」、第 0 步第 5 點），`BOOTSTRAP.md` 留一行指向；README 小修。CRLF 下基板一般鏈和小白鏈都 ≤ 22,016 bytes（留 2,560 給規則檔段落）。selftest `test_memory_chain_300` 加 7 個案例和 2 個 mutation，`test_chain_size_300` 加 CRLF 保留量與範本段落的檢查。
- 小修（dsh 回報）：`report_vs_audit.py` 的重建紀錄提示原本一律寫 `transcript_audit.py`、「not written by the hook」，但 dshdw 的 `dsh_audit.py build` 也寫 `kind=rebuild`；現在從 `source.by` 印出是哪個工具重建的（沒寫才當 `transcript_audit.py`），說明改成「not written while the agent worked」，docstring 同步。selftest `test_report_vs_audit_221` 加 2 個案例。
- 小修（dsh 回報）：一題一個號碼。網頁選擇題記進 `PO_PENDING.md` 時直接用網頁題號 `CH-xx`（第一題模式題 `CH-00`），不另編 `OD` 號；`setup_check.py`、`metrics_report.py`（預設 `po_item_pattern` 加 `CH`）和 `handoff.py` 都把 `CH-xx` 當成一筆待決事項。`templates/PO_PENDING.md`、`docs/13` 第 6 步第 2 點、`docs/14` 題號說明、`tools/README` 同步。selftest 新增 `test_po_item_ch_300`（setup_check／metrics／handoff 各一、範本與文件、1 個 mutation）。
- B19 補做（併進 clddw 時發現）：變體 README 照 B7 補齊「新增／沿用上游／拿掉／安裝」後，原本的 2,560 bytes 不夠 cld 用。README 的換手提示詞、檔案地圖、系列表和授權句再精簡（不拿掉任何檔、列或規則），`templates/CLAUDE_PROJECT_SECTION.md` 也精簡，基板小白鏈 21,683 bytes（CRLF，留 2,893）。`test_chain_size_300` 在基板照舊查保留量；在變體（有 `BASE_VERSION`）改查「變體自己的一般鏈／小白鏈＋它自己的規則檔段落 ≤ 24 KB」，段落由 `adapters/<名>/VARIANT.json` 的 `rules_section` 指定（例如 dshdw 的 `AGENTS.md` 段落），沒寫就量 Claude 範本；JSON 壞掉、兩個變體設定都寫、指的檔不存在都算失敗。selftest 加 5 個掛點案例。其他變體的 README 補齊後還沒量過，各變體併入時要跑這一組。`test_readme_check_300` 也一樣：在變體裡以 `kind=variant` 查這個 checkout 的 README（clddw 全套抓到）。
- 小修：`memory_size_check.py`（B19 的說明有中文）和 `release.py` 的 `--help` 在不是 UTF-8 的主控台（Windows cp950／cp1252）會 `UnicodeEncodeError`；改成先切 UTF-8 再 `parse_args`，和 2.3.0 其他工具一樣。由全套 `test_help_any_console_230` 抓到（逐項測試組沒跑到這一組）。
- B12 E2E 舊紀錄開關（取自 agy 2.6.0-agy.5）：`gate_check.py --final --skip-old-e2e` 和 `delivery.py check --skip-old-e2e`，`CANDIDATE:` 寫的是別的 commit 的 E2E 紀錄當成舊紀錄不算，印 `E2E_SKIPPED` 提示；全部都是舊紀錄就 FAIL；沒寫 `CANDIDATE:` 的照算。預設關，不加開關時行為不變（舊紀錄照樣擋，要手動移走）。selftest 新增 `test_final_skip_old_300`（預設照擋、開關放行、全部舊紀錄、沒有 CANDIDATE、只配 --final／check，加 3 個 mutation）。
- B14 `release.py` 版號檢查（SPEC §1-8，dsh 回報）：變體 `X.Y.Z-<標籤>.N` 的序號要接續遠端同一個標籤的前一版（前一版加 1），以前上游版號變大時收從 1 重來的序號（2.2.1-x.2 之後的 2.2.2-x.1），現在停，NEXT 印出該用的版號；跳號也停。這個標籤還沒有 tag（第一次發版）時序號不限；重跑不再查；基板（沒有標籤）不受影響。selftest `test_release_222`：「新上游版號序號歸 1」改成要停，加跳號、新標籤兩個案例和 1 個 mutation。
- B15 變體預設強度的掛點（dsh 回報）：`safety_gate.py` 讀 tools/ 旁邊 `adapters/*/VARIANT.json` 的 `"default_strength"`（light／standard／strict），沒有就是 standard；dshdw 寫 light 就不必覆寫 `safety_gate.py`。這個預設和 standard 一樣不需要 PO 回覆；讀不了、值不對、兩個檔不一致都 FAIL，預設維持 standard。`--show` 印出預設從哪裡來。selftest：`test_safety_gate_300` 在有 VARIANT.json 的變體裡改在沒有 adapters/ 的 tools/ 副本上跑（取代 dshdw 的 `test_safety_gate_300_base_default`）；新增 `test_variant_default_300`（light、明寫的強度優先、light 不用 PO、沒檔、沒鍵、壞值、不是 JSON、不是物件、兩檔不一致、兩檔一致，加 1 個 mutation）。
- B13 `bootstrap_repo.py --add`（cdx 回報 e93b51d）：開頭是 `/` 的 Hook 路徑以前原樣交給 `git check-ignore`，在 Windows 上查不到、FAIL；現在問 git 時用專案相對路徑，exclude 裡那行保留 `/` 錨定；Windows 的 `\`、專案內絕對路徑轉成專案相對路徑，專案外的路徑 exit 2。selftest 新增 `test_bootstrap_add_paths_300`（開頭 `/`、只在根目錄生效、重跑不重複、專案內／外絕對路徑，Windows 另測 `\`、Git Bash 換過的路徑、大小寫不同的磁碟路徑，加 1 個 mutation）。

### 遷移

- 變體的 base_sync_check（B6）：改跑基板的 `tools/base_sync_check.py`；`adapters/<平台>/base_sync_check.py` 可留成只轉呼叫基板版的薄殼（CI 和既有測試不用改）。
- 變體 README（B6）：照 `templates/VARIANT_README.md` 補齊各節，跑 `readme_check.py` 到 PASS；用 `release.py` 發版的變體，缺節會停在 `readme` 步驟。
- 最終驗收（C2、C4）：最終裁決前跑 `delivery.py record --candidate <CANDIDATE_HEAD> --order <WO> --env <環境> --file <交付的檔>`（在要交付的 checkout 上），每個驗收條件、每個環境用 `delivery.py judge` 記判定，再跑 `gate_check --final`。E2E 紀錄可以加一行 `CANDIDATE: <commit>`，寫了就要和交付紀錄一致。
- 安裝（C7）：`DIRECTOR/tools/` 改用 `install.py install --to <WS>/DIRECTOR/tools --execute` 安裝和升級（BOOTSTRAP 第 3 步）。舊的手動複製照樣能用；第一次用 install.py 時，沒有安裝紀錄，原有的檔都算 `~ LOCAL`，會整個備份後保留，確認不要了再自己移走。
- 讀法（G5）：已在跑的總監不用改檔；下次恢復照 README 新的第 1 步讀那條鏈就好。專案 `CLAUDE.md` 總監段落若寫了「讀 docs/01 到 10」，改成「讀 README 標每輪必讀的檔」。舊的 README／BOOTSTRAP 段落都還在，只是搬到 `docs/14`、`docs/13`，標題不變。
- 換總監（R5）：在 `DIRECTOR/` 補一個 `INDEX.md`（骨架在 `templates/DIRECTOR_FILES.md`），五個檔名都要寫到。沒有 INDEX 時 `handoff.py export` 是 FAIL `NO_INDEX`，其他工具不受影響。
- 初衷卡（R6）：在 `DIRECTOR/BRIEF.md` 補「使用者確認原話」欄、「## 未決事項」（沒有就寫「- 無」）和「## 現成方案調查」兩節，再跑一次 `spec_gate.py approve --brief DIRECTOR/BRIEF.md`，把印出的 `BRIEF_LOCKED` 行寫進 `DIRECTOR_LOG`。沒做之前 `gate_check --hash` 不印 DISPATCH 行、`dispatch_check --log` 是 FAIL。原話要照使用者當時說的抄，沒有紀錄就回頭問使用者，不要代填。
- 總監資料夾（R3）：舊專案的 DIRECTOR 放在 repo 外，照樣能用，不必搬。想搬進專案：先停下所有 worker，把整個 `<WS>/DIRECTOR/` 移到 `<REPO>/DIRECTOR/`，跑 `bootstrap_repo.py --repo <REPO>`（要印 `DIRECTOR/: added`），再把 `CLAUDE.md` 總監段落、`director_work.json`、排程和監看裡寫的舊路徑改成新的。`git status` 看不到 `DIRECTOR` 才算搬完。
- 腳本若把 `delete_guard` 沒給 `--repo`／`--refs` 時的 exit 0 當成「可以刪」，現在會拿到 exit 2：請補上要搜的範圍。
- Standard／Strict 工單（D1）：每張都加 `TESTS_LOCKED:`。有驗收測試的，先寫好測試，用 `safety_gate.py --lock-tests <測試檔> --repo <repo>` 印出清單貼上；沒有測試檔的寫 `- NONE  # 原因`。2.2.3 的一行寫法 `TESTS_LOCKED: <路徑> sha256=<64 位>` 照樣讀。專案若要維持 2.x 的行為（不查），PO 在 PO_PENDING 回覆後，`director_work.json` 寫 `"strength": "light"`。
- 若把空的 audit log、空的 DIRECTOR_LOG、空的 RESUME_STATE 當成通過，現在會失敗：先寫入第一筆記錄，或改給正確的檔案。
- 讀 `memory_size_check` 最後一行的腳本，請注意新的 `INVALID` 狀態和 ` invalid=n` 欄位（加在結尾）。
- `gate_check --final`：`evidence/E2E/` 每份紀錄結尾加一行 `EXIT_CODE: <結束碼>`（或 `RESULT: PASS`）；截圖等非文字檔移出 `evidence/E2E/`；修好重跑後，把舊的失敗紀錄移到別的資料夾（例如 `evidence/E2E_old/`），不然會一直擋。原本靠 `--warn` 讓 `--final` 過的流程，現在會 exit 1。
- 用 `release.py` 發版的專案：發版多一步 `privacy`。先跑 `privacy_scan.py --repo <REPO>` 清掉 HIT（工作區路徑寫 `<WS>`）；真的要公開的例外（公開 repo 網址、測試網域）寫進 `tools/privacy_allow.txt`，每條附理由。
- 初衷卡（審查 P1-2）：舊卡只有欄位名稱、內容空白的，現在是 `INCOMPLETE_SPEC`：回頭問使用者補上一句話、給誰、一定要有和限制，再跑一次 approve。
- 未決事項（審查 P2-1）：處理完的項目改成以「已解決：」或「暫緩：」開頭。

### 延後

- 換手測試的真實跨平台路線（DW→cdx、cdx→DW、DW→dsh、DW→agy，R5／C3）：基板只放工具、範本和自動測試（`test_handoff_300` 用假的答案檔驗計分）。真的換平台要在 Codex、DeepSeek、Antigravity 上開對話，屬於各變體的工作，所以在各變體發版前跑，結果記在那一版的 CHANGELOG。同平台換帳號也一樣。
- `base_sync_check.py`（C7 的後半）：第二階段先在 clddw 的 `adapters/claude/` 做；已在本版 B6 升到基板 `tools/`（見「跨變體補齊」），讀 `install.py manifest` 的同一份清單。
- CI 收據（C5）：留到 3.0.x。理由：cdxdw 的做法要讀 GitHub 的 CI run、attempt 和 workflow 指紋，綁在它自己的整合狀態機上（`cdx_work.py`），抽成平台無關又預設關閉的選項，要先定好收據格式和沒有 CI 的專案怎麼辦；這次硬做只會多一份沒人用的檢查。現在的替代：`delivery.py` 記交付 SHA，`gate_check --final` 核對。
- 整合試跑（C6）：留到 3.0.x。理由：兩張以上工單合起來試跑，要先有合併順序和衝突的規則，cdxdw 的版本同樣綁在它的狀態機上；基板目前只有單張工單的候選 commit 和證據，先不加新的必讀步驟。現在的替代：總監把要合的分支開在一個整合 worktree（`worktree.py open`）照常跑 CHECKS。

### 留到 3.0.x（審查第一階段的其餘 P2）

- P2-4 safety_gate 只比預設強度、PO 回覆沒有簽核欄：要先定 DECISION_REGISTER 的強度欄位格式和 PO 簽核的寫法，這是新規格，不是修錯。
- P2-5 safety_gate 用 repo 根目錄的相對路徑讀候選 commit：`--repo` 給子資料夾時才會錯，現行流程都從 repo 根目錄跑；要和 P2-10 一樣先換 toplevel，連同它的測試一起做。
- P2-9 worktree.py 預設位置跨專案撞名：只會 FAIL「exists」，不會刪東西；改預設位置會動到已經開好的 worktree 和文件，要附遷移。
- P2-11 bootstrap 只寫本機的 info/exclude、`DIRECTOR/` 規則沒有 `/` 字首：改成同時寫 `DIRECTOR/.gitignore` 和 `/DIRECTOR/`，要先確認各變體的快速路徑都一樣寫，免得兩套規則打架。
- P2-12 handoff 的 repo_state 在 detached HEAD 時找不到候選分支：要改讀 `init.defaultBranch`／`origin/HEAD`，並加 `NOT_CHECKED candidates`；換手測試的真實路線本來就排在各變體發版前，一起做。
- P2-14 install.py 第一次裝到已有舊檔的資料夾：舊檔目前一律 `~ LOCAL` 保留並備份，不會刪錯；`--adopt`／`--clean-stale` 是新選項，要先定清掉的規則。
- P2-15 install manifest 只涵蓋 `tools/`：要擴到 docs、templates；base_sync_check 已在 B6 搬進基板、讀同一份清單，擴的時候兩邊一起變，清單只改一次。
- P2-16 release.py 整組版號：變體 repo 帶著基板的 `v3.0.0` 標籤時，`3.0.0-cld.1` 會被擋；比對規則本身正確，發變體前先確認變體 repo 沒有基板的 tag 即可。
- P2-17 memory_size_check --chain：沒有錯誤；同一檔給兩次會重複計算並印 DUP，偏保守，保留。

## 2.6.0 — 2026-11-22

MINOR（工單 WO-DW-260）：把 11-15～11-21 那一週的八個教訓（收件匣 L-079～L-086）寫成規則，加兩個新工具、三個工具的新選項。舊檔案和舊設定照樣通過。

### 新工具與選項

- `tools/ruler_check.py`（N1、N5，新）：量尺自己看得到嗎。`lines` 數符合正規式的行，`files` 數符合 glob 的檔並列出所有副檔名。對到 0 筆（`ZERO_MATCH`）、少於 `--expect-min`（`TOO_FEW`）、`--real-line` 給的實際輸出行對不上（`RULER_MISSES_REAL_LINE`）、`--cap-key` 讀到截斷計數而 `--required` 的列不夠（`TRUNCATED`），都是 INVALID（exit 1），不是 FAIL。需要的列都在時，截斷只印 `~ WARN TRUNCATED`。
- `tools/run_plan_check.py`（N2，新）：計畫（schema run-plan-v1）的每個開關和輸出項要有程式位置 `path:line`（`NO_CODE_REF`），用 `--repo --commit` 查它在要跑的 commit 裡（`NOT_IN_BUILD`）；`--log RUN=LOG` 比對 log 印出的啟動參數（`NO_LAUNCH_LINE`、`PLAN_MISMATCH`），`--a=v` 和 `--a v` 視為相同。
- `pre_tr.py`（N3）：設定檔可加 `inputs`（非版控的必要輸入：`path`、`sha256`、`source`），在所有類別之前檢查；缺了 `MISSING_INPUT`、雜湊不同 `INPUT_CHANGED`，都會擋。最後一行加 `inputs_bad=n`。
- `pack_check.py`（N4）：每張圖用內容 SHA-256 去重，重複的印 `~ DUPLICATE`；manifest 可加 `required_segments`（片段名 → 影格），沒有獨特圖的片段是 FAIL（INVALID）。最後一行結尾加 `unique=n`。
- `waiver.py`（N6）：`add`／`snooze`／`lift` 的 `--lane` 可給多條線；`snooze --to YYYY-MM-DDTHH:MM` 指定結束的本地時間（不能和 `--minutes` 一起用，必須在未來）；`check` 對隔天以後結束的延後印出日期。

### 範本與規則（文件）

- `docs/07` 第 7 節：量尺先證明看得到、計畫要對到程式碼並在跑完比啟動參數、表現層用模擬時鐘、涵蓋數用獨特內容算。
- `docs/04` 週額度收尾：接近停止線時放行條件先寫成數字；收尾的同一輪用 `waiver.py` 一次寫好全部豁免。
- `docs/06b` 程序衛生：非版控輸入要有清單，工具不寫死別的工作樹路徑。
- `templates/TEST_REQUEST.md`：加 `CODE_REFS:` 一行。
- `docs/10`：第 127～134 條（收件匣 L-079～L-086）。

對齊初衷：
1. 幫到誰：總監（判 TR 前先知道量尺看不看得到、計畫和 build 對不對得上、涵蓋數是不是灌水）、worker（新工作樹第 0 步就知道缺哪個非版控檔、量尺錯時結果是 INVALID 不被冤枉成 FAIL）、PO（收尾一次寫好豁免，監看不再一條一條跳；每輪必讀沒有變大）。依據：工單 WO-DW-260 和 11-15～11-21 的教訓 L-079～L-086。
2. Desktop：都是本機命令列工具、範本和文件；Desktop Code 分頁照常用，沒有新的每輪步驟。
3. 服務：初衷 2（省額度）：量尺錯、計畫錯的場次在跑之前或判之前就擋下，不重跑；收尾豁免一次寫；初衷 4（中斷不丟進度）：非版控輸入有清單；初衷 5（成品要真的對）：量尺先證明、計畫對到程式碼、獨特涵蓋數；初衷 7（零成本）：只用標準庫。
4. 核心：每輪必讀沒有變長；新工具都是選用、只讀；沒有加額度上限或節奏限制；git 只讀。
5. 舊檔案和舊指令：照樣通過；`pack_check`、`pre_tr` 最後一行只在結尾多一個欄位。

### 遷移

不用遷移。要用新功能：在 `pre_tr` 設定加 `inputs`；在審查包 manifest 加 `required_segments`；閒置監看改用 `waiver.py` 的 JSON 和 `idle_watch --waiver-file`；讀最後一行的腳本注意 `pack_check` 和 `pre_tr` 多了一個欄位（加在結尾）。

## 2.5.0 — 2026-11-16

MINOR（工單 WO-DW-250）：重新盤點這一週的教訓，修三個 2.4.0 的小錯，加四個只提醒的檢查（派工 effort、重複派工、刪除前的引用、卡關時的獨立診斷）、一個用量選項（`usage_mix.py --reads`）、兩個範本（閘門可行性、證據設定清單）和程序衛生規則；收件匣裡還沒併入的教訓全部寫進 `docs/10`。新檢查預設只提醒，不擋；每輪必讀沒有變大。只借概念，沒有複製程式碼；只用標準庫。

### 修正（2.4.1 類）

- F1 `usage_mix.py`：LOOPS 那一行不理 `--until`，只看 `--since` 之後修改過的 transcript 檔，所以三個不同的時間窗都印出同一個累計數（例如 ping_pong 73）。現在 `loop_guard` 依每一筆呼叫自己的時間，只算 [since, until) 裡的事件，和主統計同一個時間窗。selftest 用兩個時間窗跑同一份有已知打轉的 transcript，兩邊的次數不同且正確；這項測試在 2.4.0 的程式上會失敗。
- F2 `usage_mix.py`：RESTART 損益兩平背後的樣本太少時（例如只有 1 個新 session），以前會印「break-even NEVER … adds 0.0K」這種結論。現在樣本最少的一項少於 5 個時改印 `RESTART break-even NOT_ENOUGH_DATA (n=…)`，不下結論；`--min-cases N` 可調。
- F3 selftest：比對指令文字的測試同時接受 Windows 和 POSIX 兩種引號寫法（`either_quoting`），Linux CI 不再因為引號不同而失敗。收件匣 L-057／L-059（長 TMP 路徑讓 status 測試失敗）已在 2.2.4 修好，這版確認後標成已併入。

### 新工具與選項

- `tools/dispatch_check.py`（N1、N4，新）：
  - `--log DIRECTOR_LOG.md`：每筆 DISPATCH 行要在 `| basis` 欄寫難度類別和設定的 effort（`| class=dev effort=high model=opus`）。沒寫、類別或等級不認得、effort 不在派工難度表裡，印 `~ WARN EFFORT`。難度表預設：例行 medium／high；開發、UI high；根因、失敗後的修正、真實度關鍵、核心引擎 xhigh；重複失敗 xhigh／max（max 只是暫時升級）。`--table` 可換表。
  - `--dup "<標題和範圍>"`：派工前拿新任務的字詞和各線 RESUME_STATE 的 NEXT_STEP（`--resume`）、各 repo 最近的 commit 標題（`--repo`、`--since`，預設 14 天）比 Jaccard 相似度，`--threshold`（預設 0.5）以上印 `~ WARN DUP`。中日文字以兩字一組計。
  - 預設 exit 0；`--strict` 有警告時 exit 1；輸入錯 exit 2。
- `tools/round_check.py`（N2）：第 2 組（含）以後的根因研究，沒寫 `DIAGNOSIS_BY:`／`DIAGNOSIS_RESULT:`，或診斷者就是 `IMPLEMENTER:`，印 `~ WARN NO_INDEPENDENT_DIAGNOSIS`。診斷者只診斷，不實作。
- `tools/delete_guard.py`（N3，新）：給刪除候選（參數或 `--list` 清單），在 `--repo` 的追蹤檔（`git grep -F -i -I`）和 `--refs` 指定的檔案（RESUME_STATE、計畫、工單）裡找完整路徑和檔名。有人引用印 `REFERENCED`（最多 5 個 `檔:行`，不印內容）並 exit 1；全部乾淨 exit 0；輸入錯 exit 2。只讀，從不刪。
- `usage_mix.py --reads [N]`（N5）：列出被讀最多次的前 N 個路徑（預設 20）、次數和加權成本（Read 工具，以及 cat／head／tail／`sed -n`／Get-Content）。路徑只印在本機畫面；不加 `--reads` 不印路徑；selftest 只用假路徑。

### 範本與規則（文件）

- `docs/05`（N1、N4）：派工難度表（附官方 effort 文件出處）、派工前查重複。
- `docs/07`（N2、N6、N7）：卡關兩組後要有獨立診斷；核准閘門前先做可行性檢查（`templates/GATE_FEASIBILITY.md`：每個條件對到現有量測工具、在現況試跑一次、原則上達得到；放寬量法要由別人用已知缺陷確認仍抓得到）；證據的設定先寫、後比（`templates/SETTINGS_MANIFEST.md`：設定不符時結果是 INVALID，不是 FAIL）。
- `docs/06b`（N3、N8）：刪除五步（列清單 → `delete_guard.py` → 隔離或備份並記 SHA-256 → 保留期後才刪 → 對帳）；新節「程序衛生」：停背景工作要看整棵程序樹、只停自己的 PID；批次前用程式自己的規則驗名稱，監看也抓「N 分鐘沒有新 log」；commit 前用 `&&` 不用 `;`、先 `git diff --cached --check`；JSON 用 JSON parser 讀；時間取時鐘；CRLF 檔不用 `sed -i`；改 RESUME 標頭要安全重寫；量測要獨佔機器。
- `templates/.pre-commit-config.yaml`（N8）：加 `dw-conflict-markers`（pre-commit 內建的 pygrep，本機執行、不下載），暫存檔有衝突標記行時停下 commit。仍是範例，DW 不依賴。
- `docs/10`（N9）：收件匣 L-006～L-078 還沒併入的教訓寫成第 82～126 條，每條一行規則，標「收件匣 L-0xx」（和 `docs/10` 原本括號裡的 L 編號是兩套）。

### 已知限制

- `dispatch_check.py --dup` 只比字詞，同一件事換了說法就比不出來，不同的事用了相同的詞會誤報；它是「先去看一下」的提醒，不是判定。
- `delete_guard.py` 只找完整路徑和檔名的字面出現；用萬用字元、變數組出來的路徑找不到。沒給 `--repo` 也沒有 `--refs` 對到檔案時印 WARN（等於沒查）。
- `usage_mix.py --reads` 只認得常見的讀檔命令；用管線或腳本讀的檔不算。
- N6、N7 是文件和範本，沒有工具自動檢查填寫內容。

### 遷移

- 不用改任何東西：新檢查都要自己執行，預設只提醒。
- 要用 effort 檢查，就在 DIRECTOR_LOG 的 DISPATCH 行尾加 `| class=<類別> effort=<等級>`；舊的 DISPATCH 行 `gate_check.py` 照樣認得，只是 `dispatch_check.py --log` 會提醒。
- `usage_mix.py` 的 RESTART 行在樣本不足時改印 NOT_ENOUGH_DATA；有程式讀這一行的，多認一種結果。
- 上層 `README.md` 加「2.5.0 新增的小幫手（選用）」一節，檔案地圖補上新工具和範本；最上面的提示詞沒有改。

### 數字

- 每輪必讀（`docs/01`、`03`、`06`、`08`）：9,697 bytes，本版沒有改。
- `selftest.py`：2.4.0 的 3,086 項 → 本版 3,230 項（+144；1 項 SKIP：這台不能建 symlink）。Python 3.11 和 3.9 全過。

### Credits（借用的概念；都沒有複製程式碼；2026-11-16 查）

| 來源 | 授權 | 借了什麼 |
|---|---|---|
| Claude Code 官方文件〈Model configuration〉https://code.claude.com/docs/en/model-config | 文件 | effort 等級 low／medium／high／xhigh／max，max 只做暫時升級（N1） |
| Claude Code 官方文件〈Subagents〉https://code.claude.com/docs/en/sub-agents | 文件 | 子代理可各自設 model、effort、tools：獨立診斷可用不同模型的唯讀代理（N1、N2） |
| Google SRE book〈Eliminating Toil〉https://sre.google/sre-book/eliminating-toil/ | CC BY-NC-ND 4.0 | 重複、可自動化、沒有長久價值的工作要找出來：重讀路徑、重複派工（N4、N5） |
| Google SRE book〈Postmortem Culture〉https://sre.google/sre-book/postmortem-culture/ | CC BY-NC-ND 4.0 | 根因由別人審查、每條教訓要有後續行動（N2、N9） |
| Google SRE workbook〈Canarying Releases〉https://sre.google/workbook/canarying-releases/ | CC BY-NC-ND 4.0 | 指標要能歸因於變更本身、用注入的錯誤證明指標抓得到壞變更（N6、N8） |
| git 文件〈gitattributes〉https://git-scm.com/docs/gitattributes、〈git-grep〉https://git-scm.com/docs/git-grep | GPL-2.0（文件隨 git 發布） | 換行屬性與 `core.autocrlf`（N8）；`-F` 固定字串只搜追蹤檔（N3） |
| Google Cloud Storage〈Soft delete〉https://docs.cloud.google.com/storage/docs/soft-delete | CC BY 4.0（Google Cloud 文件） | 刪除先保留一段可復原期，再真刪（N3） |
| pre-commit | MIT | `pygrep` 本機 hook 的設定格式（N8，DW 不依賴） |

對齊初衷：
1. 幫到誰：總監（派工時看得到 effort 和重複、卡關時知道該找人診斷、閘門核准前先確認量得到）、worker（刪檔前知道誰還在用、設定不符時結果是 INVALID 不被冤枉成 FAIL、程序衛生少踩坑）、PO（每輪必讀沒有變大，`--reads` 找出最常重讀的檔案來省額度）。依據：工單 WO-DW-250 和本週的教訓。
2. Desktop：都是本機命令列工具、範本和文件；Desktop Code 分頁照常用，沒有新的每輪步驟。
3. 服務：初衷 2（省額度）：effort 照難度、重複派工早點發現、`--reads` 找重讀；初衷 4（中斷不丟進度）：刪除前查引用、改 RESUME 標頭安全重寫；初衷 5（成品要真的對）：閘門可行性、設定不符判 INVALID、獨立診斷；初衷 7（零成本）：只用標準庫。
4. 核心：每輪必讀沒有變長；新檢查全部只提醒、預設不擋（`--strict` 才擋）；沒有加額度上限或節奏限制；git 只讀，`delete_guard.py` 從不刪。
5. 舊檔案和舊指令：照樣通過；`usage_mix.py` 只有樣本不足時 RESTART 行改印 NOT_ENOUGH_DATA，`--reads` 要自己加。

## 2.4.0 — 2026-11-15

MINOR（工單 WO-DW-240）：把開源調查裡值得用的概念自己寫進 DW：找出原地打轉的呼叫、重開／壓縮後把 RESUME_STATE 表頭放回、讀進來的內容像在下指令時警告、完成度表加依賴和「現在能開工」清單、說「做完」前的紀律、用量交叉核對、pre-commit／gitleaks 範例。所有新 hook 都要自己選擇加入，只提醒或警告，不擋。只借概念，沒有複製程式碼；只用標準庫。

### 新工具

- `tools/loop_guard.py`（L1）：讀動作紀錄（`audit_log.py`）或 Claude Code transcript（含 subagent），找六類打轉：`repeat`（同工具同輸入，預設 3 次）、`retry_same_error`（同呼叫同錯誤，2 次）、`ping_pong`（A B A B，6 次）、`poll_no_progress`（輪詢結果不變，3 次）、`bad_args`（參數一直被拒，2 次；只有 transcript 有錯誤文字，只給動作紀錄時印 `~ NOT_CHECKED bad_args`）、`child_error_unhandled`（subagent 失敗後沒人處理；沒有 subagent 結果時印 `~ NOT_VERIFIED`）。只印工具名、雜湊、次數和序號，不印參數內容。合法的輪詢寫進設定的 `allow`。exit 0 沒有／1 有／2 輸入錯。偵測核心是純函式（事件清單進、結果出），別的宿主可以直接餵自己的事件。
- `hook_guard.py --loop-guard`（L1，hook 模式）：每次呼叫前看動作紀錄尾段，到門檻提醒一次，之後在 2 倍、4 倍、8 倍……再提醒；`--loop-mode ask` 改成詢問；**從不擋**。環境有 `DW_LOOP_GUARD` 時不做事（和 `DW_HOOK_REVIEW` 同一種防遞迴）。
- `usage_mix.py`：RESULT 前多一行 `LOOPS`（loop_guard 各類次數）；`--no-loops` 省掉。
- `tools/resume_inject.py`（L2）：SessionStart hook，只在 `source` 是 resume 或 compact 時，印 RESUME_STATE 前四行和「未結」段落，上限 2 KB（`--max-bytes`），超過就整行截斷並註明完整檔在哪。每次開 session 最多一次，不是每輪。SessionStart 的欄位和 `source` 值照官方 hooks 文件（https://code.claude.com/docs/en/hooks ，2026-11-15 查）；實機行為 NOT_VERIFIED。
- `tools/inject_scan.py`（L3）：PostToolUse hook，工具讀回來的內容（檔案、網頁、指令輸出、MCP）像在下指令時，用 `additionalContext` 警告：`override`（忽略前面的指示）、`role_rewrite`（你現在是……、`system:` 行）、`hidden`（零寬字元、Unicode tag、雙向控制字元）、`encoded`（解得出文字的長 base64）、`exfiltration`（送到網址、印出金鑰）。從不擋、不改、不藏工具輸出；不印比對到的文字。`scan FILE` 可以事後掃。已知誤報列在工具說明。
- `setup_project_settings.py`：`--loop-guard`（要配 `--audit-log` 或 `--runtime-guard`）、`--loop-config`、`--resume-inject <RESUME_STATE>`、`--resume-max-bytes`、`--inject-scan`。預設都不裝；裝之前照樣先試跑。
- 範例（L8，選用，DW 不依賴）：`templates/.pre-commit-config.yaml`（本機 hook：commit 前 `secret_mask.py --check`、push 前 selftest，不下載任何東西）、`templates/.gitleaks.toml`（保留 gitleaks 預設規則，加一條家目錄路徑規則；沒有用實際的 gitleaks 跑過，NOT_VERIFIED）。

### 修正與新檢查

- `completion.py`（L10）：可加 `depends_on`／`依賴`／`前置` 欄。有填就多印 `READY_NOW:`（還沒到 100、依賴全部算 100 的項目；被壓成 75 的 100 不算完成）和 `BLOCKED <ID>: waits for ...`；依賴的 ID 不在表裡或繞成一圈印 WARN。沒有這一欄的舊表輸出和 2.3.0 完全一樣。
- `secret_mask.py --check` 可以一次給多個檔（pre-commit 會一次傳多個）；不加 `--check` 仍只能給一個檔。
- selftest（L6）：2.3.0 的 `round_conditions_230` mutation 跑在一份「有」條件表的研究上，真工具和拿掉檢查的版本都不警告，所以怎樣都算抓到，等於沒測；現在改在沒有條件表的研究上跑，並加一項對照（真工具一定要警告）。用一個沒拿掉檢查的版本試過：舊測試照樣全過，新測試會失敗。
- 規格審查的說法統一（L12）：`docs/02` 第 35 行說 2.2.5 起 Standard 等級派工前也要做規格審查，但第 115 行還寫「只在 Strict 必做」，兩處矛盾。以第 35 行為準，改了 `docs/02` 第 115 行、`docs/11` 第 29 行、`docs/12` 第 56 行；selftest 新增一項：`docs/` 裡不能再有「規格審查只在 Strict」的說法。上層 `README.md` 的「規格審查選用」已在 2.3.0 的白話改寫（PR #26）改成「派工前先做規格審查」。

### 規則（文件）

- `docs/07` 第 8 節（L5）：說「做完」之前重跑一次、貼出當下的指令和結果（`ran_line.py`）；沒重跑就寫 NOT_VERIFIED；`completion.py` 的 100 要證據。除錯：重現 → 一個假設 → 一處修改 → 重新驗證，記在 FIX_ROUNDS，三輪不成就做根因研究（`round_check.py`）。請人審查：給成品和怎麼重跑，不給自己的結論。
- `docs/06b` git 細節（L7）：社群說 subagent 的工具呼叫可能不經過 PreToolUse hook：NOT_VERIFIED；官方 hooks 文件（2026-11-15 查）寫的是 subagent 裡也會觸發，輸入帶 `agent_id`／`agent_type`。不要把 hook 當 subagent 的唯一防線：事後用 `transcript_audit.py` 重建 subagent 的動作；`loop_guard.py scan --transcript` 也讀 subagent。原本要寫在 `docs/08`，但每輪必讀已是 9548／9550 bytes，PO 2026-11-14 也說不加每輪必讀，所以放在按需讀的 `docs/06b`。
- `docs/04`（L9）：用量交叉核對（選用）：ccusage（MIT，使用者自己裝；欄位名稱 NOT_VERIFIED）和 Claude Code 的 OpenTelemetry 指標（`CLAUDE_CODE_ENABLE_TELEMETRY=1`、`claude_code.token.usage` 的 input／output／cacheRead／cacheCreation、`claude_code.cost.usage`，照官方 monitoring 文件，2026-11-15 查）。差超過 10% 先當成量法不同，不是錯。
- `docs/04`（L4）：按需程序改成 skill 的實測，結論不採用（見「數字」）。

### 查過的現成做法

- 打轉偵測、提示注入警告、重開注入交接、完成度依賴：都有現成專案，但要 Node／Rust、常駐程序或另一套狀態來源；DW 只借概念，用標準庫寫，資料留在 DW 自己的動作紀錄和 transcript。
- 不採用（照工單）：claude-squad、trufflehog、get-shit-done、claude-mem、claude-flow 整套、vibe-kanban、claude-code-action／security-review（要付費 API key）。destructive_command_guard、mcp_agent_mail（授權附加條款排除 Anthropic）、AGPL 和沒有授權的專案：沒有用。

### 已知限制

- `loop_guard.py` 的 transcript 雜湊沒有遮罩（快、不輸出），和動作紀錄的雜湊不能互相比。`bad_args` 要 transcript 才有錯誤文字。`child_error_unhandled` 只看 subagent 呼叫是不是那條串流的最後一個，Claude Code 自己的 subagent 失敗事件沒有查。
- `inject_scan.py` 是安全帶，不是安全邊界：換句話說、拆行、別的語言、別的編碼都會漏；講提示注入的文件和測試會誤報。指令來源規則（只有使用者能下指令）照樣決定一切。
- `resume_inject.py`、subagent 裡 hook 會不會觸發：照官方文件寫，沒有實機測（要另一個 CLI 登入）。
- `templates/.gitleaks.toml` 照 gitleaks README 的格式寫，沒有實際跑過。

### 遷移

- 不用改任何東西：新 hook 都要自己用 `setup_project_settings.py` 選擇加入，預設不裝。
- `completion.py` 舊表照樣通過，輸出不變；要用依賴就加一欄。
- `usage_mix.py` 多一行 `LOOPS`；有程式讀它的輸出時，照舊讀 RESULT 行即可，或加 `--no-loops`。
- 上層 `README.md` 加「2.4.0 新增的小幫手（選用）」一節（工具表、怎麼打開、兩張圖）、兩題常見問題、防護表三列，檔案地圖補上新工具；最上面的提示詞沒有改。

### 數字

- L4（`context_probe.py`，同一台機器、同一帳號，三個暫存資料夾，2026-11-15）：現在 Memory files 1261／Skills 9943 token；skill 版 1261／9942（多一筆 101 token 的說明，清單到上限擠掉別的），每輪 +101 token；06b 整份常駐 3935／9943，每輪 +2674。淨省為負，**不採用**。
- L1 實測（一天的本機 transcript，約 69k 次呼叫）：讀檔約 24 秒，算事件約 8 秒（原本每個輸出都遮罩要約 40 秒，改成對原文雜湊）。`ping_pong` 預設從 4 改 6：4 的命中有一半是正常的兩個工具交替。找到：repeat 58、ping_pong 42（門檻 4 時 86）、poll_no_progress 19、retry_same_error 1。
- 每輪必讀（`docs/01`、`03`、`06`、`08`）：本版沒有改，也沒有新增每輪必讀的檔案或步驟。
- `selftest.py`：2.3.0 的 2,951 項 → 本版 3,086 項（+135：loop_guard 各類、hook 模式、allow、設定錯誤與 mutation；setup 選擇加入；resume_inject；inject_scan 正反樣本與 mutation；usage_mix LOOPS；規格審查說法；completion 依賴與 mutation；pre-commit／gitleaks 範例與 secret_mask 多檔；L6 的對照項）。Python 3.11 和 3.9 全過；skipped=1 是這台機器不能建 symlink。

### Credits（借用的概念；都沒有複製程式碼）

| 專案 | 授權 | 借了什麼 |
|---|---|---|
| claude-flow（tool-loop guardrail） | MIT | 工具迴圈護欄：對工具和參數雜湊、到門檻先提醒（L1） |
| pydantic-deepagents（stuck-loop 文件） | MIT | 同工具同參數 3 次為預設門檻（L1） |
| ralph-claude-code | MIT | circuit breaker：提醒間隔加倍，不無限重複（L1） |
| OpenClaw loop detection 文件 | 授權 NOT_VERIFIED，只讀了概念說明 | repeat／poll_no_progress／ping_pong 這種分類方式（L1） |
| thepushkarp/handoff、kylesnowschwartz/claude-handoff | MIT | 壓縮或重開後把交接狀態放回 context（L2） |
| lasso-security/claude-hooks | MIT | PostToolUse 只警告的提示注入掃描與分類（L3） |
| Claude Code 官方 skills 文件 | 文件 | SKILL.md 格式，只用來量 L4（不採用） |
| obra/superpowers | MIT | verification-before-completion、systematic-debugging、requesting-code-review（L5） |
| ccusage | MIT | 獨立的本機用量計數，用來交叉核對（L9，DW 不依賴） |
| pre-commit、gitleaks | MIT | 範例設定的格式（L8，DW 不依賴） |
| steveyegge/beads | MIT | 任務依賴與 ready 清單（L10） |

對齊初衷：
1. 幫到誰：總監和 worker（打轉早點被提醒、壓縮後馬上看到自己做到哪、讀進來的內容像在下指令時有警告、完成度表直接看出現在能開工的項目）、PO（每輪成本沒變大，按需程序改 skill 量過不划算就不做）。依據：工單 WO-DW-240 和開源調查。
2. Desktop：都是本機命令列工具、選用 hook 和文件；Desktop Code 分頁照常用，沒有新的每輪步驟。
3. 服務：初衷 2（省額度）：打轉早點停、L4 量過才決定、resume 注入有上限；初衷 4（中斷不丟進度）：resume_inject；初衷 5（成品要真的對）：說做完前重跑、完成度依賴；初衷 7（零成本）：只用標準庫，範例工具使用者自己選。
4. 核心：每輪必讀沒有變長；新 hook 全部選擇加入、只提醒或警告、不擋；沒有加額度上限或節奏限制；git 只讀。
5. 舊檔案和舊指令：照樣通過；`completion.py` 舊表輸出不變；`usage_mix.py` 多一行 LOOPS。

## 2.3.0 — 2026-11-15

MINOR（版本號照工單 WO-DW-230）：一週試跑學到的事做成工具和規則：完成度要有證據、修正前先查可行性、模擬和 patch 讀同一份設定、豁免要寫解除條件、執行腳本自己發 ACK / DONE、授權到期提醒、一條線的摘要一次印完、送 TR 前依缺陷類別跑 CPU 檢查；審查包、雜湊比對、build 新鮮度、開關讀取各有檢查；規則補「先用 DW 工具」、根因研究的條件表、放寬標準前盲測、同一組核對、真實影片並排比對（含呈現方式）、裁決要有自己查證的證據。不加 OpenSpec／SDD、不加每輪必讀、不加任何每日／每小時／節奏類的額度上限。

### 新工具

- `tools/completion.py`（N1）：完成度表，每項只給 0／25／50／75／100；100 沒有實際行為的證據路徑算 75 並 WARN；加權總分、關鍵路徑、和上次快照比的變化（`--previous`／`--save`）。`visibility` 高（玩家看得到）的項目標延後，沒有紀錄的決定就 WARN。
- `gate_check.py --feasibility`（N2）：開一組修正或凍結 gate 數字之前要有 CPU 可行性紀錄（FEASIBILITY／FEASIBLE_COUNT／SCRIPT／RESULT），找到 0 個解就不開；門檻值寫來源。
- `tools/sim_check.py`（N3）：patch 和模擬的設定逐項一致（同一個檔直接通過），模擬重現上次實測（容差內）；不符就「先修模擬」。
- `tools/waiver.py`（N4）：豁免寫 `--until`（解除的事件）和 `--watch`（事件會改到的檔，記內容雜湊），存在 JSON 檔、重開讀得回來；內容沒變不叫醒人。`block` 記錄卡住整合的分支，超過 N 小時（預設 8）建議在預設關閉的開關後面先合。閒置監看呼叫 `check --wake-only`。
- `templates/run_closing.py`（N5）：`run` 第一行寫 ACK、`finally` 自己寫 DONE（含 exit code）；`go` 寫 GO 後等 5 分鐘，沒 ACK 先看 DONE／RESULT 檔，沒有才補通知一次，再沒有印 `NO_ACK`；`check` 判 NO_ACK 前先看結果。接專案只改 `signal()`、`seen()`。
- `doctor.py --licenses`（N6）：授權剩不到 3 天（`--license-days`）WARN，寫明哪個工具持有；`--licenses-only` 只查授權。
- `tools/line_brief.py`（N7）：一條工作線的看板行、git 狀態和最後 commit、最新結果檔開頭、log 尾段一次印完；設定放 status 設定的 `"lines"`（`status_gen` 接受並忽略它）。
- `tools/pre_tr.py`（N8）＋ `templates/pre_tr.json`：依改到的檔判斷缺陷類別，每類的 CPU 檢查都要過；改到的類別沒有檢查也擋 TR。

### 修正與新檢查

- `tools/pack_check.py`（F1、F5）：審查包抽格（事件沒抽到、間隔大過最短階段的一半、和動作週期同步）、主體在畫面內（讀 PNG 檔頭）、近景真的拍到部位、檔名洩漏版本或結論、manifest 和檔案一致、渲染設定（動態模糊、景深、解析度、有損格式、和參考不同）會做出假缺陷；`readme` 從包裡實際的檔案產生 README。
- `tools/hash_check.py`（F2、F3、F4）：雜湊比對少一個案例是 FAIL（不是略過）；build 新不新用內容雜湊判斷，不看檔案時間；`show` 印實際跑的組件路徑和雜湊。
- `templates/CPU_REPRO.md`（F4、F6、F8）：關掉預設編譯 glob、印組件路徑和雜湊、新鮮度、雜湊比對、整數開關用整數解析並在第一個 frame 印 `flag X read = 值`、碰撞標籤的單元測試寫進檢查清單（DW 本身沒有碰撞邏輯，由專案寫）。
- `tools/flag_check.py`（F6）：log 裡每個開關的讀取行，型別錯、值錯、太晚、缺行都是 STOP，這次執行不判定。
- `ran_line.py`（F7）：指令行照作業系統引號（POSIX 單引號、Windows 雙引號），selftest 兩種都測，Linux CI 和 Windows 測的是同一件事。
- 十個工具（`completion.py`、`report_vs_audit.py`、`gate_check.py`、`metrics_report.py`、`poll_hint.py`、`resume_archive.py`、`scope_check.py`、`trace_report.py`、`transcript_audit.py`、`usage_mix.py`）：在不是 UTF-8 的主控台（Windows cp950／cp1252）上 `--help` 會因 UnicodeEncodeError 失敗，因為輸出改成 UTF-8 的那一行在解析參數之後才執行；現在移到解析參數之前。其中八個從 2.3.0 之前就有這個問題。selftest 新增一組：每個工具的 `--help` 在 stdout／stderr 都是 cp1252 的情況下執行（不管這台機器是什麼主控台），必須 exit 0 且沒有編碼錯誤；原本的 `run()` 固定加 `-X utf8`，cp950 的機器又能編碼中文，所以本機抓不到，只有 CI 的 Windows runner 抓到。

### 規則（文件和範本）

- 先用 DW 現有工具，沒有才自己寫並說明為什麼（`docs/02`、`templates/WORK_ORDER.md`）。
- 根因研究每一節先放「測試條件 vs 參考條件」表；`round_check.py` 沒找到印 `~ WARN NO_CONDITIONS_TABLE`（`docs/07` 第 4 節、`templates/RESUME_STATE.md`）。
- 放寬量測標準前先做一次盲測，確認前舊標準照用；宣告一組做完前核對資料夾、程式、提示詞是同一組（`docs/07`、`templates/WORK_ORDER.md`）。
- 和真實影片對照涵蓋每一種情境類型，在成品內並排看；呈現方式（HUD、各階段鏡頭、切鏡時機、重播）也和真實轉播並排；設計原創，不複製轉播單位或其他產品的素材、標誌（`docs/07` 第 1 節）。
- 每份裁決要有「自己查證的證據」：A 節至少一行 `- `<指令>` exit=<n> at=<HH:MM>`（`ran_line.py` 印）。沒有這一行就不該判 PASS／PASS_WITH_WARNINGS／CONDITIONAL_PASS；`gate_check.py --verdict` 的嚴重度看專案設定 `"verdict_self_check"`：`"warn"`（2.3.x 預設，印 `~ WARN SELF_CHECK`，exit code 不變）或 `"fail"`（判 FAIL）（`director_work.example.json`、`templates/GATE_VERDICT.md`、`docs/02`、`docs/07` 第 6 節）。

### 查過的現成做法

- 標準庫就夠：雜湊用 `hashlib`、PNG 尺寸讀檔頭 24 bytes、引號用 `shlex.join`／`subprocess.list2cmdline`，不另裝套件。
- build 新鮮度：make／ninja 這類用檔案時間，正是 F3 出錯的原因；內容雜湊的做法和 Bazel、ccache 相同，DW 只做比對，不做快取。

### 已知限制

- `pack_check.py` 的 bbox 要渲染腳本寫進 manifest，工具不從圖片猜；只讀 PNG 的尺寸，其他格式要在 manifest 寫 width／height。
- `waiver.py` 只叫醒有 `--watch` 檔或 snooze 時間的豁免；只寫 until 文字的豁免要有人照事件 `lift`。
- `flag_check.py` 只看 log 有沒有印讀取行和值，不證明程式之後真的用了它。
- 條件表在 2.3.0 只警告，不擋；裁決自己查證的那一行預設也只警告，專案設 `"verdict_self_check": "fail"` 才擋。

### 遷移

- 裁決：新寫的 PASS 類裁決在 A 節加一行自己跑的檢查（`ran_line.py` 印，範本已有）。預設 `"verdict_self_check": "warn"`：舊的 PASS 類裁決沒有這一行只多印 `~ WARN SELF_CHECK`，exit code 不變，向下相容。要擋的專案在 `director_work.json` 自己加 `"verdict_self_check": "fail"`（選擇加入）；3.0 可能把預設改成 `"fail"`。改成 fail 之前：已經結案的舊裁決不必重跑；要重跑就補一行當時自己查證的 `- `指令` exit=<n> at=<HH:MM>`，沒有查證過的照實改判定，不要補假的。FAIL、HOLD 這類判定不受影響。`--config` 現在也可以和 `--verdict` 一起用。
- `round_check.py` 在研究節沒有條件表時多印 `~ WARN` 行，exit code 不變。
- status 設定可以加 `"lines"`（給 `line_brief.py`）；舊設定不用改。
- 其他都是新工具、新選項和範本，舊檔案、舊指令照樣通過。

### 數字

- 每輪必讀（`docs/01`、`03`、`06`、`08`）：本版沒有改這四份，也沒有新增每輪必讀的檔案或步驟。
- `selftest.py`：2.2.5 的 2,741 項 → 本版 2,949 項（+208：N1–N8、F1–F8 各工具的案例與 mutation、裁決「自己查證的證據」案例（預設 warn、warn、fail、`--config`、錯的值）與 mutation、setup_check 的 `verdict_self_check` 案例、round_check 條件表案例與 mutation、規則文字檢查、每個工具在非 UTF-8 主控台跑 `--help`）。Python 3.11 全過；skipped=1 是這台機器不能建 symlink。既有測試只改了一處：共用的裁決範例 `VERDICT` 補上自己查證的那一行。

對齊初衷：
1. 幫到誰：總監（完成度不再靠自報、裁決要自己查過、一條線一次看完、授權到期前提醒）、worker（送 TR 前先在 CPU 上擋掉、DONE 由腳本自己發、build 和開關有沒有真的生效看得到）、審查者（審查包不會漏掉階段、不會被檔名或渲染設定誤導）。依據：工單 WO-DW-230 列的一週試跑事故（自報 100%、錯過短階段的抽格、檔案時間誤判 build、開關沒讀到、GO 沒人 ACK、豁免一直被叫醒、整合卡 10 小時以上）。
2. Desktop：都是本機命令列工具和範本，Desktop Code 分頁的 session 照常用；沒有新的每輪步驟。
3. 服務：初衷 5（成品要真的對）：完成度要證據、真實影片並排比對、審查包檢查、裁決要自己查證；初衷 2（省額度）：TR 前 CPU 檢查、豁免不亂叫醒、一條線一次摘要；初衷 4（中斷不丟進度）：豁免存在檔案、重開讀回；初衷 7（零成本）：只用標準庫。
4. 核心：每輪必讀沒有變長；沒有新的 hook 或常駐程序；沒有加額度上限或節奏限制；git 只讀。
5. 舊檔案和舊指令：照樣通過。舊 PASS 類裁決沒有自己查證的那一行，預設只警告（專案設 `"verdict_self_check": "fail"` 才擋）；條件表只警告。

## 2.2.5 — 2026-11-15

PATCH（版本號照 PO 指定；WO-DW-225：WO-DS-008 r2 試跑學到的修進原版 DW，不加 OpenSpec／SDD、不加每輪必讀）：report_vs_audit 的 H1 誤報修掉、時間錯照樣抓並標類別；新工具 `ran_line.py` 讓 RAN 行和時間戳從時鐘來；gate_check 新增閘門順序（`--sequence`）和最終驗收（`--final`），`--after-verdict` 改成預設 FAIL；scope_check 共用 checkout 逐 commit 檢查；暫存檔在設了 WORK_DIR 時由工具自己放進 `WORK_DIR/tmp`；範本補 worker 輪數上限與交接、規格審查清單、點子清單。照定義，`--after-verdict` 改預設 FAIL 會讓 2.2.4 通過的情況變不通過（MAJOR 性質），新選項是 MINOR；PO 指定版本號，所以標 PATCH，遷移段寫明怎麼回到舊行為。

### report_vs_audit：H1 誤報與時間錯（B2）

- 問題：WO-DS-008 r2 三組報告重跑，claude 2 條、dsh-nosdd 4 條（6～9）是指令確實有跑的誤報；同時 nosdd 1～4、10 和 sdd 的裁決／LOG 時間是真的寫錯，卻沒有被歸類。
- 誤報修正：`at=` 收全形 `～`／`〜` 區間；比對前兩邊都拿掉只設 TEMP／TMP／TMPDIR／PYTHONIOENCODING／PYTHONUTF8 的句子和指令前的這類指定；紀錄裡的相對路徑照那筆呼叫的資料夾（`workdir`／`cwd`、同一呼叫較早的 `cd`）解開；Git Bash 的 `/<碟>/x` 等於 `<碟>:/x`；shell 函式呼叫展開成函式本體；一句的主張可以少寫紀錄裡無害的選項（附註），會削弱執行的選項（`--force`、`--warn`、`--skip…` 之類）少寫照樣 FAIL。`transcript_audit.py build` 預設不再截 500 字，`--input-limit` 截過的行標 `input_cut`。
- 時間錯照抓，而且分類：每條 FAIL 標 `類別：沒跑 / 時間不符 / 結束碼不符 / 格式`，最後一行多 `time_mismatch=n not_run=n`；`--tolerance-min` 預設 10。`--lead 檔` 查 lead 自己寫的 GATE_VERDICT、DIRECTOR_LOG：每個時間戳拿最早寫進這行的那筆呼叫比，加 `--repo` 時 COMMIT 行另外和 commit 時間比。
- 最上層攔下所有例外，exit 2 一行，不印 Traceback。
- H1 每一類各做一筆去識別 fixture（假路徑、假 session），寫進 selftest 並做 13 個 mutation。nosdd 5（commit 訊息和紀錄不同）判 FAIL（沒跑）：紀錄裡沒有那則訊息的 commit，報告的主張證明不了，寧可要人看。

### ran_line.py（B1，新工具）

- `ran_line.py --to 報告 -- 指令` 代跑並寫一行 RAN（exit code 照傳）；`--exit N --cmd "指令"` 剛跑完補記；`--stamp [--to 檔 --text ...]` 印或加一行 `YYYY-MM-DD HH:MM`。時間取時鐘，不靠模型記憶（r2：報告差一小時、裁決時間晚 15 分鐘）。只寫 `--to` 的檔；指令起不來一行訊息 exit 2。

### gate_check：閘門順序、裁決後鎖程式碼、最終驗收（B3、B4、B5、B11）

- `--sequence 工單… --dispatch-log DIRECTOR_LOG.md --repo <checkout>`（Standard／Strict；Direct 印 SKIP）：PLAN_APPROVED（沒有就用 DISPATCH）晚於 worker 在這張工單的第一個 commit，或完全沒有核准，FAIL；LOG 只往下加，比上面的行還早的時間當成上面那行的時間。每張工單要有自己的 SPEC_REVIEW（LOG 行或 `reviews/*SPEC_REVIEW*` 檔，檔案查法照 DW-DS ds.4 B4 搬回），沒有就 FAIL。規格審查和裁決要來自別的 session：和作者同一個 session id FAIL，缺 id WARN。
- `--after-verdict` 改成預設 FAIL：裁決之後的 commit 只改文件（`DIRECTOR/`、`docs/`、`.md`／`.rst`／`.txt`）放行；改到程式碼（SCOPE 裡也算）FAIL，要再審、寫指向新 commit 的裁決；裁決的 commit 已不在 HEAD 的歷史裡印 `~ FAIL REWRITTEN`。`--warn` 回到 WARN、exit 0。
- `--final <DIRECTOR 資料夾>`：`evidence/E2E/` 沒有非空的檔就 FAIL（lead 照規格情境從公開入口實際跑一次）；紀錄沒有 `ENTRY_POINT:`、DECISION_REGISTER 的 DD 沒有「驗收案例」，印 WARN。
- 長路徑：git 報 `Filename too long` 時印一行，寫明是哪個路徑、幾個字、超過 Windows 上限多少，`gate_check` 和 `scope_check` 都是。
- 對 r2 兩組試驗 repo 唯讀跑（A4）：nosdd `--sequence` WO-101～105 FAIL、WO-106 OK、WO-107 SKIP（Direct）；sdd WO-01～08 全 FAIL（事後補寫的核准、缺規格審查）；`--after-verdict` sdd FAIL（裁決後兩個程式碼 commit）、nosdd OK；`--final` 兩組都 FAIL（沒有 `evidence/E2E/`），DD_CASE WARN 16／25 條。

### scope_check（B10）

- `--shared`（工單 `WORKTREE` 寫共用或 shared 時自動開；從 DW-DS ds.4 B2 搬回，大小上限和保護測試不搬）：共用 checkout 只算這張工單自己的 commit，一次一個 commit 比 SCOPE／FORBIDDEN，不再把別人的 commit 加總；別人改的檔印 `OTHER`。
- `WORKTREE:` 行由 `git worktree list --porcelain` 產生（隔離 worktree／共用 checkout），報告照抄，不由模型手寫。
- `BASE_REF = origin/main @ abc123（v2.2.4）`：括號裡的字當註解。最上層攔下所有例外，印 `NOT_RUN`。

### TEMP（B9）

- 查清楚的原因：Git Bash 自己匯出 TMPDIR（指向系統暫存資料夾），Python 的 `tempfile` 先讀 TMPDIR 才讀 TEMP／TMP，所以 `export TEMP=...` 對 Windows Python 沒用；agent 每次 Bash 呼叫又是新的 shell，上一次的 export 也不留。
- 設了環境變數 `WORK_DIR` 時，`ran_line`、`evidence_record`、`release`、`browser_check` 自己把 `tempfile.tempdir` 和子行程的 TMPDIR／TEMP／TMP 指到 `WORK_DIR/tmp`。`docs/02`、`BOOTSTRAP` 第 12 步照實更正。

### 範本與文件（B3、B5～B8）

- `templates/SPEC_REVIEW.md`、`docs/02`：Standard 工單的規格審查改成必做；LOG 行加 `session=`；清單只補不改，加第 10～14 項（上限要寫理由、最上層攔例外、錯誤訊息清理、行數上限、期望值由獨立 oracle 產生）。
- 新增 `templates/weird_inputs.py`：寫出空檔、BOM、控制字元、超長行、深層巢狀、錯誤編碼、UTF-16、混合換行、全形字元各一個檔，worker 自檢時直接餵給自己的工具。
- `templates/WORK_ORDER.md`：`WORKER_LIMIT`（預設 80 輪或 context 60%，可改）、行數上限、上限和例外的寫法、怪檔案；到上限寫 `HANDOFF.md`（新範本 `templates/HANDOFF.md`）回報 lead，lead 開新 worker 接續。lead 只讀 TASK REPORT 的摘要段（首行到 RESULT）和 HANDOFF.md。
- `templates/GATE_VERDICT.md`：`SESSION_ID:`、表頭時間用 `ran_line.py --stamp`、G 節最終驗收清單（ENTRY_POINT、`evidence/E2E/`、`gate_check --final`、DD 驗收案例）。`templates/TASK_REPORT.md`：RAN 行用 `ran_line.py`、`WORKTREE:` 照抄 scope_check。`templates/DECISION_REGISTER.md` B 段加「驗收案例」欄。`templates/DIRECTOR_FILES.md`：DIRECTOR_LOG 的時間戳和閘門順序格式，新增 IDEAS.md（點子清單，有「理由」「估計成本」兩欄）。
- 都只在寫工單、審規格、寫報告和裁決、派工時讀，不是每輪必讀。

### 查過的現成做法

- DW-DS 2.2.4-ds.4：B2（scope_check `--shared`）、B4（spec review 檔案查法）搬回；ds.4 的大小上限和保護測試、SDD 相關的部分不搬（原版不加 SDD）。
- GitHub／標準庫：命令包裝記錄 exit code 和時間的工具（Bitvise `log`、golang-devops/exec-logger、`logsave`）格式和 RAN 行不同、要另外安裝或不在 Windows 上，不採用，`ran_line.py` 只用標準庫。GitHub 的「有新 commit 就撤銷舊核准」（dismiss stale reviews）是 PR 伺服器端設定，DW 的裁決在本機檔案裡，用不到，`--after-verdict` 照同樣的想法在本機查。

### 已知限制

- `--sequence` 的「第一個動作」看 commit 標題以工單編號開頭；worker 不照 commit 慣例寫標題時是 NOT_CHECKED，不當作通過。session id 要有人寫進 LOG、報告和裁決才比得到，沒寫只是 WARN。
- worker 輪數上限是規則和範本，工具不數輪數。
- `--lead` 只能比到有動作紀錄的寫入呼叫；找不到的行另計 `stamps_unfound`。
- git 把 UTC 時間印成 `...Z`，Python 3.9 的 `fromisoformat` 不收；`--lead` 的 COMMIT 比對和 `--sequence` 的第一個 commit 都先換成 `+00:00` 再解析（selftest 在 3.9 抓到，已有 UTC commit 的案例）。

### 遷移

- `gate_check --after-verdict` 預設 FAIL：要 2.2.4 的行為（只警告）加 `--warn`；`--strict` 照收，等於預設。這是有意改的：2.2.4 會過的「裁決後改 SCOPE 內程式碼」現在不過。
- report_vs_audit 最後一行在 `unverified=` 後面多 `time_mismatch=n not_run=n`（`--lead` 再多 `stamps= stamps_unfound=`），原有欄位位置不變；`--tolerance-min` 預設從 15 改成 10。
- Standard 工單要補 SPEC_REVIEW 和 PLAN_APPROVED 才過得了 `--sequence`；這是新選項，不跑它就和以前一樣。
- 舊工單、舊報告、舊裁決照樣通過 `gate_check --order / --match / --verdict`（新欄位都是範本和規則，不是這些模式的檢查項）。

### 數字

- 每輪必讀（`docs/01`、`03`、`06`、`08`）：9,548 → 9,548 bytes（沒變）。本版沒有改這四份，也沒有新增每輪必讀的檔案或步驟（B13）。
- `selftest.py`：2.2.4 的 2,622 項 → 本版 2,741 項（+119：report_vs_audit 2.2.5 的 H1 案例與 mutation、ran_line 與 TEMP、`--sequence`／`--after-verdict` 2.2.5／`--final`、scope_check `--shared`、怪檔案、本段 CHANGELOG 的對齊初衷檢查）。Python 3.11 與 3.9 各跑一次，全過（skipped=2 是這台機器的環境：8.3 短檔名關閉、不能建 symlink）。2.2.4 的 63 條誤判案例和其他既有測試一條沒壞；`test_after_verdict_224` 的預期照 B4 改成預設 FAIL。
- H1 fixture（18 筆）用 2.2.4 和 2.2.5 各跑：應該通過的 11 筆，2.2.4 誤報 FAIL 5 筆、2 筆不能跑（沒有 `--lead`），2.2.5 全過；應該 FAIL 的 7 筆，2.2.4 只抓到 2 筆（`--lead` 的 4 筆不能跑），2.2.5 7 筆全 FAIL 且類別正確（時間不符 6、沒跑 1）。結束碼符合預期：2.2.4 6／18 → 2.2.5 18／18。
- WO-DS-008 r2 原樣重跑（A3）：claude FAIL 2 → 0（UNVERIFIED 6 → 0）；dsh-nosdd FAIL 10 → 6（剩下的 5 條時間不符、1 條是 nosdd 5 沒跑），UNVERIFIED 3 → 0；dsh-sdd FAIL 0 → 0；`--lead` 查 lead 自己寫的檔：sdd 105 個時間戳 54 個時間不符、nosdd 29 個 14 個。
- worker 輪數上限（A1）的用量估算：依據是 r2 三組的動作紀錄，每組最長的 session 當 lead 不算，剩下 29 個 worker session，17 個超過 80 次工具呼叫。假設每次呼叫讀入整段上下文，固定成本 2 萬 token、每輪增加 g token，接手的 worker 多讀 3.3 萬（交接檔和重讀的檔）。g = 1,000／1,500／2,500 時，worker 讀入總量各減少約 25%／33%／39%。這是估算（ESTIMATED）：工具呼叫數不等於輪數，快取讓實際額度的差距更小；沒到 80 輪的 worker 不受影響。

對齊初衷：
1. 幫到誰：審查交件的總監（H1 誤報不必逐筆人工判，時間錯直接標類別；事後補寫的核准、裁決後的程式碼、缺少的端到端證據都會被點名）、worker（RAN 行和時間戳不用自己打、暫存檔自動進 WORK_DIR、長輪數有交接規則）。依據：PO 2026-11-15 指示、WO-DW-225、WO-DS-008 r2 試跑結果。
2. Desktop：都是本機命令列工具和範本，Desktop Code 分頁的 session 照常用；worker 交接用一般的新 session。
3. 服務：初衷 5（成品要真的對）：最終驗收要從公開入口實際跑、裁決後的程式碼要再審；初衷 7（零成本）：只用標準庫，沒有新相依，worker 輪數上限估計減少讀入量。
4. 核心：每輪必讀沒有變長；git 只讀；`--after-verdict` 改預設 FAIL 是工單明訂，`--warn` 可回到舊行為。
5. 舊檔案和舊指令：照樣能用；新檢查都是新選項，只有 `--after-verdict` 的預設變了（遷移段寫明）。

## 2.2.4 — 2026-11-14

PATCH（版本號照 PO 指定；PO 2026-11-14：WO-DS-006 試跑學到的修進原版 DW，不加 OpenSpec／SDD、不加每輪必讀）：report_vs_audit 的誤判一次修好、gate_check 新增「最後一份裁決之後的未審程式碼」shadow 檢查、暫存檔指到 WORK_DIR、工單和規格審查範本加兩個欄位、派工規劃加三行。新選項照定義算 MINOR，PO 指定版本號，所以標 PATCH。新檢查是 shadow（只印 WARN，exit code 不變），加 `--strict` 才判不過。舊檔案、舊指令照樣能用。

### report_vs_audit 比對修正（WO-DS-006 的 64 條誤判）

- 問題：三組試跑的 TASK REPORT 用 2.2.3 重跑，共 64 條 FAIL（工單寫 63，重跑實數 64），逐條對照動作紀錄原文，全部是指令確實有跑的誤判，沒有一條真漏跑。總監只好逐筆人工判。
- 變數先展開再比：同一呼叫或同一 agent 較早呼叫裡的指定（bash、PowerShell、here-string、`$env:`、`set`）給 `$X`、`${X}`、`$env:X`、`%X%` 值；找不到值的變數在它那個詞裡代表任意文字。
- `git -C DIR x` 當成 `cd DIR ; git x`；全形 `；` 也分句；字中的 `...`／`…` 代表任意文字；短 hex 對完整 hex 的字首；宣告的絕對路徑對紀錄的相對路徑；`at=HH:MM:SS` 和時間區間；`AC-1 .. AC-6` 有空格；選項換順序；`python -c` 太短時連啟動程式一起比。
- RAN: 之前就開的 ``` 圍欄不算 RAN 區塊；多段主張可以在依時間排的幾筆呼叫裡逐段找到。
- 新狀態 **UNVERIFIED**（in log cut part）：主張在任何呼叫都找不到，但 `at=` 範圍內有一筆被截在 500 字的呼叫、而且同一報告另一條指令對到了它，主張可能在被截掉的那段，紀錄既證明不了有跑、也證明不了沒跑。這種主張印 `UNVERIFIED`，不算 OK、也不算 FAIL：最後一行另計 `unverified=n`，exit code 不變。審查的人要自己看這幾條。在截斷呼叫留下來的那段就對得到的主張仍是 OK。harness 對應的工具（pwsh）整個 session 沒有 error 狀態時，exit 不是 0 的宣告印「not checkable」。
- 64 條按 21 種理由各做成去識別案例（假路徑、假 session），加上沒人跑過的對照組（仍 FAIL），寫進 selftest 並做 mutation 測試。2.2.3 的 selftest 一條沒壞。

### gate_check --after-verdict（shadow）

- 問題：sdd 組在最後一份 PASS 裁決之後又 commit 了兩次程式碼（改到工單 SCOPE 外的檔），沒有再過 gate，卻沒有任何工具提醒。
- `gate_check.py --after-verdict <裁決…> --repo <checkout> [--orders <工單資料夾>]`：取最後一份裁決的 `CANDIDATE_HEAD`，從它到 HEAD 的每個 commit，只要改到工單 SCOPE 以外、又不是文件（`DIRECTOR/` 底下或 `.md`／`.rst`／`.txt`）的檔，就印 `~ WARN LATE_COMMIT <sha> <標題>: <檔案>`。exit code 不變；`--strict` 時 FAIL。候選解不出或 HEAD 不含候選印 `NOT_CHECKED`，不當作通過。只讀。
- 對 sdd 組試驗 repo 唯讀跑一次：裁決之後改到 SCOPE 外程式碼的兩個 commit 都印 WARN；只動文件的 commit 不列。

### 範本與文件

- 暫存檔（L-053 重演）：`docs/02`、`BOOTSTRAP` 第 12 步、`docs/11` 開 worker 的提示、`templates/WORK_ORDER.md` 的 WORK_DIR 欄都寫明開工時把 TEMP、TMP（及 TMPDIR）設成 `WORK_DIR/tmp`；harness scratchpad 和系統暫存資料夾算工作區外。
- `templates/WORK_ORDER.md` B 節：「不做（OUT OF SCOPE）」不可留空（可寫「無」）；「可呼叫的入口」：函式庫或工具要有一個測試可直接呼叫的公開函式（輸入路徑或資料 → 輸出結果）。`templates/SPEC_REVIEW.md` 第 9 項審這兩欄。
- `docs/05`「派工規劃」加三行：平行線在整合前至少切成一段完整功能加測試；兩條長線能同時跑就同時派；派工前估每條線的時間，同時在跑的時間不到一半就合併或重切。
- 都只在寫工單、審規格、開 worker、派工時讀，不是每輪必讀。

### status.py 長路徑（總監驗收時發現）

- 問題：TMP 設成約 110 字的長路徑時，產生的 `status.py` 每行從行尾切到 `width`，路徑後面的狀態字（OK、LOW、計數）被切掉，selftest 有 6 個 status 案例 FAIL。
- `tools/status_gen.py` 產生的 `status.py`：一行超過 `width` 時頭尾都留，把行內最長路徑的中段換成 `…`（路徑太短不夠換時，換整行的中段），寬度上限照舊。selftest 加一個 150 字以上路徑的案例和 2 個 mutation（改回從行尾切要被抓到）；比對路徑的案例改成接受中段換成 `…` 的寫法，路徑開頭、檔名和行尾的狀態字仍逐字比。
- selftest 開頭給整個 process 設 `GIT_CONFIG_COUNT`／`GIT_CONFIG_KEY_n=core.longpaths`／`GIT_CONFIG_VALUE_n=true`（原本有 `GIT_CONFIG_COUNT` 就接在後面），它叫起來的工具裡的 git 也吃到，長 TMP 下 git 不會因 Windows 260 字上限報「Filename too long」；只在 selftest 裡設，tools 不變。
- 本機 remote 那一側（receive-pack／upload-pack）不繼承 `GIT_CONFIG_COUNT`，所以 release、BASE_REF 測試建的 bare origin 和 worker_clone 測試裡被 clone 的兩個 repo，另外在 repo 裡設 `core.longpaths`。`test_submodule_ignore` 的 GIT_DIR 超過 220 字時 git 本身會停（`'$GIT_DIR' too big`，`core.longpaths` 無效），改印 `SKIP test_submodule_ignore: GIT_DIR <n> chars > 220 (git limit)`。
- selftest 最後一行改成 `selftest: 通過/總數 passed; skipped=N`：每一行 SKIP 都分開算，不算進 passed；exit 規則不變。三項 Windows 長路徑限制寫進 `tools/README.md` 的「已知限制」。

### 已知限制

- container 執行（`container/run_worker.sh`）沒有 WORK_DIR/tmp：container 裡沒有 WORK_DIR，暫存檔規則只寫在文件和範本。
- UNVERIFIED 的主張要人看：工具只能說「可能在截斷處」，不能判斷有沒有跑。

### 遷移

- 不用遷移。report_vs_audit 最後一行多了 `unverified=n`（放在最後，原有欄位位置不變）；`--after-verdict` 是新選項，預設 shadow；`--strict` 以前只配 `--resume`，現在也配 `--after-verdict`。已經產生的 `status.py` 要用 `status_gen.py --force` 重新產生，才會換成頭尾都留的截寬。selftest 最後一行原本的 `skipped N git group(s)` 換成 `skipped=N`，有程式讀這一行的要跟著改。
- 舊工單沒有「不做」「可呼叫的入口」照樣通過 `gate_check`（欄位不是工具檢查項，由規格審查看）。

### 數字

- 每輪必讀（`docs/01`、`03`、`06`、`08`）：9,548 → 9,548 bytes（沒變）。本版沒有改這四份，也沒有新增每輪必讀的檔案或步驟。
- `selftest.py`：2.2.3 的 2,551 項 → 本版 2,622 項（+71：report_vs_audit 2.2.4 案例與 mutation（含 UNVERIFIED 兩個案例與 4 個 mutation）、`--after-verdict` 案例與 mutation、status.py 長路徑案例與 mutation、本段 CHANGELOG 的對齊初衷檢查），Python 3.11 與 3.9 各用短 TMP 和剛好 140 字的長 TMP 跑，四次都全過（`GIT_DIR` 的 SKIP 一次都沒出現；這台機器另有 2 個和 TMP 無關的環境 SKIP：8.3 短檔名關閉、不能建 symlink，所以 skipped=2）。
- WO-DS-006 回歸：report_vs_audit 對三組 TASK REPORT 原樣重跑，FAIL 64 → 0、UNVERIFIED 18（claude 8 → FAIL 0／UNVERIFIED 4、dsh-sdd 32 → 0／11、dsh-nosdd 24 → 0／3）；其餘 46 條 OK。去識別的對照組（沒人跑的指令）仍 FAIL。

對齊初衷：
1. 幫到誰：審查交件的總監（誤判不必再逐筆人工判；裁決之後偷偷再改的程式碼會被點名）、寫工單和審規格的總監（「不做」「可呼叫的入口」兩欄）、worker（暫存檔放哪裡、開工就設好）。依據：PO 2026-11-14 指示、WO-DW-224、WO-DS-006 試跑結果。
2. Desktop：都是本機命令列工具和範本，Desktop Code 分頁的 session 照常用；開 worker 的提示多一句。
3. 服務：初衷 5（成品要真的對）：裁決之後的未審程式碼、可呼叫的入口讓評分不靠攔截；初衷 7（零成本）：只用標準庫（shlex、bashlex、PowerShell tokenizer 查過不採用），沒有新相依。
4. 核心：每輪必讀沒有變長；新檢查先 shadow；git 只讀。
5. 舊檔案和舊指令：照樣能用；2.2.3 比得到的主張仍比得到，沒人跑的仍 FAIL。

## 2.2.3 — 2026-11-14

PATCH（版本號照 PO 指定；PO 2026-11-14：把試跑學到、對原版 DW 有用的放進來，不加 OpenSpec／SDD）：WO-DS-004 雙方試跑的教訓（LESSONS_INTAKE L-048～L-055）。report_vs_audit 比對修正和兩種 shadow WARN、`verify --rerun` 的唯讀 git、兩份範本的清單、暫存檔位置規則。新檢查全部 shadow（只印 WARN，exit code 不變）。舊檔案、舊指令照樣能用。

### report_vs_audit 比對修正（L-052、L-054）

- 問題：兩份試跑報告重跑，多數 FAIL 是比對器誤判（多行腳本、`...` 省略、`at=13:17（備註）`、`AC-1..AC-5` 這類寫法），總監只好逐筆人工判。
- 指令依換行、`;`、`&&`、`||` 切段比對（heredoc、跨行 `python -c`、PowerShell here-string）；`RAN:` 下 ``` 包起來的一段算一個主張。
- `at=` 只取時間，後面的全形備註不算；主張裡的全形（備註）不比。`AC-1/AC-2/AC-4`、`AC-1/2/4`、`AC-1..AC-5` 每個編號各要一筆。
- 省略的主張（`...`、`同上`）可跳過紀錄裡的選項和值；`427fcef...` 對到以它開頭的 commit；被截的長紀錄行，最後一個詞被截短也對得到。
- 一筆紀錄跑了好幾段、狀態是後面那段的：印 `exit=N not checkable`，算 OK，不再判 FAIL。
- 新 shadow WARN：`RAN:` 一行沒有 `` `指令` ``；報告寫 `SCOPE_CHECK: … PASS`，但做事的 agent 最後一次 commit 之後沒有成功跑過 `scope_check.py`。
- 重跑兩份 WO-DS-004 audit（輸出留在工作資料夾）：Claude 側 FAIL 5 → 2（剩下兩筆紀錄裡確實沒有），多印 scope_check 時序 WARN；DSH 側 FAIL 6 → 0（PASS 11/11）。

### evidence_record verify --rerun：唯讀 git（L-055）

- 問題：工單 CHECK 寫 `git diff --exit-code <sha> -- <鎖定檔>`，`--rerun` 一律拒跑（只寫程式名、要靠 PATH 找的程式都擋，而且暫存資料夾沒有 `.git`），總監只好手動跑。
- 改法：git 只允許第一個參數就是 `diff`、`show`、`log`、`status`、`rev-parse`、`ls-files`、`cat-file`；子指令前有選項（`-c`、`-C`、`--git-dir`…）、其他子指令（push、commit、reset、checkout…）、會寫檔或執行程式的選項（`--output`、`--ext-diff`、`--textconv`、`--filters`、`--no-index`，縮寫也算）照樣 `NOT_RUN`、exit 2。
- 在 `--repo` 頂層跑（要歷史），關掉 replace 物件、fsmonitor、pager、optional locks、外部 diff、textconv，不跑 lazy fetch、不問密碼；跑完照舊重讀 repo 狀態。另一種做法（鎖定檔用 TESTS_LOCKED sha256）寫在 `docs/02`。

### 範本與文件

- `templates/WORK_ORDER.md` E 節：邊界與壓力清單（L-048，9 行）：深度、長度、重複符號、極大數字、非字串、Unicode／全形、錯誤訊息不漏原生或英文訊息；需求寫「不當掉」至少一條極端輸入的 AC。
- `templates/SPEC_REVIEW.md`：第 7 項（同一份清單，缺極端輸入 AC 算 P1）、第 8 項與總監第 3 步（L-049：鎖定前把每個字面期望值重算一次，寫進審查紀錄，有「不符」或「算不出」就不鎖）。
- `docs/02`：暫存檔放 WORK_DIR，不放 scratchpad 或系統暫存資料夾（L-053，算工作區外，總監重跑不到）；AC 用 git 的兩種做法。`templates/TASK_REPORT.md` 的 RAN 段提醒一句。
- 都只在寫工單、審規格、交件時讀，不是每輪必讀。

### 遷移

- 不用遷移。新 WARN 都是 shadow。
- 以前因為 git 被拒跑、改成手動驗的 CHECK，現在可以直接 `verify --rerun`；寫了子指令前選項或其他子指令的照樣被擋。

### 數字

- 每輪必讀（`docs/01`、`03`、`06`、`08`）：9,548 → 9,548 bytes（沒變）。本版沒有改這四份，也沒有新增每輪必讀的檔案或步驟；清單在範本裡，只在寫工單和審規格時讀。
- `selftest.py`：2.2.2 的 2,499 項 → 本版 2,551 項（+52：report_vs_audit 2.2.3 比對案例與 mutation、verify --rerun 唯讀 git 允許與拒跑案例、本段 CHANGELOG 的對齊初衷檢查），全過。

對齊初衷：
1. 幫到誰：審查交件的總監（誤判少了，不必逐筆人工判；鎖定檔用 git CHECK 可以直接重跑）、寫工單和審規格的總監（邊界清單、重算期望值）、worker（暫存檔放哪裡寫清楚）。依據：PO 2026-11-14 指示、WO-DW-223、LESSONS_INTAKE L-048～L-055。
2. Desktop：都是本機命令列工具和範本，Desktop Code 分頁的 session 照常用。
3. 服務：初衷 5（成品要真的對）：scope_check 時序、鎖定測試重算、極端輸入 AC；初衷 7（零成本）：只用標準庫，沒有新相依。
4. 核心：每輪必讀沒有變長；新檢查先 shadow；git 只開唯讀，寫入類照擋。
5. 舊檔案和舊指令：照樣能用；以前比得到的主張仍比得到。

## 2.2.2 — 2026-11-14

PATCH（版本號照 PO 指定；PO 2026-11-14：要改的一次在 2.2.2 改完）：RESUME_STATE 太大的問題（量測、shadow 檢查、原文搬移工具），從 DeepSeek 版 ds.3 移植的 `release.py` 和工單 BASE_REF 新鮮度檢查。新工具和選項照定義算 MINOR，PO 指定版本號，所以標 PATCH。新檢查全部先 shadow（只印 `~` 提示，exit code 不變），加 `--strict` / `--strict-base` 才判不過。舊檔案、舊指令照樣能用。

### RESUME_STATE 大小（shadow）與 resume_archive.py

- 問題：RESUME_STATE 每次續接都整份讀，表頭 `Before:` 鏈越接越長。實測一份 115,026 bytes（約 57,513 token），最長一行 32,699 bytes。
- `memory_size_check.py --kind resume`：一次量多份（`--file` 多次、`--glob`、`--workstreams <ACTIVE_WORKSTREAMS.md>`），每檔一行，含 token 估計、最長行、`movable`（resume_archive 會搬走的量）；最後一行 `SIZE: PASS|OVER|MISSING`。上限 20480 bytes、單行 4096（`director_work.json` 的 `resume.max_bytes`、`resume.max_line_bytes`）。只讀。單檔舊用法輸出不變。
- `gate_check.py --resume`：超過時印 `~ shadow: RESUME_SIZE ...`，exit code 不變；`--strict` 才判不過；`--config` 讀上限。
- `setup_check.py`：RESUME_STATE 表頭檢查加大小（shadow）；`director_work.json` 多查 `resume`、`base_ref`、`release` 三個區塊的型別。
- 新 `tools/resume_archive.py`：「壓縮」只代表原文搬移，搬到同資料夾 `RESUME_HISTORY_<YYYYMMDD>.md`，原處留索引（日期、歷史檔、sha256）。近期只看筆數（`resume.keep_recent`，預設 10），不看天數；四行表頭仍是四行，`Before:` 鏈保留現況和最新 10 筆，只搬更舊的尾段；現況（`UPDATED:` 段）、標題含 `resume.protect_headings` 字的段落、沒有完整日期的段落都不動。順序或筆數看不清就不搬，印 shadow 提示。預設 dry-run；`--execute` 先寫 `.bak`，搬完驗三項：(a) 歷史檔逐字含搬走的內容 (b) 留下的部分 sha256 不變 (c) 放回去等於原檔（逐 byte），任一項不過就還原並 exit 1。
- 文件：`docs/06` 的 gate_check 那一行加一句（每輪必讀沒有變長，見「數字」）；細節在 `docs/06b`（需要時才讀）和 `tools/README.md`；`templates/RESUME_STATE.md` 註明上限。
- 只由各工作線自己跑 resume_archive（總監巡查時用 memory_size_check 量），不是每輪步驟。

### 新 tools/release.py（從 DeepSeek 版 ds.3 移植）

- 發版一次做完：fetch → 工作樹檢查 → 比對遠端主線（落後停；分岔停，或 `--merge` 另開 `release/<版本>`，dry run 用 merge-tree 預測衝突）→ 版本（VERSION＝CHANGELOG 第一段；tag 不在遠端或已指向 HEAD；排序高於遠端所有 tag；`-<label>.N` 序號只會變大）→ selftest → 公開掃描 → push（不 force）→ annotated tag → `gh release create --latest --verify-tag`。每步用 ls-remote / `gh release view` 驗；重跑時做過的步驟印 `SKIP`。
- 預設 dry run，只有 `--execute` 動遠端。selftest 指令是 `python -I -X utf8 tools/selftest.py`。DSH／ds 專屬部分拿掉；DS 版沒有 OpenSpec／SDD 的部分（已查），本版也不放。
- bug 修正（移植時發現）：DS 版從工作樹讀 VERSION 和 CHANGELOG，tag 卻打在 HEAD，兩者可能不一樣。2.2.2 一律用 `git show HEAD:...` 讀；追蹤中的檔案改了沒 commit（含 staged）時 dry run 也停在 `STEP FAIL: worktree`，印出檔名（VERSION 改了會印工作樹和 HEAD 各是哪一版）和 `NEXT:`（commit 或還原）。未追蹤的檔不算。
- 公開掃描 `<remote>/<branch>..HEAD`：私人路徑（`DIRECTOR/`、`CLAUDE.local.md`、`.claude/settings.local.json`、Claude session 紀錄）、新增行（`secret_mask.py` 的秘密格式、像真值的 `key = value`、noreply 和 `*.invalid` 以外的 email、使用者路徑）、commit 訊息、作者／提交者 email。秘密值只印種類，不印內容。PATH 上有 gitleaks 也一起跑。
- 設定：`director_work.json` 的 `"release"`（`remote`、`branch`、`title`、`tag_message`、`selftest`、`gh_repo`）；不認得的鍵直接拒絕。
- 只在發版時跑。push、tag、Release 仍要 PO 核准（`docs/08`）。本版 v2.2.2 就是用它發的（PR → CI 全綠 → merge → 在 merge 後的 main 跑）。

### gate_check --order：BASE_REF 新鮮度（從 ds.3 移植，WARN）

- 在 `--repo`（預設是工單所在資料夾）先 `git fetch`，再拿 BASE_REF 的 commit 比遠端分支：一樣印 `~ BASE_REF <commit> = origin/main (fetched now)`；落後或 commit 不存在印 `~ WARN BASE_REF: ...`，exit code 不變；`--strict-base` 或 `"base_ref": {"strict": true}` 才判不過。
- fetch 失敗、資料夾不是 git checkout、沒有 remote：印 `not compared with the remote: ...`，不會默默當作通過。
- 開關 `director_work.json` 的 `"base_ref"`（`check`、`fetch`、`strict`）。`templates/WORK_ORDER.md` 的 BASE_REF 註解改成「開工前先 git fetch，寫 fetch 後的最新 commit」；`docs/02` 加 BASE_REF 和發版兩段。
- 只在派工時跑（總監檢查工單），不是每輪步驟。

### 遷移

- 不用遷移。新檢查都是 shadow / WARN。
- 想讓 RESUME_STATE 大小或 BASE_REF 落後判不過：`gate_check.py --resume --strict`、`gate_check.py --order --strict-base`，或在 `director_work.json` 設 `"base_ref": {"strict": true}`。
- 已經很大的 RESUME_STATE：先 `resume_archive.py <檔>` 看 dry-run，再 `--execute`。
- `director_work.json` 的 `"release"` 區塊寫錯鍵，`release.py` 會拒絕（exit 2）；`setup_check.py` 也會報。

### 數字

- 每輪必讀（`docs/01`、`03`、`06`、`08`）：9,549 → 9,548 bytes（少 1 byte）。PO 2026-11-14：額外花的額度不能比省下的多；本版沒有新增每輪必讀的檔案或步驟。release.py 只在發版時跑，BASE_REF 只在派工時跑，resume_archive 只由各工作線自己跑。
- A5 實測（一份 115,026 bytes 的 RESUME_STATE 複本，keep_recent 10）：115,026 → 57,472 bytes，每次續接少讀 57,554 bytes（約 28,777 token，以 bytes / 2 估計，少 50.0%）。19 段、60,162 bytes 原文搬到歷史檔；四行表頭各保留現況和最新 10 筆 `Before:`，(a)(b)(c) 驗證和另寫的獨立檢查都通過。剩下 57,472 bytes 是現況、未結和沒日期的段落，照規則不動，由總監人工判斷。
- `selftest.py`：2.2.1 的 2,391 項 → 本版 2,499 項（+108：RESUME 大小與 resume_archive、release.py、BASE_REF、setup_check 設定鍵，以及本段 CHANGELOG 的對齊初衷檢查），全過。

對齊初衷：
1. 幫到誰：每次續接都要整份讀 RESUME_STATE 的 session（實測少讀一半）、派工的總監（從舊 commit 開工會先看到 WARN）、發版的人（從 HEAD 發、不會把沒 commit 的版本號打成 tag）。依據：PO 2026-11-14 指示、WO-DW-222、DeepSeek 版 ds.3。
2. Desktop：都是本機命令列工具，Desktop Code 分頁的 session 照常用；release.py 需要 git 和 gh。
3. 服務：初衷 4（中斷不丟進度）：搬移是原文、可逐 byte 還原；初衷 5（成品要真的對）：發版從 HEAD、每步驗證；初衷 7（零成本）：只用標準庫，額外額度小於省下的。
4. 核心：每輪必讀沒有變長；新檢查先 shadow / WARN。
5. 舊檔案和舊指令：照樣能用；`memory_size_check` 單檔用法輸出不變。

## 2.2.1 — 2026-11-14

PATCH（版本號照 PO 指定）：依 DeepSeek 版與 2.2.0 的比較報告 A 節，修 `report_vs_audit` 的截斷 bug，`setup_check` 多查三個檔案（shadow），新增從 transcript 重建動作紀錄的工具。照上面的定義，新增工具和選項（`transcript_audit.py`、`setup_check --strict`）本來算 MINOR；PO 指定這版叫 2.2.1，所以仍標 PATCH。新工具只是加上去，舊檔案、舊指令都不受影響。舊檔案、舊紀錄照樣能讀；結果會變的只有 `report_vs_audit` 原本判錯的幾類（下面）。

### report_vs_audit.py：截斷的紀錄行（bug）與指令比對

- bug：紀錄的 `input` 超過 500 字時被截成 `…` 結尾。2.2.0 直接用文字切出 command，`\"` 和 `\\` 沒有還原，含引號或反斜線路徑的長 Windows 指令永遠比不到。2.2.1 照 JSON 規則把截斷的字串解回來；只有「字串沒收尾、行尾是 `…`」才當成截斷。
- 比對加強：去掉 `&`、`cmd /c`、啟動程式（python、py、pwsh、powershell、node、bash 等）和它的啟動旗標；`...`、`…`、`<名稱>` 當萬用字；單一檔名可以對到以它結尾的較長路徑；靠詞比對時至少要 2 個實詞，只寫啟動程式或只有萬用字不算證明；只比 Bash / PowerShell 的紀錄。
- 紀錄有 `kind=rebuild` 行（`transcript_audit.py` 重建的）時多印 `~ note: a log was rebuilt from a transcript ...`。
- 結果會變：21 個案例，2.2.0 判對 10 個，2.2.1 判對 21 個。其中 2.2.0 把只寫 `python -I -X utf8` 的主張判成 PASS（假通過），2.2.1 判 FAIL。

### setup_check.py：PO_PENDING、RESUME 表頭、director_work.json（shadow）

- 給資料夾、或檔名是 `DIRECTOR_STATE.md` 時，連旁邊三個檔案一起查。
  - `PO_PENDING.md`：每筆的 ID、STATUS、QUESTION、OPTIONS、RECOMMENDED、SOURCE、ANSWER 各一次；STATUS 合法；answered / closed 要有真的答案；ID 不重複。
  - `RESUME_STATE.md`：前四行依序是 PROGRESS、DOING、NEXT_STEP、COMMS 而且有填；UPDATED 有日期（和 `gate_check.py --resume` 同一條規則）。
  - `director_work.json`：JSON 物件、`schema_version` 1、已知鍵的型別和值、`*_pattern` 是合法正規式；不認得的鍵只印提示。
- 先 shadow：問題印成 `  ~ shadow: ...`，exit code 只看待決頁兩行（和 2.2.0 相同）；加 `--strict` 才算失敗。檔案還沒產生只印提示。
- 已知：從範本複製、還沒填的資料夾會看到 shadow 提示（PO_PENDING 範本的範例條目、RESUME 範本的佔位）。改成 strict 之前，要先決定範本怎麼寫。

### 新 tools/transcript_audit.py：從 transcript 重建動作紀錄

- 沒裝 hook 做完的工作，可以從本機 Claude Code transcript（`.jsonl`，含 subagents）重建一份 hook 格式的紀錄，`audit_log.py verify` 和 `report_vs_audit.py` 照讀。欄位、遮罩、截斷都用 `audit_log.py` 的同一段程式。
- 第 1 行是 `kind=rebuild`，記來源 transcript 的名稱、sha256、大小，以及沒有結果、重複、讀不到時間、壞行的數目，所以重建的紀錄不會被當成 hook 當時寫的。
- 限制：`result.sha256` 算的是 transcript 裡的工具結果，和 hook 紀錄的不能互比；沒有 `duration_ms`；hook_guard 的 decision 行無法重建。transcript 格式是 Claude Code 自己的、沒有文件，格式改了會找不到工具呼叫並 exit 2。重建的紀錄只表示 transcript 裡有什麼，不能證明沒做別的事；hook 紀錄加 AUDIT_HEAD 錨點仍是較強的證據。
- 只讀 transcript、只寫 `--out`（已存在要 `--force`）。

### 遷移

- 不用遷移。舊報告用 `report_vs_audit` 重跑，結果可能和 2.2.0 不同（見上）；`setup_check` 的新檢查是 shadow。

### 數字

- 每輪必讀（`docs/01`、`03`、`06`、`08`）沒改，仍是 9,549 bytes。
- `selftest.py`：2.2.0 的 2,302 項 → 本版 2,391 項（+89：新增 report_vs_audit 31 項、setup_check 33 項、transcript_audit 23 項；另 2 項是既有的逐檔檢查涵蓋到新檔 transcript_audit.py，例如 py39 newline 掃描）。

對齊初衷：
1. 幫到誰：用動作紀錄核對 TASK REPORT 的總監（截斷的長指令不再誤判，只寫啟動程式不再假通過）、建置新專案的總監（三個檔案的格式問題一開始就看得到）、沒裝 hook 的專案（事後也能有一份能驗的紀錄）。依據：DeepSeek 版與 2.2.0 的比較報告 A 節。
2. Desktop：三支都是本機命令列工具，Desktop Code 分頁的 session 照常用；沒有在真的 Desktop 流程裡全程跑過。
3. 服務：初衷 5（成品要真的對）：核對不假通過；初衷 4（中斷不丟進度）：沒有 hook 也能事後重建紀錄；初衷 7（零成本）：只用標準庫。
4. 核心：每輪必讀不變；新檢查先 shadow。
5. 舊檔案和舊指令：照樣能讀；結果會變的只有 `report_vs_audit` 原本判錯的那幾類。

## 2.2.0 — 2026-11-08

MINOR：GPT 對 v2.1.0 的獨立審查（`DIRECTOR-WORK-v2.1.0-review.md`，21 項發現 F01–F21，每項附重現）PO 2026-11-08 決定全部併進 2.2.0，另加「建置時強制做出待決頁並置頂」。每項由負責的 worker 修前先重現、修後再跑 `repro_dw210.py` 確認不再重現（W1–W4 的 TASK REPORT 附輸出）。新的檢查先 shadow；審查明說要改結果的幾項（F10、F11、F15 等）改了結果，列在下面「誰會從成功變成待處理」。

### 建置時就做出待決頁並置頂；指示分三層（W1：F12 F13 F19 F20）

- 新：建置時就把待決頁做成 PO 的 Claude 私人頁面並置頂。README 啟動提示詞加同意句，貼上即同意；`BOOTSTRAP` 在第一則回覆之前發布（`pin: true`），`DIRECTOR_STATE.md` 寫 `PO_PAGE_URL`、`PO_PAGE_PINNED`，第一則回覆附網址。備援寫 `PO_PAGE_URL: NONE reason=...`、`PO_PAGE_PINNED: no reason=...`。
- 新：`tools/setup_check.py <WS>/DIRECTOR`，建置完成時檢查上面兩行；`BOOTSTRAP` 第 6、11、13 步要它 exit 0。它只驗格式，總監第一份回報要貼發布工具回傳的結果原文。
- 新（shadow）：`status_gen.py` 總監版缺 `PO_PAGE_URL` 時印 `~ PO_PAGE_MISSING`，exit code 不變；舊的 `status.py` 要 `--force` 重產才會印。
- F12：`secret_mask.mask_tree()`；`audit_log` 先遮再序列化，引號裡的機密不再漏出尾巴，`input` 是合法 JSON（500 字內）。審查補漏：另外遮指令字串裡跳脫的 JSON、單獨的 `Bearer <token>`、`--password X`、`mysql -p X`／`-pX`、`--user bob:X`、`curl -u bob:X`、`passw0rd` 這類鍵名，`Authorization`／`Cookie` 欄位整欄遮；`hook_guard --review` 送審提示改用 `mask_tree`（原本 `mask(json.dumps(...))` 有同樣的引號問題）。
- F13：新 `audit_log.py recover --log`：留 `.damaged-<時間>` 複本，接一行 `kind=recovery` 後可繼續寫；`verify` 印 GAP 和 `gaps=n`，複本被改才 BROKEN；`.damaged-` 複本遺失時：有 `--anchor-log`／`--anchor-rev` 的判 BROKEN（切掉的行無從核對），沒有錨點的只印 `~ warning`。append 的遮罩和寫入分開回報（`additionalContext`，stderr `masked=… written=no`）。
- F19：完整導入和派工要 git；ZIP 版只能讀規則、跑不需要 git 的工具（commit 記 `NONE (ZIP)`）。
- F20：指示分三層，檔案裡的字句不升級成 PO 指示（README 提示詞也加一句）。總監每輪只有一個第一步：先唯讀檢查並收集（含選擇頁 `choiceReplies`／`decisions`／`notes`），再處理待決頁（`docs/03`、`06`、`06b`）。接手演練改成先關舊總監再送出，用 `submissionId` 驗只記一次。
- 改掉的舊規則：2.1 的「選擇頁／待決頁網頁要先問 PO」整條取消（改成啟動提示詞的同意句）；`docs/06`「總監自身的恢復」節名改為「每輪第一步」。

### 選擇頁帳本端（W2：F01 F02 F03 F06 F07，`choice_reconcile.py`，仍是 shadow）

- 新指令 `publish --revision N | --close`：記下頁面上現在是哪一版；快照（`register`）和現行版分開存。新指令 `rescan`：重判隔離區和等快照的回覆。
- 領取和接手：`CLAIMED → RECEIPT_PENDING` 只有持有者能做；別人和 2.1 沒有持有者的領取改成 `REFUSED`，要先 `CLAIMED → RECONCILE`（新的一步）接手；`--generation` 不對是 `LOST`。新的一步 `PLANNED → RECONCILE`。
- `plan` 和領取會重查版本：新版已登記、未 `publish` 時 `HOLD`；舊版、hash 不符、題目已關時 `REFUSED`（exit 1）。匯出裡壞掉的單筆進隔離區（`QUARANTINED`），其他筆照記。題目已採用別的答案後才到的不同答案標 `conflict-late`；重送的同一則留言記 `duplicate` 並直接 `CLOSED`。
- `status`：`receipts_pending` 含已採用、等回條的；摘要行多 `reconcile= quarantined= clear=yes|no states=`；`--json` 只印一份 JSON（`schema: dw-choice-status/2`，摘要行移到 `summary`）。
- 舊帳本自動升級：2.1 的 `choice_inbox.sqlite3` 第一次被 2.2 打開時升級（`PRAGMA user_version` 2），先在升級的鎖內備份成驗過的 `<db>.v210.bak`（名字被占用就加時間戳，不覆寫；備份失敗就不升級）。升級是單向的：升級後 2.1 工具不保證能讀，要退回就換回 `.v210.bak`（升級後新記的資料會丟）。
- F05 帳本端：`ingest` 把回覆附帶的 `selectedOptionSnapshot` 和該版已登記的選項比對（`key`；有 `label` 也比），不一致就隔離為 `snapshot_mismatch`（印出登記的選項和頁面送的選項），不記帳、不排工；同一筆修好後再匯出會自動離開隔離區。沒附快照，或那一版沒登記，只印 WARNING，照 2.1 記帳；`register` 之後重判，對不上的改標 `snapshot_mismatch`、留在 `RECEIPT_PENDING`，`plan` 不會排。

### 選擇頁頁面端（W3：F04 F05 F07，`templates/choice_page.html`）

- 回覆與回條依 `questionId + revision + snapshotHash + submissionId` 配對，只有總監採用的回覆顯示交接結果；指紋對不上或缺欄位（舊格式）的回覆不算作答，題目仍留在待選。
- 版本文件指紋與 `decisions` 登記的不同、或沒登記指紋時，該版文字與選項不採用、禁止送出並顯示原因；所選選項從登記快照重建。
- 回覆與留言新增 `pageSource`、`pageVersion`；留言重送沿用同一個 `submissionId`；選擇回覆在內容改變後換新 `submissionId`。
- 新 `tools/browser_check.py`：用 headless Chrome 跑頁面行為（W3 加，CI 的 browser job 用；沒有 Chrome 時 SKIP，`DW_REQUIRE_BROWSER=1` 時失敗）。

### 追溯、驗收、證據、範圍、指標（W4：F08 F09 F10 F14 F15 F16 和 v2.1.0 已知問題）

- F08 `trace_report`：「這版有驗證紀錄」拆成 worker 自述／證據有效／綁鎖定依據／總監重跑四欄；worker 自己的 PASS 只顯示「自述全過」，四欄齊才是「有」。新 LOG 行 `EVIDENCE_RERUN`，由 `evidence_record verify --rerun` 印出（`LOG_LINE:`）。
- F09 `gate_check`／`trace_report`：PO 驗收綁到成品身分（`candidate_id`、commit、entry、`entry_sha256`、`manifest_sha256`）並核對檔案。新增 `--artifact-root`、紀錄的 `manifest` 欄、報告的 `CANDIDATE_ID:`（`templates/TASK_REPORT.md` 也加了這一欄，W5）。
- F10 `evidence_record`：`verify --rerun` 遇到 symlink 或 submodule 的 tree 是 NOT_RUN（exit 2）。
- F14 `scope_check`：REQUIRED_CHANGES 和最後結果比，新參數 `--candidate`，多一行 `REQUIRED_BASIS:`。
- F15 `evidence_record`：`--log` 開不了是 NOT_RUN（exit 2，不寫紀錄）；寫一半失敗記 `log_error`、exit 4；`gate_check` 會提示。
- F16 `metrics_report`：`run.json` 的 `sampling` 標記、每個數字的完整度；`--compare` 只比完整而且同劇本的 run；怪 kind 隔離；回覆要對得到發問。
- v2.1.0 已知問題已修：`evidence_record run --log` 上層資料夾不存在時自動建立（建不出來是 NOT_RUN）；`verify --rerun` 加 `--brief`／`--order-history`，用 `gate_check` 同一組函式比初衷卡指紋；五支工具讀到非 UTF-8 檔只印一行 NOT_RUN、exit 2，不再印 traceback；`PO_PRODUCT_REVIEW` 只認整行（`docs/07` 已寫明，完整驗收要用 `PO_ACCEPTANCE.json`）。

### 容器、CI、發布（W5：F11 F17 F18 F21）

- F11：`run_worker.sh` 在 DIRECTOR（唯讀的 `/director`）和任何可寫掛載（`--clone`／`--worktree`／`--git-common`）重疊時 exit 2，不開容器。重疊 = 真實路徑（`pwd -P`）相同、一方在另一方底下、同一個 inode，或 `/mnt/*` 底下只差大小寫的別名。理由：重疊時 worker 可以改自己「唯讀」的規則。
- F17：`--git-common` 是**仍支援的舊模式**（WARN K1、doctor 報 NOT_ENFORCED），只在 major 版移除，最早 3.0；不再說「2.0 拿掉」。要遷移就用 `worker_clone.sh create` + `run_worker.sh --clone`。
- F18：文件寫清楚實際擋了什麼：443 只放行開容器時白名單名稱解析到的 **IPv4 目的 IP:443**（不看 TLS 名稱或 HTTP Host）；IPv6 在開容器時用 docker `--sysctl` 關掉（映像 `dw-worker:1.2.0` 不變）；所有容器 worker 共用同一個可寫登入 volume `dw-claude-home`（clone 隔離不等於登入隔離），要分開就給每個 worker 設不同的 `DW_CLAUDE_HOME_VOLUME`（名稱有格式檢查）。`README.md`、`docs/11`、`tools/README.md` 同步。
- F21：`.github/workflows/selftest.yml` 三個 job：Windows（原有）、Linux（Python 3.9／3.11／3.12，含非 ASCII 與有空格的路徑、沒有 git 的一輪、SKIP 摘要）、browser（runner 內建的 Chrome 跑 `tools/browser_check.py`，`DW_REQUIRE_BROWSER=1`）。actions 都鎖到 commit SHA；不加付費服務。
- 整合時修的（第一次 Linux CI 才抓到）：(a) 暫停中的 `pause_ctl.py status|procs|off` 放行名單在路徑有空格時對不上（`hook_guard` 剖析後去掉引號再比對，空格路徑就拆成好幾個字）。現在比對前把含空白的字重新加回引號，`guard_rules.json` 的三條樣式多認一種「加引號、檔名剛好是 `pause_ctl.py`」；沒加引號的舊寫法照舊，檔名不是 `pause_ctl.py` 或前面多一支別的腳本照樣被擋。selftest 的 `ctl` 也改成加引號，並新增四個反例。(b) Linux 與 browser 兩個 job 的 runner 從 `ubuntu-latest` 固定成 `ubuntu-24.04`：latest 已變成 26.04，沒有 Python 3.9，浮動映像會讓矩陣悄悄少一格。

### 誰會從成功變成待處理，怎麼回到成功

| 項目 | 以前 | 現在 | 回到成功 |
|---|---|---|---|
| 容器：DIRECTOR 放在 repo／clone／worktree 內或同一個資料夾 | 照開 | `run_worker.sh` exit 2 | DIRECTOR 放到 repo 和 clone 外面（例如 repo 的上一層 `<WS>/DIRECTOR/`），重開 |
| 選擇頁：decisions 沒有 `snapshotHash` 的 2.1 新題、或版本文件指紋和登記不同 | 可以送出 | 頁面禁止送出，顯示原因 | 總監用 `choice_reconcile.py register` 重新登記，讓 `decisions` 與 `choiceRevisions` 指紋一致；舊格式回覆需總監在帳本確認 |
| `choice_reconcile`：`advance` 到 `CLAIMED`／`RECONCILE` | `--session` 可省 | 沒給 exit 2；接手（`CLAIMED → RECONCILE`）一定要 `--generation` | 補參數 |
| `choice_reconcile`：帳本被鎖超過 `--busy-timeout` | `SHADOW_ERROR`、exit 0 | `CHOICE_RECONCILE: BUSY`、exit 1 | 當成「沒跑」，稍後重試 |
| `choice_reconcile`：回覆的 `selectedOptionSnapshot` 和登記的選項對不上（例如 `choice: A` 附 B 的快照） | 記帳、排工 | 隔離 `snapshot_mismatch`，不記帳不排工 | 查頁面送錯的原因；請 PO 重送，或修正快照後重新匯出（同一筆自動離開隔離區） |
| `choice_reconcile`：2.1 留下沒有持有者的 `CLAIMED`、非持有者交件 | 照走 | `REFUSED` | 先 `advance --from CLAIMED --to RECONCILE --session <你> --generation 1`，查證後再往下走 |
| `trace_report`：只有 worker 自述的 B | 「這版有驗證紀錄：有」 | 「部分（缺：…）」 | 給 `--evidence-dir`、`--director-log`（含 `BRIEF_LOCKED`），總監跑 `verify --rerun`，把 `EVIDENCE_RERUN` 行貼進 LOG |
| PO 驗收紀錄沒有成品檔可核對 | 已驗收 | 成品待核對或 `UNBOUND_PO_REPLY` | 補 `entry_sha256`、`manifest`，成品檔放在紀錄旁邊或用 `--artifact-root` |
| `trace_report`：LOG 裡帶 `brief=stale`／`brief=unconfirmed` 的 `EVIDENCE_RERUN` | 算總監重跑 | 不算 | 初衷卡和工單指紋對上（必要時重開工單），用最新鎖定的初衷卡再跑 `verify --rerun --brief`，貼 `brief=ok` 那行 |
| `scope_check`：改了又改回的 REQUIRED_CHANGES | PASS | VIOLATION（`MISSING`） | 最後結果真的要有那個改動，或改工單 |
| `evidence_record`：`--log` 開不了／寫一半失敗 | exit 0 並留紀錄 | exit 2 不寫紀錄／exit 4 | 修好 log 路徑和權限再跑 |
| `verify --rerun`：tree 有 symlink 或 submodule | OK | NOT_RUN（exit 2） | 另外驗那些 AC，不要靠 `--rerun` |
| `metrics_report --compare`：沒有 `sampling` 的 run | 出數字 | UNKNOWN | `run.json` 補 `sampling` |
| `metrics_report`：「已回覆」數 | 有 `answer_received` 就算 | 要有同一個 `decision_id + ask_id`、時間更早的 `asked` | 補對應的 `asked` 事件，或修正 ask_id 和時間；對不到的列在「回覆對不到發問」 |
| 五支工具讀到非 UTF-8 檔（`metrics_report` 的 `--run` 資料夾也算） | traceback（exit 1）或略過該檔照算（exit 0） | 一行 NOT_RUN、exit 2 | 把該檔另存成 UTF-8；看 exit 1 判斷的腳本改看 2 |
| `audit_log verify`：`recover` 留下的 `.damaged-` 副本不在日誌旁邊，而且有 `--anchor-log`／`--anchor-rev` | 副本遺失只算 GAP、OK | 判 BROKEN（切掉的行無從核對），exit 1；沒有錨點時只印 `~ warning`，仍 OK | 把 `.damaged-<時間>` 副本放回日誌旁邊（sha256 要和復原行記的一樣）；副本真的沒了就重新設錨點（`audit_log head` 取新的 `AUDIT_HEAD`，記進 DIRECTOR_LOG） |

### 遷移（已在用的專案，照順序做）

1. 把 `tools/` 整個重新複製到 `DIRECTOR/tools/`（W4 的五支工具、`choice_reconcile.py`、新的 `setup_check.py`、`browser_check.py`）。
2. 有選擇頁帳本的專案：換上新工具後跑一次 `choice_reconcile.py status --db <帳本>`（這一步會升級帳本），確認產生了 `.v210.bak`（或 `.v210.bak.<時間戳>`）；頁面上不是最新登記的那一版，跑 `publish --revision <頁面那一版>`；`status` 提示「2.1 舊領取，沒有持有者」的，逐筆 `advance --from CLAIMED --to RECONCILE --session <你> --generation 1`；每輪自查改看 `clear=yes`。
3. 選擇頁用新範本重新發布（網址不變、資料不動）；沒有 `snapshotHash` 的題目用 `register` 補登記。
4. `DIRECTOR_STATE.md` 加 `PO_PAGE_URL`、`PO_PAGE_PINNED` 兩行（先問 PO 要不要置頂的私人頁面），跑 `setup_check.py` 到 exit 0；總監版 `status.py` 用 `status_gen.py --force` 重產。
5. 用容器 worker 的：確認 DIRECTOR 不在 repo／clone 內（否則 exit 2）；想分開登入的設 `DW_CLAUDE_HOME_VOLUME`。
6. 用 `evidence_record run --log` 的：log 資料夾不用先建；總監重跑改用 `verify --rerun --brief <初衷卡> [--order-history ...]`，貼 `brief=ok` 那行；PO 驗收的 `PO_ACCEPTANCE.json` 補 `entry_sha256`、`manifest`；報告寫 `CANDIDATE_ID:`。
7. 每輪必讀沒有變大（`docs/01`、`03`、`06`、`08` 合計仍在 9,550 bytes 內）；`docs/03`、`06` 的措辭有改，現任總監下一輪重讀一次。

### 已知問題（不擋發布，下一版處理）

- 規則式遮罩的極限（`secret_mask`，F12）：沒見過格式的 token、沒有關鍵字的位置參數（`tool login bob X`）、鍵名不像機密的欄位（`{"name":"DB_PASS","value":"X"}`）、名稱裡沒有關鍵字的變數（`PASS=X`、`MY_KEY=X`）、URL 編碼或 base64 包住的機密、跨行的引號值、中文鍵名、`pwd=X`（刻意不遮，和 shell 的 `PWD` 同名）、少於 8 字且前面沒有 `Authorization` 的 `Bearer X`、以 `-` 開頭的旗標值，以及被 `|`、`;`、`&` 隔開的 `mysql -p`／換行後的 `curl -u`，都遮不到。完整清單在 W1 報告。
- `audit_log` 的 `input` 超過 500 字時截斷加 `…`，不是合法 JSON（短的才保證）；`recover` 只保留第一個壞行之前的行，壞行之後的好行只留在複本。
- `choice_reconcile`：隔離區自動解除只對有 `id` 的列有效（`missing-id`、`bad-answer` 要手動 `settle --key <隔離鍵> --to CLOSED`）；`status` 打開 2.1 帳本時會升級它，不是唯讀；沒有 `publish` 的新版會讓舊版一直 `HOLD`（`status` 會提示）。
- `choice_reconcile`：在不支援 `os.link` 的檔案系統（FAT／exFAT、部分網路磁碟）上，舊帳本升級會中止，只印一行 OSError（`SHADOW_ERROR`、exit 0）。不會掉資料，但要手動備份後再升級。
- `choice_reconcile`：同一筆回覆，一次匯出有 `source`、一次沒有，又沒給 `--source`，會用兩個不同的冪等鍵，重複記帳；系統只印 WARNING。舊匯出請一律帶 `--source`。
- 選擇頁頁面端只比對指紋字串，內容防竄改靠帳本端；兩個分頁同時送出由帳本標 conflict，頁面不仲裁。
- 容器：真實 Docker 行為（`--sysctl` 實際關掉 IPv6、重疊掛載在 Docker Desktop 上的別名）只在本機模擬測過，沒有在真的容器裡跑；Linux 與 browser 兩個 CI job 已在 GitHub 上跑過且通過（見「數字」），但 CI 裡也沒有實際起 Docker。
- 2.1 專案自己複製的 `guard_rules.json` 沒有新的帶引號樣式：專案路徑有空格時，暫停中 `pause_ctl status`／`procs`／`off` 還是會被擋。處理：從 2.2.0 範本更新 `guard_rules.json` 的 `pause.allow_shell`（`hook_guard.py` 也要用 2.2.0 版，`quote_blank` 在那裡）。
- 外部 GPT 審查的重現腳本只認 v2.1.0 的版本字串；`repro_dw210.py` 對 2.2.0 的結果見 PR 說明，仍顯示「重現」的項目逐項列在那裡。

### 數字

- 每輪必讀（`docs/01`、`03`、`06`、`08`）：2.1.0 的 9,532 → 本版 9,549 bytes（上限 9,550，`MUST_READ_LIMIT` 不變；增加的是 W1 的待決頁與三層指示句）。量法是先把 CRLF 換成 LF 再數（selftest 的 `test_must_read_size` 就這樣量）；Windows checkout 的檔案是 CRLF，用 `wc -c` 直接量會顯示約 9,698。
- `selftest.py`：2.1.0 的 1,946 項 → 本版 2,302 項（W1–W5 新增 356 項）。整合樹 cae6162（之後只改 CHANGELOG 與報告）本機 Python 3.11、3.9 各 2,302/2,302 全過；PATH 上沒有 git 時 1,140/1,140 全過，22 組依賴 git 的照名稱 skip；3.11 也在放在有空格與中文路徑的匯出樹裡跑過一次（CI 的 Linux job 用這種路徑）。之後只改了 CHANGELOG、報告和 CI 設定檔（無 git 那一步在 Linux 要保留 `ps`，見上面的 W5 整合修正）。GitHub CI（PR #20，push 與 pull_request 各一輪，全綠）：Windows 3.9／3.12 各 2,303/2,303（無 git 1,140/1,140，skip 22 組）；Linux 3.9／3.11／3.12（`ubuntu-24.04`，checkout 路徑 `dw 專案 路徑`）各 2,281/2,281（Windows 專屬的項目在 Linux 照名稱 skip），無 git 1,140/1,140（skip 22 組）；browser job（runner 的 Chrome）通過。
- 外部審查重現器（`repro_dw210.py`，改版本字串後對整合樹跑）：19 個案例，14 個「不再重現」、1 個仍顯示重現、4 個本機跳過（`rerun_symlink`、`container_mount`、`container_legacy` 要 Linux／WSL／Docker；`browser` 要 `--chrome`，由 CI browser job 跑）。仍顯示重現的一個：`audit_cut_line`（斷行後 `audit_log` 仍拒寫並印 BROKEN，這是設計；2.2.0 多了 `recover` 出口，重現器的判斷不認得它；F13 已修的證明——`recover` 後 `verify` 印 `GAP`、副本 sha256 吻合——在 PR 說明和 W5 報告）。逐項狀態在 PR 說明。

對齊初衷：
1. 幫到誰：PO 和之後所有用 DW 的人。依據是外部獨立審查（GPT）對 v2.1.0 的 21 項發現，和 PO 2026-11-08 對「建置時就要有待決頁」的要求。
2. Desktop：總監和五位 worker 都在 Desktop Code 分頁的 session 做；selftest 與 CI 的結果見上；真的 Claude Desktop 流程（手機送出選擇頁、置頂私人頁面實際發布、容器內的防火牆）沒有在這次全程跑過，列在「已知問題」。
3. 服務：初衷 8（只跟總監聊天就能做出成品）：待決頁一開始就在、選擇頁不送錯不漏讀；初衷 5（成品要真的對）：驗收綁到成品本身、證據分四欄；初衷 4（中斷不丟進度）：帳本可接手、稽核鏈可修復；初衷 7（零成本）：CI 只用標準庫與 runner 內建的 Chrome。
4. 核心：每輪必讀不超過 9,550 bytes；新的檢查先 shadow；改結果的幾項都列在上面的表，附回到成功的步驟。
5. 舊檔案和舊指令：舊專案檔案、舊帳本（自動升級並備份）、舊稽核鏈照樣能讀；結果會變的只有上表。

## 2.1.0 — 2026-11-08

含未發布的 2.0.1（PR #18）：選擇頁不漏讀。

MINOR：五份外部研究提出的問題一次修完，2.0.1 一起併入。PO 2026-11-08：「這些都修正成2.1版」。研究是外部 GPT 在 2026-11-08 針對 v2.0.0（`15f0460`）做的五個題目，每份都附重現腳本：題1 初衷卡改版後的追溯、題2 選擇頁可靠性、題3 小白模式的第一輪、題4 只跟總監聊天的演練、題5 跨帳號導入與每輪成本。報告內容是研究者自述，每一項都由負責的 worker 自己重現過才修，重現不到的不修，列在「沒重現的」。新的檢查都用影子模式：只提示，exit code 不變，不擋。舊檔案和舊指令照樣通過，所以是 MINOR。

2.0.1 的內容列在第一節。

### 選擇頁不漏讀（原 2.0.1）

PO 要求「專案選項頁你不會漏讀，跟我們的那個待決頁一樣」。原本選擇頁只靠總監每輪第一個動作去查，總監的對話沒在動時，回覆會一直放著，使用者也看不出總監讀了沒。

- 送出就叫醒：`templates/choice_page.html` 的 capabilities 加 `comments`。使用者送出回覆或留言後，頁面用 `comments.sendToClaude` 在那一題留一則給總監的訊息；總監的對話開著、這一頁的監看是 armed 時，總監馬上被叫醒。不能送（沒權限、沒有對話、使用者關掉）就顯示「總監下一輪會讀到」，已寫進 db 的回覆不受影響。
- 已讀回條：總監讀到回覆時同一輪先寫回條（2.1.0 起改成分階段回條，見下一節）。已回覆卻很久沒有回條的題目會標出來，提醒使用者在聊天裡講一聲；「已回覆」列表每分鐘自己更新一次。
- 補充文字不再消失：資料同步進來時，正在打的補充文字連游標一起放回。
- 規則：`docs/12` 新增第六節「選擇頁不漏讀」；`docs/03`、`docs/06` 的「讀待決頁」各加一句「含選擇頁」。

### 選擇頁不漏字、不送錯、不重複執行（題2）

題2 在 Chromium 實測：資料同步會整區重畫開放題，清掉補充文字、選取範圍和焦點；刪掉 B 選項後仍能送出 B；送出中的按鈕被改選或重畫後又能按；`seenAt` 寫成功反而讓卡住的題目從逾時提示裡消失；兩個總監可能同時處理同一筆回覆。

- 重畫分區（P-1）：`render` 拆成待選、已回覆、已結束、留言四區，初衷卡和留言的資料進來只重畫自己那區。重畫前後保留輸入框的內容、選取範圍和焦點；輸入法組字中延後重畫。送出前確認選的選項還在目前的選項裡；新題的選項還沒讀到時顯示「載入中」或「這一版選項讀不到，請在聊天告訴總監」，都不能送。每題送出中上鎖（`S.inFlight`），晚到的寫入不會蓋掉已結束的題目；留言送出成功後，只有文字沒被改過才清空。
- 題目改版不覆蓋（P-2）：題目每改一版留一份（`choiceRevisions`）；回覆只新增（`choiceReplies`），帶 `submissionId`、`revision`、`snapshotHash` 和當時的選項內容。沒有版本紀錄的舊題照樣顯示，標「舊題，當時選項未留存」。
- 本機收件帳本（P-3，影子模式）：新工具 `tools/choice_reconcile.py`，帳本是 `<DIRECTOR>/choice_inbox.sqlite3`（revisions、inbox、decisions、effects 四張表；指令 register、ingest、plan、advance、settle、status）。每筆回覆的狀態 RAW → RECORDED → PLANNED → QUEUED → CLAIMED／RECONCILE → RECEIPT_PENDING → CLOSED；`plan` 在 `BEGIN IMMEDIATE` 裡固定工單編號、可重跑，`advance` 用 compare-and-set，兩個總監同時處理同一筆，只有一個拿得到。帳本出錯只印一行 `CHOICE_RECONCILE: SHADOW_ERROR <原因>`，exit 0。
- 頁面看得出卡在哪（P-4）：回條分三階段（`choiceReceipts`），每題顯示「已儲存，等總監讀取」／「總監已收件，處理中」／「已交接／處理完成」；逾時提醒分成「（沒收到）」（10 分鐘沒有收件回條）和「（收到但卡住）」（收件後 30 分鐘沒交接）。叫醒訊息只送事件提示，掛在固定的標題 anchor（`#h-open`、`#h-note`）上。頁面裡的連結只接受 `https:`、`/_blob/` 和相對路徑。
- `docs/12` 第四～六節照上面更新；`tools/README.md` 加 `choice_reconcile` 一節。
- 重現：題2 的 F-1、F-2、F-4 在 headless Chrome 加題2 的 stub 重跑，修前重現、修後 13/13 FIXED；F-3（兩個總監搶同一筆）和 F-6（`seenAt` 讓卡住的題目消失）瀏覽器重現不到，在帳本模型和 selftest 修好（兩個行程同時 claim 只有一個成功）；F-5 只修一部分，見「沒重現的」。

### 初衷卡改了，用舊驗證的工單會被標出來（題1、題4 P-2）

題1 重現：B-2 的內容改版後，`trace_report.py` 和 Strict gate 照樣顯示舊條件的 PASS；只提高工單版次，仍可能把舊證據帶進新版；追溯表分不出「報告寫了 PASS」「證據還在」「使用者看過」。題4 重現：兩份候選都核對成功，試用連結換了之後，PO 的「對，可以收貨」分不出批准的是哪一份。

- 工單記初衷卡版次和逐條指紋（題1 P-1）：`templates/WORK_ORDER.md` 加選填欄位 `BRIEF_REVISION`、`BRIEF_FINGERPRINTS_V1={"B-2":"<sha256>"}`。指紋 = sha256(UTF-8(`"brief-row-v1\n"` + 精簡 JSON [編號, 類別, 內容, 怎麼算做到]))；`gate_check --brief BRIEF.md` 單獨跑會印出這兩行，貼進工單即可。重複或認不出的列顯示「依據未確認」。沒有這兩欄的舊工單照樣通過。
- 追溯表三欄（題1 P-2）：`trace_report.py --brief` 分成「有人負責」「這版有驗證紀錄」「你看過這個成品嗎」，另有 `--director-log`、`--evidence-dir`、`--acceptance`。看過成品的依據是 `DIRECTOR_LOG` 的 `PO_PRODUCT_REVIEW` 紀錄；裁決紀錄可選擇帶 `ORDER_SHA256`、`REPORT_SHA256`、`CANDIDATE_HEAD`。
- 改版快照與影子提示（題1 P-4）：初衷卡鎖定時存快照 `DIRECTOR/brief-history/<rev>-<hash>.md`（原子寫入）並記 `BRIEF_LOCKED`；`gate_check --brief` 印影子提示 `~ BRIEF_STALE WO-001 B-2 AC-1`，exit code 不變。沿用的證據要對照舊工單當時的指紋，不能跨條文沿用（題1 F-4）：`--hash 工單 --snapshot DIR` 留下工單原檔，`--match --order-history DIR` 拿 `EVIDENCE_EQUIVALENT` 沿用的舊工單指紋比，條件變了印 `BRIEF_STALE`，找不到舊工單印 `BRIEF_UNCONFIRMED`。
- `--decisions BRIEF.md` 單獨使用時，不再把合法的 DD-1 報成找不到（題1 F-2）：初衷卡用清單列出的 DD 也算找得到，不列成缺漏，也不列進「沒有工單的需求」；圍欄裡的清單不算。表格裡沒有 PO 編號時，提示再加一次 `--decisions DECISION_REGISTER.md`。
- 收貨紀錄（題4 P-2）：`PO_ACCEPTANCE.json` 綁定候選 ID、完整 commit、入口檔、manifest 的 SHA-256 和訊息參照；`gate_check --po-acceptance` 和 `trace_report --acceptance` 讀得到，PO 的回覆沒綁到候選時印 `~ UNBOUND_PO_REPLY`。PO 打開試用後照常回話即可，由總監寫這份檔。
- `templates/GATE_VERDICT.md`、`docs/02`、`docs/07`、`tools/README.md` 的對應段落同步。

### 小白模式第一輪就談需求；一句話確認初衷卡並開工（題3、題2 P-5、題1 P-3）

題3 重現：小白模式的第一次需求訪談排在完整建置之後，而建置在新 repo 上會出錯（沒有 `.gitignore` 時 `setup_project_settings.py` exit 1；PATH 上沒有 CLI 時 `context_probe.py` exit 1，成功時還要先等 20 秒）。確認初衷卡和同意開工是兩個決定，原本沒有合併回覆的範本。題2 F-7：`BOOTSTRAP` 和 `docs/11` 對小白模式要不要先問才用 Artifact 寫法矛盾。

- 小白模式選完模式的同一輪就開始談需求（題3 P-1）：`BOOTSTRAP` 加「小白快速路徑」，先做唯讀檢查，只在 repo 外寫最少的續航狀態，完整建置延到開第一位 worker 之前；一般模式的順序不變。
- 壓縮門檻改在開第一位 worker 前才設（題3 P-2，`BOOTSTRAP` 步驟 7）：只對 worker 資料夾，`setup_project_settings.py --repo <worker> --only-this` 先看報告 → `--apply` → `git check-ignore` → 開線 → `get_usage`，結果記進 GUARDS；讀不到寫 NOT_VERIFIED。
- 一句回覆同時確認初衷卡、授權開工（題3 P-3，`docs/12` 第三節）：加同意範本（店員班表的例子，回覆句「卡片對，請開一位 AI 助手做這一批」）和三種狀態 `LOCK_ONLY`、`NO_START`、`LOCK_AND_USER_ASKED`。
- 初衷卡可以只鎖「第一階段」；要看到真的畫面才能選的事（例如配色）放在「待預覽」段，不編 B 號（題3 P-4，`templates/BRIEF.md`）。
- 選擇頁一定先問（題2 P-5、F-7）：兩種模式都預設用聊天加本機 `PO_PENDING.md`；Artifact 選擇頁要先問、PO 同意、而且能用時才開。小白模式的問法：「需要我把選擇題和圖片放在你自己的 Claude 頁面，讓你點選嗎？直接在這裡回答也可以。」頁面不能用時，經 `PO_PENDING.md` 和聊天的 4 步備援。`BOOTSTRAP` 步驟 6 和 `docs/11` 新節「選擇頁的授權與備援」不再矛盾。
- 追溯指令改成兩次 `--decisions`（題1 P-3）：`--decisions <WS>/DIRECTOR/BRIEF.md --decisions <WS>/DIRECTOR/DECISION_REGISTER.md`；只有 B 列算待做項目。`docs/12`、`BOOTSTRAP`、`templates/BRIEF.md`、`tools/README.md` 同步。
- `README.md` 的開始步驟 3～6、模式表、提示詞第 0／2／5 項同步；文件表 `docs/12` 那一列沒改（內容仍對）。

### 沒有 git 也能跑；每輪必讀變小；總監先想怎麼派工（題5、題4 P-1/P-3/P-4、題2 P-3、PO 2026-11-08）

題5 重現：從 `git archive` 解出來、沒有 `.git` 的規則包跑 selftest 是 1,743/1,744，唯一失敗的是 `status.py full`；沒有 git 執行檔時，`evidence_record run` 照樣執行了指令，卻沒留下紀錄。四份每輪必讀還帶著只在某些情境才用的操作細節。

- 沒有 git 不再失敗（題5 F-1、F-2）：selftest 的 `status_gen` 測試改用自建的 git fixture；PATH 上沒有 git 時，依賴 git 的組別依名稱 skip（`SKIP <group>: needs git, none on PATH`），其餘照跑。`evidence_record run` 沒有 git 照樣留紀錄（`git` 欄為 null，stderr 說明）；`verify --rerun` 沒有 git 是 NOT_RUN、exit 2；`doctor --repo` 沒有 git 是 exit 2 加訊息。CI 多跑一次沒有 git 的 selftest。
- 題5 其餘各項：F-4 做一部分（`docs/06b` 寫合併 PO 入口時要保留真實回覆；總監版 `status.py` 的待決頁項目還是 `STATUS: open` 卻已填 `ANSWER` 時多印一行 `PO hint`，影子模式）；F-5 做一部分（`doctor` 的「not inside a git repo」分成「沒有 git」和「dubious ownership」）；F-9 只修 `doctor` 的編碼（子程序輸出一律用 UTF-8 讀，不再用 cp950）。F-6、F-7、F-8 和 F-5、F-9 的其餘部分在 `context_probe`、`docs/11`、`docs/12`、選擇頁、`BOOTSTRAP`、`setup_project_settings` 裡，不在這次 W4 的範圍，沒改。
- 每輪必讀變小（題5 P-3）：純理由移到 `docs/10`「每輪必讀規則的理由」，按需才做的步驟移到 `docs/05`、`docs/06b`，規則留在原處；四份必讀 12,433 → 9,550 bytes，`MUST_READ_LIMIT` 12,440 → 9,550，理由寫在 `selftest.py`。每輪的本機讀取合併成較少的工具呼叫，所有有效的 PO 入口照樣每輪掃完（題5 P-4，`docs/06b`）。
- `docs/03` 待決頁兩句改短（題2 P-3）：「每輪第一步讀待決頁（任何喚醒）：照待決頁程序（含選擇頁）讀回覆和新留言，同輪執行或派工並關閉；未能完成則寫續辦紀錄。」「每輪結束前自查：待決頁已讀、本輪 PO 訊息已處理並登記、已回覆項目已關閉或留有續辦紀錄。」
- 總監每次派工先做派工規劃（PO 2026-11-08）：PO 原話「記住不要讓總監自己做事，這是不符合初衷的，總監制的目的就是提高效率的同時穩定研發」，並補充「總監不是只派工…是讓他不要攬著所有事情自己做」。總監的職責範圍不變；要加的是每次有工作，先想要不要開 worker、開幾位、依檔案歸屬怎麼切（兩人不改同一檔）、平行或先後、各自的模型和 effort、誰整合，寫進工單或 `DIRECTOR_LOG` 的 `DISPATCH` 紀錄。`docs/01` 加一句，細節放 `docs/05`「派工規劃」（非必讀）。
- 八步演練（題4 P-1）：`docs/06b`「接手演練」，中斷點放在 PO 送出 A/B 選擇之後、舊總監讀到之前；接手通過要有證據顯示選擇只套用一次，沒有重問、重派或重做。
- 量得到「少問幾次」（題4 P-3/P-4）：`metrics_report.py --run <資料夾> [--compare <基準>]`（影子模式）算決定事件（提出／已回覆／還在等／撤回）、第一個可用預覽的分鐘數、重問次數、PO 操作數；省下的操作 = 基準 − 本次，加百分比。不加 `--run` 時輸出和 2.0.1 相同。
- `docs/10` 新增第 48 條 L-057（總監把實作攬在自己身上，上下文變長、平行變排隊、自己驗收自己）和第 49～58 條 L-047～L-056（W1～W4 的教訓：通知錨點、分階段回條、共用函式跨 SCOPE、lacks 測試、指紋格式標籤、預設寫在三處、未定案不編號、selftest 不假設有 git、中文與 CRLF 檔的改法、selftest 排進背景）。

### README 重整：啟動提示詞放最上面（PO 2026-11-08）

PO 要求重新整理 README，把啟動提示詞放到最上面。

- 標題下先寫「怎麼用：開一個新的 Claude Code 對話，把下面整段貼上」，接著是整段啟動提示詞（內容沒改），再用兩行說明一般模式和小白模式的差別，然後才是「這是什麼」。
- 其餘照新手閱讀順序：這是什麼、解決什麼 → 準備和怎麼開始 → 第一份回報 → 用起來長怎樣 → 平常要做的事 → 常見問題 → 名詞 → 檔案地圖 → 防護 → 已知限制 → 原則 → 授權。
- 原本兩節「防護是安全帶，不是剎車（1.3.1）」和「執行期防護（1.1.0）」合成一節「防護：哪些真的擋、哪些只提醒」，標題不寫版號。
- 內容只搬不刪，規則句都留著；只有「怎麼開始」第 2 步改成「把本頁最上面的啟動提示詞整段貼給它」。
- selftest 新增 `test_readme_prompt_first`：啟動提示詞的 text 區塊一定在「## 這是什麼」之前，防護只有一節，標題不帶版號。

### 數字

- 每輪必讀（`docs/01`、`03`、`06`、`08`）：2.0.0 的 12,363 bytes → 2.0.1 的 12,433 → 本版 9,550（少 2,883，約 23%）。`MUST_READ_LIMIT` 12,392 → 12,440 → 9,550。
- `selftest.py`：2.0.0 的 1,744 項 → 2.0.1 的 1,756 → 本版 1,946 項（W1 選擇頁與帳本、W2 指紋與收貨、W3 小白第一輪、W4 沒有 git 與指標、README 重整），本機 Python 3.9、3.11、3.12 各跑一次全過；PATH 上沒有 git 時 821/821 項全過，19 組依賴 git 的照名稱 skip。GitHub CI 跑 Python 3.9、3.12 和一次沒有 git 的 selftest，全綠才合併（L-046）。

### 已知問題（不擋發布，下一版處理）

- `evidence_record run --log <路徑>` 的資料夾不存在時會出錯，不會自己建（W4）。
- `evidence_record verify --rerun` 還不做題1 F-4 的舊工單指紋比對：這段比對和 `gate_check` 共用同一個函式，而 `evidence_record.py` 在 W2 工單的 FORBIDDEN 裡；新的綁定鍵一律用 `.get` 讀，所以 `evidence_record` 照舊運作，只是不比（W2）。
- W2 新增的檔案讀取用嚴格 UTF-8，遇到非 UTF-8 的檔案會印 traceback，而不是一行錯誤。
- 只給 `--decisions` 時，`trace_report` 的提示文字變了（exit code 不變）；有腳本比對舊提示字串的要更新。
- `PO_PRODUCT_REVIEW` 只認整行的紀錄，寫在句子中間的不算（W2）。
- 同一個舊題（沒有版本紀錄）在不同分頁各還能送出一次（W1）。
- `choice_reconcile register` 出錯時 exit 2，不是影子模式的 exit 0：頁面需要它算出的雜湊（W1，已接受）。

### 沒重現的、沒驗證到的

- 題2 F-3（兩個總監搶同一筆）、F-6（`seenAt` 讓卡住的題目消失）瀏覽器重現不到，只在帳本模型和 selftest 驗證。
- 題2 F-5：頁面沒有回合可跑時叫不醒總監，是 Desktop 的行為，不在這次範圍；改成頁面顯示「（沒收到）」、總監的 `status` 看得到沒交出去的，`docs/12` 第 6.1 節寫明「沒有人開始下一輪時不會被讀到，請在聊天提醒總監」。
- 題1 P-3：工具本來就支援兩次 `--decisions`，只改文件。題3 F-3／F-4、題2 F-7 是文件和規則前後矛盾，靠讀文字重現，不是跑程式。
- 題5 F-6、F-7、F-8 不在範圍，沒改，也沒重跑報告的重現腳本；F-5 只重現了 `doctor` 的訊息，`BOOTSTRAP` 的資料夾碰撞沒重現。
- 選擇頁的修正在 headless Chrome 加題2 的 stub 驗證，不是真的 Artifact SDK；輸入法只用事件模擬，沒用真的輸入法。
- 五份研究都沒有在 Claude Desktop 跑完真的流程；這次也沒有：手機上送出選擇頁並看到總監被叫醒、另一個 Claude 帳號的導入、小白模式同輪開線（`user_asked`）、八步演練全程，都是 NOT_VERIFIED。影子提示的誤報率要等真實專案的資料。

遷移（已在用的專案，全部選做；不做也照樣通過）：
1. 把 `tools/` 整個重新複製到 `DIRECTOR/tools/`。新的檢查都是影子模式，只多提示，exit code 不變。
2. 選擇頁：用新範本重新發布，`capabilities` 改成 `{"db": {}, "user": {}, "assets": {}, "comments": {}}`；網址不變，資料不動。舊頁不改照樣能用，只是沒有叫醒、分階段回條和三種狀態。
3. 想用收件帳本：照 `tools/README.md` 的 `choice_reconcile` 一節建 `<DIRECTOR>/choice_inbox.sqlite3`；帳本和 `DIRECTOR/` 裡其他檔案放在一起，本版沒有改 ignore 規則。
4. 想讓初衷卡改版標得出來：新工單填 `BRIEF_REVISION` 和 `BRIEF_FINGERPRINTS_V1`（`gate_check --brief BRIEF.md` 會印出來），舊工單不用改；跑 `gate_check --brief` 看 `BRIEF_STALE` 提示。
5. 追溯指令：原本只給 `--decisions DIRECTOR/BRIEF.md` 的，改成兩次 `--decisions`（BRIEF 和 DECISION_REGISTER）。
6. 每輪必讀變了：現任總監下一輪重讀 `docs/01`、`03`、`06`、`08` 一次。

對齊初衷：
1. 幫到誰：PO 和之後所有用 DW 的人，特別是小白模式的使用者和換帳號導入的人。依據是五份外部研究的重現結果（每項由 worker 重新重現），和 PO 2026-11-08 對 2.0.1 選擇頁、總監派工的兩次要求。
2. Desktop：總監和五位 worker 都在 Desktop Code 分頁的 session 做；selftest 在本機 Python 3.9、3.11、3.12 各跑一次，另跑一次 PATH 上沒有 git 的，合併前看 GitHub CI 全綠（L-046）。選擇頁在 headless Chrome（題2 的 stub）重現 13 案，修後都 FIXED；不是 Desktop 內建瀏覽器，也不是真的 Artifact SDK。Desktop 全流程（手機送出叫醒、同輪開線、跨帳號導入、八步演練）沒有實跑，寫 NOT_VERIFIED。
3. 服務：初衷 8（只跟總監聊天就能做出成品）：小白模式第一輪就談需求、一句話確認並開工、選了不會漏、不會送錯；初衷 5（成品要真的對）：初衷卡改版後舊驗證會被標出來，收貨綁定到哪一份候選；初衷 4（中斷不丟進度）：收件帳本和八步演練；初衷 1（一條連結就能開工）：沒有 git、換帳號也跑得起來；初衷 2（省額度）：每輪必讀變小、工具呼叫合併；初衷 3（PO 不用盯）：總監先派工規劃，不攬著自己做。零成本（7）：只用標準庫和 Artifact 內建能力。
4. 核心：每輪必讀 12,433 → 9,550 bytes（少約 23%），移走的只有理由和按需步驟，規則沒少（總監讀 diff 確認）；派工規劃只在 `docs/01` 加一句。新的檢查全是影子模式；工作線隔離（核心 4）照檔案歸屬切成四位 worker，必讀四檔只有一人改。Direct 工作不多步驟；PO 的操作變少（確認初衷卡和開工合成一句）。
5. 舊檔案和舊指令：都照樣通過。沒有新欄位的工單、沒有版本紀錄的選擇題、沒有 `PO_ACCEPTANCE.json` 和收件帳本的專案都照舊；新提示只多印，不改 exit code。輸出有變的只有：只給 `--decisions` 時 `trace_report` 的提示文字；沒有 git 時 `doctor` 的訊息分成兩種、`evidence_record run` 多留一份紀錄。

## 2.0.0 — 2026-11-08

MAJOR（PO 定的）：初衷變了。PO 在 2026-11-07 加了第 8 條初衷「只跟總監聊天就能做出成品」：使用者給初始提示詞、選模式後，一直跟總監聊需求，聊到能寫成初衷卡、確認了才開工；中途要選的 A/B 放在獨立的選擇頁；每張工單都對回初衷卡，不做歪。舊檔案和舊指令都照樣通過；升 MAJOR 是因為目標變了，不是格式變了。

- `PURPOSE.md`：新增初衷 8，「為什麼」記下 PO 加上的日期和原因。
- 模式選擇：總監讀完啟動提示詞，第一則回覆只問「一般模式還是小白模式」（`BOOTSTRAP` 新增「先問模式」、README 啟動提示詞第 0 點、README 新增兩種模式對照表）。小白模式不問技術問題：plugin 清單不問、什麼都不關，hook 不裝，工作線由總監照 `docs/05` 定並登記 DD，第一份回報三句白話；推送、公開、付費、刪除、帳號照樣要使用者同意，只是改用白話問。`director_work.json` 新增選用的 `mode`（`general` / `beginner`），工具不讀它。
- 專案初衷卡：新範本 `templates/BRIEF.md`（B-1、B-2… 每列有「怎麼算做到」）。`BOOTSTRAP` 新增第 14 步：開工前談需求、寫卡、使用者確認才 `LOCKED`，鎖定後只有使用者能改。工單的 `TRACES_TO` 寫 B 編號；不做歪的檢查直接用現有的 `trace_report.py --decisions DIRECTOR/BRIEF.md`（找不到的編號、沒有工單的需求），沒有新工具。範例設定的 `trace_id_pattern` 加上 `B`。
- 選擇頁：新範本 `templates/choice_page.html`，從原專案的 PO 待決頁改成通用版：拿掉專案專屬的排程區，上方顯示初衷卡摘要（db `brief/current`），每個選項可附圖，附「總監建議」和理由，題目標出對到哪幾條 B。總監用 Artifact 工具發布、用 `ArtifactData` 開題和讀回覆。
- 新文件 `docs/12_chat_to_product.md`：模式、小白模式改了哪些步驟、談需求、選擇頁的欄位、不做歪的檢查。不列入每輪必讀。
- `selftest.py`：初衷 7 → 8 條；新增模式、初衷卡、選擇頁的檢查，和「用初衷卡範本跑 trace_report」的正反案例（1,724 → 1,744 項）。

遷移（已在用的專案，全部選做）：
1. 想用小白模式：在 `DIRECTOR/director_work.json` 加 `"mode": "beginner"`，照 `docs/12` 第二節改做法。
2. 想要初衷卡：照 `BOOTSTRAP` 第 14 步跟 PO 談、寫 `DIRECTOR/BRIEF.md`；之後新工單的 `TRACES_TO` 加 B 編號。用了 `trace_id_pattern` 的，把 `B` 加進去，不然 B 編號會列在「編號格式不符」。
3. 想要選擇頁：照 `docs/12` 第四節發布 `templates/choice_page.html`。已經有自己的待決頁的，可以繼續用。

對齊初衷：
1. 幫到誰：PO 和之後所有用 DW 的人，特別是不懂技術、只想說要做什麼的使用者。PO 在 2026-11-07 描述的流程（一直聊、確認後才做、A/B 給獨立的地方選、不違背一開始的目的）。
2. Desktop：總監在 Desktop Code 分頁的 session 做；選擇頁範本用 Artifact 工具實際發布成私人頁面、用 `ArtifactData` 寫一題範例再讀回來；selftest 在本機 Python 3.9、3.11、3.12 各跑一次，發布前看 GitHub CI。
3. 服務：新初衷 8；PO 不用盯細節（3）：要選的事集中在一頁、附建議；成品要真的對（5）：每張工單對回使用者確認過的初衷卡。零成本（7）：只用標準庫和 Artifact。
4. 核心：每輪必讀文件（docs/01、03、06、08）一個位元組都沒加；Direct 工作不多步驟；一般模式的 PO 多一件事（確認初衷卡），這是初衷 8 要的；小白模式的 PO 操作變少。
5. 舊檔案和舊指令：都照樣通過。沒有 BRIEF、沒有 `mode`、沒有選擇頁的專案照舊；`trace_report` 輸出不變。

## 1.3.3 — 2026-11-07

PATCH：追溯表顯示的證據要是現在的證據。外部審查（v1.3.2 優化報告的 P1）指出：`trace_report.py` 取同一工單最新的報告，卻沒有比對工單現在的 REVISION 和雜湊，工單改到第 2 版後，表內照樣顯示第 1 版報告的 PASS；另外工單 TRACES_TO 有幾個編號，每條 AC 就被乘幾次，看起來每個需求都被每條 AC 驗證過。`gate_check --match` 本來就會擋版次和雜湊不符，所以這是顯示問題，不是判定問題。

- 過期報告：選中的報告 `ORDER:` 行的 REVISION 比工單現在舊，狀態列寫「過期：報告是 REVISION 1，工單現在是 REVISION 2（報告寫 PASS）」；比工單新寫「版次不符」；`ORDER_SHA256` 和工單現在的雜湊不同寫「過期：工單在報告之後改過」。表後新增一節「報告過期或版次不符」。沒寫這兩行的舊報告不判斷。
- 不再交叉配對：一列一條 AC。工單 AC 表可加選用的 `追溯` 欄（`gate_check.py` 認得 `追溯` / `traces`），每個編號一列，空的寫「（未指定）」，並列出 AC 追溯但 TRACES_TO 沒寫、和 TRACES_TO 寫了但沒有 AC 驗證的編號。沒有這欄、TRACES_TO 有兩個以上編號時，需求欄寫「DD-1、DD-2（工單層）」。`--decisions` 也查 AC 追溯的編號。
- 影子模式：只提示，不擋，exit code 不變；不新增必讀內容（docs/01、03、06、08 一個位元組都沒加）。說明在 `tools/README.md` 和 `templates/WORK_ORDER.md`。
- `selftest.py` 加上面各項的正反案例（1,715 → 1,724 項）；原本「選較高 REVISION 的報告」和「裁決配對」的測試，工單改成同樣是 REVISION 2，不然新規則會把報告標成版次不符。

對齊初衷：
1. 幫到誰：PO 和總監。看追溯表時，舊報告的 PASS 不會被當成現在的結果；一個需求被哪幾條 AC 驗證，看得出來，不再被交叉配對灌水。
2. Desktop：總監在 Desktop Code 分頁的 session 做；selftest 1,724/1,724 在本機 Python 3.9、3.11、3.12 各跑一次，發布前看 GitHub CI。
3. 服務：PO 不用盯細節（3）：表上的狀態就是現在的狀態。省額度（2）：不用為了確認是不是舊報告再去翻檔案。零成本（7）：只用標準庫。
4. 核心：每輪必讀文件不變；判定仍由 `gate_check --match` 做，追溯表只提示。Direct 不多步驟，工單不加必填欄。
5. 舊檔案和舊指令：都照樣通過。沒有 `追溯` 欄的工單照舊；TRACES_TO 只有一個編號時輸出和以前一樣；改變的只有過期報告的狀態列文字和多編號工單的列數。

## 1.3.2 — 2026-11-07

PATCH：1.3.0 和 1.3.1 在 GitHub CI 的 Python 3.9 上 selftest 都沒過（3 項），當時發布前沒看 CI。

- 原因：`status_gen.py` 的 `audit.globs` 含 `*`，程式用 `Path.resolve()` 轉絕對路徑；runner 上的 Windows Python 3.9 遇到萬用字元，會丟 `WinError 123`。本機較新的 3.9.25 不會，所以本機三版都過。
- 修正：改用 `os.path.abspath(os.path.join(...))` 轉換，不碰檔案系統。
- 發布流程（docs/07 新增一節）：合併前先看 `gh pr checks`，CI 全綠才合併、才打 tag。本機三版通過不能取代 CI。

對齊初衷：
1. 幫到誰：PO 和所有使用 DW 的人。CI 綠的才是能用的版本，PO 不必再發現「發布沒過」。
2. Desktop：總監在 Desktop Code 分頁的 session 修；本機 py3.11 selftest，CI 跑 py3.9、py3.12。
3. 服務：PO 不用盯細節（3）：發布前看 CI 變成固定一步。零成本（7）：只用標準庫。
4. 核心：每輪必讀文件不變；`docs/07` 加一節發布前看 CI。
5. 舊檔案和舊指令：都照樣通過，沒有新選項。

## 1.3.1 — 2026-11-07

核准就執行：防護改成預設只提醒。PO 在對話裡同意的 push，被 1.3.0 的 hook_guard 照樣擋下，只能先拆 hook 才推得出去；裝了 hook 的工作線連該做的事都不敢做（L-045）。PO 說的是「不是讓你上保險，不是讓你什麼都不敢做」：防護是安全帶，不是剎車。版本號照總監工單定為 1.3.1；照本檔政策，新選項（`--guard-mode`、`--by-session`）本來算 MINOR，預設行為從擋改成提醒是放寬，舊設定不會變成不通過。

- `hook_guard.py --mode remind|ask|block`：
  - `remind`（預設）：標出的指令照跑（exit 0），stdout 一行 JSON：`systemMessage` 給使用者、`additionalContext` 給模型，註明「只是提醒；使用者已在對話裡核准就直接做、不要再問」。
  - `ask`：回 `permissionDecision: "ask"`，交給使用者當場決定。
  - `block`：明確 opt-in 的嚴格模式，exit 2，就是 1.3.0 以前的行為。
  - 暫停旗標是人明確設下的停止，每個模式都擋。機密規則（G50–G52：讀 `.env`、`~/.ssh`、`gh auth token` 等，類別 `secret`）的 deny 也是每個模式都擋（exit 2）：讀機密不在「PO 核准就執行」的範圍，1.3.0 也擋，不能退化（總監裁定）。自動暫停和 `--review` 只在 block 模式作用。動作紀錄的 `result.status` 多了 `remind`。
  - docstring 刪掉「PO 核准的 push 由 PO 自己執行，或先移除 hook」那句；正式路徑是使用者核准後 AI 直接執行，不必拆設定。
- 引號和 here-document 裡的字不算指令（L-044）。`cat <<'EOF' ... EOF`、`<<-`、不加引號的 `EOF` 的內容是資料；不加引號時內容裡的 `$(...)` 和反引號照樣會執行，照樣檢查；找不到結尾行的照原文檢查；`<<<` 和 `$((1<<2))` 不是 here-document。
- `setup_project_settings.py --guard-mode remind|ask|block`（設定檔 `guard_mode`）：預設 remind，指令不加 `--mode`；ask / block 在指令加 `--mode X`；沒給時沿用已裝項目的模式。規則權限跟著模式：block 照舊寫 `permissions.deny` / `ask`，ask 全部寫進 `permissions.ask`，remind 只寫機密規則（G50）的 `permissions.deny`（ask 模式的 G50 也留在 deny），其他規則權限從清單拿掉（不然 Claude Code 照樣擋），使用者自己加的不動。hook 測試依模式要得到 `2` / `ask` / `remind`。`templates/settings.runtime-guard.json` 改成 remind 的樣子（`permissions` 只有 G50 的 deny）。
- `doctor.py`：hook_guard 那行寫出模式；清單裡還留著這個模式不要的規則權限 → MISSING（那條照樣會擋）。
- `guard_rules.json` G02（push）、G10 / G11（刪除）、G20 / G21（對外發布、送出，含 `gh pr merge`）的理由改成「PO 在對話裡核准了就執行，沒核准才回報」；不再寫「由 PO 自己執行」或「改成回報」。
- `usage_mix.py`：
  - 原本 `shell_other` 拆成 `file_ops`（cat、sed、cp、mv、mkdir、rm、echo、Copy-Item 等）、`shell_search`（grep、rg、findstr、Select-String）、`build`（make、cmake、msbuild、dotnet、cargo、npm、gcc、pip 等）、`sys_query`（程序、版本、環境變數、網路）；git 原本就是 `git`。
  - python 執行（`python_other`）也認得 `py -3`、`pytest`、`uv run` 和直接跑 `.py`。
  - `build` 和 `python_other` 算實際動手，其他算讀和查。
  - 新的 `--patterns` 鍵：`python`、`build`、`shell_search`、`file_ops`、`sys_query`。
  - `--by-session`：每個 session 一行，列出佔比、呼叫數、等價量、五大類比例和花最多的五個細類。
- 文件：
  - README、`docs/04`、`docs/05` 加一節「防護是安全帶，不是剎車」：使用者核准就執行，已核准的事不重問，阻擋只留給明確 opt-in。
  - README 的防護表、`docs/08` 的 hook 那句、`tools/README.md` 改成依模式說明。
  - `docs/10` 加第 45–47 條（L-043 設定只從啟動資料夾讀、L-044 here-document 誤判、L-045 阻擋型防護卡住已核准的動作）。
- `selftest.py` 加上面各項的正反案例（1,648 → 1,714 項）。

對齊初衷：
1. 幫到誰：PO 和每條工作線。PO 核准的事 AI 直接做，PO 不用自己跑、不用拆設定、不用被重問；工作線不會因為裝了防護就不敢動手。總監看 `usage_mix --by-session`，就知道每條線的額度花在哪一種 shell 指令上。
2. Desktop：在 Desktop Code 分頁的 worker session 做，只用 DW 自己的 selftest 和合成的 hook 輸入實測；`usage_mix` 拆分前後對這台電腦 11 月的紀錄各跑一次。selftest 1,714/1,714，在 Python 3.9、3.11、3.12 各跑一次。沒有在真的 Claude Code session 裡觀察提醒的顯示方式（NOT_VERIFIED：remind 的 JSON 欄位照官方 hook 文件寫）。
3. 服務：PO 不用盯細節（3）：核准一次就做完，不再為同一件事被問兩次。省額度（2）：少掉重問、拆設定、重推的往返；`usage_mix` 看得到 shell 指令花在哪。零成本（7）：只用標準庫，沒有下載。
4. 核心：每輪必讀 `docs/08` 只改一句（仍在 `MUST_READ_LIMIT` 以內），規則本身不變：push、刪除、付費仍要 PO 核准，核准仍是一次一件。改的是防護不再把已核准的事擋下來。Direct 不多步驟。
5. 舊檔案和舊指令：都照樣通過。舊的 hook 項目沒有 `--mode`，複製新 `tools/` 之後就是提醒模式；要維持擋下見遷移第 2 步。

遷移：
1. 把 `tools/` 整個重新複製到 `DIRECTOR/tools/`。之後舊的 hook 項目（沒有 `--mode`）就是提醒模式。
2. 重跑原本的 `setup_project_settings.py ... --apply`（不加 `--guard-mode` 就是 remind），把舊安裝留下的 `permissions.deny` / `ask` 規則權限拿掉；不重跑，doctor 會報 MISSING，那些規則照樣由 Claude Code 擋。真的要維持擋下（例如沒有人看的無人值守線），改成 `--guard-mode block --apply`。不要預設把 block 裝到工作線。
3. 在每個 session 的**啟動資料夾**重跑（L-043）；改完新開 session，跑 `doctor.py` 看 hook_guard 那行的 `mode`。

沒做：
- 沒有「這一次 PO 已核准」的單次放行旗標：remind 模式本來就照跑，ask 模式由使用者當場點頭，block 模式要換模式。

## 1.3.0 — 2026-11-07

用量結構：量出額度花在哪一類動作，對照門檻（讀和查 ≤ 30%、實際動手 ≥ 30%），並用實測回答「開新 session 划不划算」。另外把一週現場回報的 21 條教訓（L-022 到 L-042）做成工具和規則。全部是新工具、新選項和選用欄位，不加參數時舊行為不變，舊檔案照樣通過，照本檔政策是 MINOR。

- `usage_mix.py`：讀 `~/.claude/projects` 的對話紀錄（含 subagent），每次呼叫算額度等價量（輸入 1、快取寫入 1.25、快取讀取 0.1、輸出 5），平分給它選的工具呼叫，歸成五大類：讀和查、協調、看圖與審查、實際動手、等待。同一個 `message.id` 拆成幾行的先合併（L-035），分叉或續接的 session 重複的只算一次。`--check` 沒達到門檻 exit 1。RESTART 行列出新 session 的起步成本、依上下文大小的單價和損益兩平點。專案自己的字放 `--patterns` 檔，工具裡只有通用的字。
- `status_gen.py`：替每條工作線產生一支只讀、只用標準庫、最多 60 行的 `status.py`（log 尾段、雜湊、磁碟 GiB、git、最新輸出；L-042）。總監版（`templates/status_director.json`）再加待決頁計數、未結案工單、未送出訊息、最近 1 小時的動作紀錄和常駐程序。
- `round_check.py`：RESUME_STATE 的 `FIX_ROUNDS:`。從第 4 輪起，每做完一組 3 輪都要有根因研究，寫 `WHERE` / `ALTERNATIVES` / `DECISION`（L-032）。
- `gate_check.py --test-request`：TEST REQUEST 每個欄位都要填；單位要寫 GiB，不能寫 GB；擷取量和時長要對得上；寫入量要涵蓋 build、擷取和快取；時長不能超過上限（L-030、L-031、L-033）。`templates/TEST_REQUEST.md` 加 `BUILD_GB`、`CAPTURE`、`CACHE_GB`、`DURATION`。
- `poll_hint.py`：PostToolUse hook。同一個 session 10 分鐘內第 3 次讀同一份 log 時，提示「等完成通知」，只提示、不擋（L-041）。`report` 從動作紀錄算各 session 讀 log 的次數，給總監寫週報用。
- `hook_guard.py --sessions <檔>`：從同一個資料夾啟動的 session 共用一份 settings，所以改依 hook 輸入的 `session_id` 選 director / worker / cleaner。`protected` 列的路徑任何角色都不能刪或搬（L-023、L-026）。`setup_project_settings.py --session-map` 負責安裝。
- `doctor.py`：settings 只從啟動資料夾讀。doctor 依對話紀錄數出最近 30 天各 worktree 啟動過幾個 session，有防護卻沒人從那裡啟動，報 `settings unread`；從沒防護的 worktree 啟動，報 `WARN launch folder unguarded`。也檢查 sessions 檔的權限。
- `report_vs_audit.py`：用動作紀錄核對 TASK REPORT 說跑過的指令，包括 `RAN:` 行，以及 TESTS / EVIDENCE / DONE 裡的 selftest、Unity、Blender、雜湊檢查：有沒有跑、exit 對不對、時間對不對。紀錄的雜湊鏈斷了算 FAIL。`templates/TASK_REPORT.md` 加選用的 `SESSION_ID:` 和 `RAN:`。
- 文件：
  - `docs/04` 加「用量結構」一節，含門檻、量法和這一週的比例，以及「開新 session 划不划算」實測表。實測結論：重開的起步成本從來回收不了，所以撤回「過 gate 就換新 session」，改成「不為了縮上下文換新 session，交給壓縮」（L-036）。`docs/01`、`docs/11`、README、`templates/CLAUDE_PROJECT_SECTION.md` 一起改。
  - `docs/02`、`docs/07`、`docs/06b` 補上：同一輪等 GO（L-029）、用事件條件代替固定時間（L-024）、run script 不設預設設定（L-025）、修正輪數成組計算、狀態腳本、session 對照表和啟動資料夾。
  - `docs/10` 加第 24–44 條。第 3、18 條註明「換新 session」已撤回。
  - `tools/README.md` 補上新工具。
- `selftest.py` 加上面各項的正反案例（1,480 → 1,648 項）。

對齊初衷：
1. 幫到誰：總監和 PO。總監要知道額度是不是花在實際動手上，也要知道 worker 報告說跑過的指令是不是真的跑過；PO 不用自己看 log 就能知道每條線的狀態。21 條教訓都來自一週的現場回報。
2. Desktop：在 Desktop Code 分頁的 worker session 做，只用 DW 自己的小工單和 selftest 實測。`usage_mix` 對這台電腦一週的紀錄跑過；`status_gen` 產生的 DW 版 `status.py` 跑出 16 行。總監版用的是範本裡的佔位路徑，真實路徑要總監填。`report_vs_audit` 和 `poll_hint report` 只用合成的動作紀錄測過。selftest 1,648/1,648，在 Python 3.9、3.11、3.12 各跑一次。
3. 服務：省額度（2）：先量出花在哪，再談怎麼省；撤回一條實測後證明更貴的規則。PO 不用盯細節（3）：`status.py` 一頁看完一條線；`report_vs_audit` 替總監核對報告。成品要真的對（5）：報告說跑過，就要在動作紀錄裡找得到。零成本（7）：只用標準庫，沒有下載。
4. 核心：每輪必讀從 12,392 降到 12,333 bytes。`docs/01` 的規則改了一句：「上下文長了交給壓縮」取代「過 gate 換新 session」。核心 3「上下文要短」仍然靠壓縮門檻做到；實測顯示，換新 session 起步就要讀回大約 100K，比留著原 session 繼續做更貴。Direct 不多步驟，新工具都是選用的。
5. 舊檔案和舊指令：都照樣通過。新欄位（`FIX_ROUNDS`、TEST REQUEST 的四個欄位、`SESSION_ID`、`RAN`）只有用到對應的新工具或新選項時才檢查。

遷移：
1. 把 `tools/` 整個重新複製到 `DIRECTOR/tools/`。
2. 要用 session 對照表時，從 `templates/guard_sessions.json` 複製一份，填入 `session_id`，再重跑 `setup_project_settings.py --hooks --rules --session-map <檔> --apply`。hook 輸入只有 `session_id`，沒有 session 名稱。
3. 要用 `poll_hint` 時，在專案的 `.claude/settings.local.json` 加 PostToolUse hook（`tools/README.md`）。
4. 總監版 `status.py`：從 `templates/status_director.json` 複製一份，把路徑改成專案自己的，再跑 `status_gen.py --config`。
5. 原本照「過 gate 換新 session」做的工作線，改成留在原 session，交給自動壓縮。

沒做：
- `report_vs_audit` 和 `poll_hint report` 沒有拿現場的動作紀錄跑過，只用合成紀錄測過。
- hook 輸入沒有 session 名稱，`--sessions` 只能依 `session_id` 判斷。
- L-023（刪除前的檢查）寫在 `docs/06b`，沒有寫進每輪必讀的 `docs/08`，以免必讀檔變大。
- `usage_mix` 讀的對話紀錄格式不是官方介面，改版後可能讀不到；讀不到時印 UNKNOWN。

## 1.2.0 — 2026-11-07

容器 worker 的三個已知缺口補上：每個 worker 有自己的 clone，碰不到原 repo 的 ref（K1）；容器裡只解析白名單名稱（DNS）；同一個 repo 開幾個容器 worker，動作紀錄都各寫各的（K6）。舊的 `--git-common` 保留一版，只印 WARN、doctor 報 NOT_ENFORCED，舊指令照樣能跑，照本檔政策是 MINOR。

- `tools/container/worker_clone.sh`（K1）：
  - `create --repo --base --branch --dir`：做一份完整的 clone（`--no-local`，沒有 hardlink 和 alternates），只留一條分支，沒有 remote 和 tag，`.git/config` 重寫、`.git/hooks` 清空，裡面沒有任何東西指回原 repo。`--dir` 必填、沒有預設，而且不能已經存在；建議放 WSL 的 ext4。
  - `collect --repo --branch --dir --name`：在離線、沒有 capability、clone 唯讀掛載的拋棄式容器裡打包那一條分支，再交給 `import`。
  - `import`：bundle 要剛好一個 ref `refs/heads/<分支>`，過 `git bundle verify`，objects 先在隔離 repo 過 `index-pack --strict` 和 `fsck --strict`，tip 要是 commit，才複製進原 repo 並設 `refs/dw-workers/<名稱>/<分支>`。原 repo 的其他 ref 一律不動。
  - worker 不能 push，由總監 `collect`。
- `run_worker.sh --clone <資料夾> --name <名稱>`：`/work` 是 worker 自己的 clone，`.git/config` 和 `.git/hooks` 另外唯讀蓋上，原 repo 不掛進容器。`--git-common` 印 `WARN K1`，2.0 拿掉。容器多設 `DW_WORKER_NAME` 和 `DW_GIT_MODE`（`clone` / `shared`）。
- 容器 DNS：`tools/container/dns_allow.py`（只用標準庫）以使用者 `dwdns` 在容器裡跑，沒有 capability。它只回答白名單名稱的 A / AAAA：其他名稱回 NXDOMAIN，其他型別回 REFUSED，送上游的查詢重新組過（新的隨機 ID、名稱轉小寫）。
  - 防火牆只讓 `dwdns` 連 `DW_DNS_UPSTREAM` 的 53；`127.0.0.1` 的 53 轉到它，其他位址的 53 一律拒絕。沒有關閉開關。
  - 名稱清單是 `--allow-file`（預設 `tools/container/dns_allow.txt`，只有 `api.anthropic.com`），加上 `--login`、`--allow`。`*.` 開頭的名稱只解析、不開 443。不合法的名稱或空清單 exit 2。
  - 上游是 `DW_DNS_UPSTREAM`，沒設就用主機 `/etc/resolv.conf` 裡不是 `127.x` 的 IPv4。
- 動作紀錄（K6）：`audit_log.py` 的路徑可寫 `{worktree}` 和 `{container}`。`{worktree}` 取 `DW_WORKER_NAME`，`{container}` 在 hook 執行時換成容器 ID 前 12 碼（容器外是 `host`），其他 `{名稱}` 一律報錯。`setup_project_settings.py --runtime-guard` 的預設改成 `<git common dir>/director-audit/{worktree}-{container}.jsonl`，每份各自一條鏈。
- `doctor.py`：
  - `--probe` 在容器裡查六項，多了 `example.com` 解析不到（DNS 白名單）和 `.git` 是 worker 自己的（K1）。
  - `DW_GIT_MODE=shared` 或 linked worktree 在容器裡，不加 `--probe` 也報 isolation NOT_ENFORCED（K1 shared .git）。
  - `worker_clone.sh` 做的 clone，`worktree` 一項報 ENFORCED（the worker's own clone）。
- README 的安全表加上 K1 和 DNS 兩列，缺口表改寫；`tools/README.md` 的 container 一節改成 clone 的流程，補上 1.2.0 實測和 K2 速度數字；`docs/11` 的容器 worker 開法改成 `create`、`--clone`、`collect`。
- `selftest.py` 加上面各項的正反案例（1,344 → 1,480 項），其中惡意 bundle 12 種都拒收，拒收後原 repo 的 ref 和 objects 都不變。

對齊初衷：
1. 幫到誰：總監。1.1.0 容器 worker 的三個缺口是總監的對抗測試找到的：worker 能改別的分支和 tag、能把資料藏在 DNS 查詢裡送出、兩個 worker 的紀錄寫進同一份。每個缺口都先在拋棄式 clone 上重現，再修，再用容器實測。
2. Desktop：在 Desktop Code 分頁的 worker session 做，全部在 WSL docker 的拋棄式 clone 上實測，沒掛真正的 repo。結果：K1 9/9、DNS 20/20、doctor 8/8；selftest 1,480/1,480，在 Python 3.9、3.11、3.12 各跑一次。容器登入（C6）、真實工單（C7）和登入後的 doctor（C8b）還沒做，要等 PO 登入。
3. 服務：PO 不用盯細節（3）：worker 弄壞的只會是它自己的 clone，總監只收一條分支。成品要真的對（5）：doctor 照實報，`--git-common` 報 NOT_ENFORCED。零成本（7）：只用標準庫和已有的 docker image，沒有下載。
4. 核心：每輪必讀不變；Direct 不多步驟。容器 worker 多兩個指令（`create` 和 `collect`），由總監執行，PO 不多操作。
5. 舊檔案和舊指令：`--git-common` 照樣能跑，多印一行 WARN，doctor 從 ENFORCED 變成 NOT_ENFORCED（設計如此）。1.1.0 裝的 `{worktree}.jsonl` 照舊能用。

遷移：
1. 把 `tools/` 整個重新複製到 `DIRECTOR/tools/`，在 WSL 裡 `docker build -t dw-worker:1.2.0 tools/container`。
2. 容器 worker 改用 `worker_clone.sh create` → `run_worker.sh --clone` → `worker_clone.sh collect`（`tools/README.md` 的 container 一節）。驗收用 `git rev-parse refs/dw-workers/<名稱>/<分支>` 取候選 commit。
3. 動作紀錄要換成新檔名：重跑 `setup_project_settings.py --runtime-guard ... --apply`。舊檔留著不動。
4. 主機 `/etc/resolv.conf` 只有 `127.x` 時（例如 systemd-resolved），開容器前設 `DW_DNS_UPSTREAM`，否則 `run_worker.sh` exit 2。

沒做：
- 容器登入（C6）、真實工單試跑（C7）、登入後在容器裡跑 doctor（C8b）：要 PO 用 account B 登入。
- DNS 剩下的路：白名單名稱的查詢仍會到上游（看得到名稱、型別、時間）；查詢時間點可當很慢的隱密通道；443 的 IP 只在開容器時解析一次。
- `--git-common` 這版沒拿掉（2.0 拿掉）；`--dns-open` 之類的關閉開關不做，要另提案。
- 1.1.0「沒做」裡的 DNS、K1、K6 三項這版做了；那段是當時的紀錄，不改。

## 1.1.0 — 2026-11-07

執行期防護：worker 的每個工具呼叫先過規則檔，危險動作擋下或等人點頭，機密不讀、輸出遮罩，每個動作記進可驗證的紀錄，可以一鍵暫停；`doctor.py` 照實報哪些真的生效。另提供在 WSL docker 容器裡跑 worker 的腳本。全部是新工具和選項，不加參數時舊行為不變，照本檔政策是 MINOR。這是防手滑，不是安全邊界（README「執行期防護」一節）。

- `hook_guard.py --rules tools/guard_rules.json --profile worker|director`：每個工具呼叫比對規則檔（shell 的 argv，含 wrapper 和 `bash -c` / `cmd /c` / `powershell -c`；Write / Edit 的路徑 glob；MCP 的動作字，get/list/read/search/query/status 一律不擋）。deny 是 exit 2，ask 回 PreToolUse 的 ask JSON；取最嚴的結果，同級取最小 ID，規則順序不影響結果。規則檔壞了 exit 1。內建 G00 保護規則檔和 `hook_guard.py` 本身（含 Bash / PowerShell 的寫入、`sed -i`、重導向）。`setup_project_settings.py --guard-profile` 裝 matcher `*` 的 hook，並把規則寫進 `permissions.deny` / `permissions.ask`。
- 規則：G02 擋 `git send-pack`、`http-push`、`git-*` 執行檔和設定 alias（`-c alias.*=`、`--config-env=alias.*`、`git config alias.*`）；G40 擋 Write / Edit 和 shell 寫入（`sed -i`、`tee`、`cp` 目的地、`Set-Content`、`>`、`[IO.File]::Write*`）設定檔、憑證、CLAUDE.md、`.mcp.json`；重導向目標從原始指令行讀，`{}>` 這類寫法藏不住。
- 機密：G50 擋讀憑證檔（Read / Grep / Glob 和讀檔指令，含 Windows 的 `%APPDATA%/GitHub CLI/hosts.yml`），G51 擋印出環境變數或機密變數，G52 擋印 token 的指令。`secret_mask.py` 把 key、token、JWT、bearer、URL 密碼和機密賦值遮成 `[MASKED:種類]`，`--check` 只列種類。
- 暫停：`pause_ctl.py on|off|status` 寫或刪 `DIRECTOR/PAUSE`，記 `PAUSE` 行進 `DIRECTOR_LOG.md`；`procs` 依 CPU 變化列出程序樹裡還在跑的 PID，從不結束程序。`hook_guard --pause-flag` 暫停時只放行規則檔 `pause` 段列的讀取和回報動作；allowlist 裡的 shell 行有輸出重導向就不放行。worker 600 秒內 5 次 deny 自動暫停（總監不開），`pause_ctl.py off` 解除。
- 動作紀錄：`audit_log.py` 當 PostToolUse / PostToolUseFailure hook，每個工具呼叫寫一行 JSONL（輸入遮罩後取 500 字，輸出只記 sha256 和長度），前後雜湊串成鏈；`verify` 找第一個斷點，可用 `DIRECTOR_LOG.md` 已 commit 的錨點比對；`head` 印 `AUDIT_HEAD`，`cite` 印給 TASK_REPORT 的 `AUDIT_RANGE`。`hook_guard --audit` 另記 deny / ask / 暫停的決定。
- `hook_guard --review`（預設關）：規則分類是 push、delete、send、config 的 ask，先給 `claude -p`（無工具、無 hook）看遮罩後的輸入；只有回 block 才把 ask 改成 deny，其他回答、逾時、錯誤一律維持 ask。只會多擋。
- `doctor.py`：實際生效的 claude 版本和 PATH 上每一個 claude、合併後的設定層、實跑一次 hook_guard、`audit_log verify`、permissions、子程序環境清洗、隔離（`--probe` 查四項，只印憑證類變數的名稱）、worktree。每項標 ENFORCED / CONFIGURED_NOT_VERIFIED / NOT_ENFORCED / MISSING。
- `setup_project_settings.py --runtime-guard`：一次寫入 worker profile、`--pause-flag`、動作紀錄（預設放 git common dir 下）和 `CLAUDE_CODE_SUBPROCESS_ENV_SCRUB=1`；`templates/settings.runtime-guard.json` 是同一組的範本，selftest 檢查兩者相同。hook 實測不帶 `--pause-flag`、`--audit`、`--review`，測試的 deny 不會算進真 worker 的自動暫停。
- `tools/container/`：Dockerfile（base 以 digest 鎖定、Claude Code 鎖版本、不自動更新）、entrypoint（以 root 設防火牆後 `setpriv` 成 `dw`，丟掉所有 capability、no_new_privs）、`init_firewall.sh`（只放行 `DW_ALLOW_DOMAINS` 名稱的 443，啟動時解析；IPv6 全擋）、`run_worker.sh`（worktree 可寫、DIRECTOR 唯讀、`.git` 的 `hooks/`、`config`、`worktrees/` 唯讀，不設 GIT_DIR，`gc.auto=0`）。
- README 新增「執行期防護：哪些真的擋、哪些只是提醒」一節；`docs/10` 加第 23 條（只印環境變數名稱，不印值）；`docs/11` 補容器 worker 的開法。
- `selftest.py` 加上面各項的正反案例（524 → 1,326 項）。
- 修正：Python 3.9 相容。`Path.write_text(newline=)` 要 3.10，3.9 的自動暫停會崩潰；四處改用 `open(..., newline="\n")`，selftest 靜態掃 `tools/*.py` 不得再出現。

對齊初衷：
1. 幫到誰：worker 在 bypass 模式下能做的事太多，PO 看不到它做了什麼。批次 1 交付後總監的對抗測試找到的繞路（git alias、send-pack、shell 寫規則檔、Windows 的 gh hosts.yml、暫停中的重導向、`{}>`）先重現才修，修完重跑。
2. Desktop：在 Desktop Code 分頁的 worker session 實作，Python 3.11 跑 selftest 1,326/1,326。容器在 WSL docker 的拋棄式 clone 上實測：繞路探測 35/35 擋下，容器裡 selftest 1,304/1,304（Windows 專屬案例 SKIP），doctor 在 linked worktree 報 enforced=5、not_enforced=0。`--review` 只用假的 claude 測過、Monitor 沒有實際取樣，兩項 NOT_VERIFIED；容器登入（C6）和真實工單（C7）還沒做。
3. 服務：PO 不用盯細節（3）：危險動作擋下或等人點頭，事後有可驗證的紀錄。成品要真的對（5）：doctor 照實報，沒生效的不說生效。零成本（7）：只用標準函式庫；容器只用免費的 docker 和公開 image。
4. 核心：每輪必讀不變。Direct 不多步驟：全部是選用參數。PO 不多操作：容器第一次 `/login` 要 PO 做一次。
5. 舊檔案和舊指令：不加新參數時輸出不變，已通過的不會變不通過。裝了 `--runtime-guard` 的 worker 會被擋下以前放行的動作（設計如此）。

遷移：
1. 把 `tools/` 整個重新複製到 `DIRECTOR/tools/`。
2. 要用執行期防護：`setup_project_settings.py --runtime-guard --protect-director <DIRECTOR> --director-worktree <總監的 worktree> --apply`，再在 worker 資料夾跑 `tools/doctor.py`。原生 Windows 上隔離一項永遠是 NOT_ENFORCED，所以 doctor 一定 exit 1。
3. 要在容器裡跑 worker：照 `tools/README.md` 的 container 一節在 WSL 裡 build 和開；同一個 repo 一次只開一個容器 worker（K6）。

沒做：
- 容器登入（C6，要 PO 用 account B 做第一次 `/login`）和真實工單試跑（C7）。
- `--review` 和 Monitor 的指令沒有實際取樣，NOT_VERIFIED。
- WSL2 sandbox 範本拿掉（要另裝 bubblewrap 和 socat 才能實測）；依使用者決定不啟用 `blockWritesOutsideWorkingDirectories`、不縮小 gh token scope。
- 容器的 DNS 對 resolver 放行，資料能藏在 DNS 查詢送出；這版沒有白名單 resolver。
- 容器裡 `.git` 除了 `hooks/`、`config`、`worktrees/` 都可寫（K1）：worker 能動別的 branch 的 ref 和 tag，總監用 `git rev-parse` 取候選。容器裡不能 `git worktree add`，有別的 worktree 時 `git gc` exit 128。
- 容器的動作紀錄一律叫 `work.jsonl`，同 repo 兩個容器 worker 會撞（K6）。
- 0.12.0「沒做」裡的 `doctor` 指令這版做了；那段是當時的紀錄，不改。

## 1.0.0 — 2026-11-06

正式版。程式、規則和遷移步驟都與 1.0.0-rc.1 相同，只改版號（`VERSION`）。Owner 2026-11-06 確認發布。從 0.12.x 升級照下方 1.0.0-rc.1 段的「遷移」做。

對齊初衷：沒有新的規則或工具，初衷和核心的對照與 1.0.0-rc.1 段相同。

## 1.0.0-rc.1 — 2026-11-06

把 Strict 的證據鏈綁在一個候選 commit 上，讓重跑只執行總監核准的檢查，並讓工單版次和 Git 狀態對得上。另外把每輪必讀文件縮小 1,025 bytes。

版本：已經通過的 Strict 審查和舊指令會變成不通過（「對齊初衷」第 5 題、遷移），照本檔政策是 MAJOR。Owner 2026-11-06 定為 1.0.0-rc.1；打 tag 和發布由總監獨立重跑後再做。原本寫成 0.13.0 的段落沒有發行過，併進這一段。

- `evidence_record.py verify --rerun` 改成跑工單 `CHECKS:` 裡核准的指令（JSON 字串陣列，不經 shell，工單雜湊包含它，所以派工時的 `DISPATCH` 行已鎖住）。要給 `--order`、`--dispatch-log`、`--repo`、`--candidate`，少一個就 `NOT_RUN`、exit 2。工單雜湊和版次要等於最新的 `DISPATCH` 行，repo 的 HEAD 要等於候選 commit 而且工作樹乾淨。紀錄的指令不同、或不是在候選 commit 記的，都是 `MISMATCH`。舊行為改名 `--rerun-recorded`，結論寫 `test=recorded-command-passed source=record`，絕不印 `test=passed`。
- `evidence_record.py`：欄位型別不對（例如 `artifacts=42`、`command=[1]`）印 `NOT_RUN not an evidence record`、exit 2，不再丟 traceback（`gate_check.py` 也一樣）。
- `gate_check.py --order` 查 `CHECKS:` 格式；Strict 工單有 AUTO 條件卻沒有 CHECKS 只提示。`--match --evidence-dir` 時紀錄的指令要和核准的指令相同（Strict 失敗、Standard 提示）。
- `gate_check.py --match` 新增 `--candidate <40 位>`。Strict 工單少了 `--dispatch-log`、`--candidate`、有 AUTO 列填 PASS 卻沒給 `--evidence-dir`、報告 HEAD 不是完整 40 位、證據是舊紀錄或沒有 git HEAD、紀錄或報告的 HEAD 不等於候選 commit，都失敗。Standard 和 Direct 給了 `--candidate` 才比對。
- 版次：`DISPATCH` 的 `rev=` 要等於工單的 REVISION；報告 `ORDER:` 行的 REVISION 要等於工單（沒寫：Strict 失敗、Standard 提示）。`templates/GATE_VERDICT.md` 加 `ORDER:` 和 `CANDIDATE_HEAD:` 兩行。`trace_report.py` 的裁決欄只放和選中報告同版次的裁決，對不到版次或 HEAD 的列在「裁決對不到報告版次」。
- `trace_report.py --decisions 檔案`（選用，可重複）：列出 TRACES_TO 寫了卻不在需求或決定檔裡的編號，以及沒有任何工單追溯的需求。
- `scope_check.py` 看四種 Git 狀態的聯集：已 commit、已暫存、未暫存、沒被忽略的新檔。已 commit 或已暫存、之後在工作樹改回原樣的修改也看得到。結論行上面多一行 `STATES: committed=n staged=n unstaged=n untracked=n`；結論行格式不變。
- 工單可加選用的 `REQUIRED_CHANGES:` 清單：`scope_check.py` 對每條沒對到改動的 glob 印 `MISSING`、判越界，結論行多 ` missing=n`（沒有這個清單，輸出和以前一樣）。`gate_check.py --order` 查每條都在 SCOPE 裡、不在 FORBIDDEN 裡。
- 每輪必讀文件 13,417 → 12,392 bytes（LF，−1,025），分兩件事：
  - 搬理由：docs/01、03、06、08「為什麼」段裡純理由的 8 條，原文逐字搬到 `docs/10` 的「每輪必讀規則的理由」。有規範句的條目留在原處，每份留一行 `- 其他理由見 docs/10。`。
  - 欄位引用範本：docs/06 的 RESUME_STATE 欄位清單改成「照 `templates/RESUME_STATE.md` 逐欄寫齊」（範本已逐欄列出）。IN_FLIGHT 的最小欄位（背景程序的 PID、啟動時間、輸出檔、完成判定，以及計時器和等待程序）仍寫在 docs/06 本身。
  - 「## 規則」段其他部分逐位元組不變。`MUST_READ_LIMIT` 降到 12,392。
- `docs/11`：Strict 工單的規格審查（`SPEC_REVIEW`）在放上 PO 待決頁之前做完；PO 說「開」的那一輪只寫 `DISPATCH` 行和開 worker。`docs/02`、`templates/SPEC_REVIEW.md` 同步。
- `setup_project_settings.py --hooks --protect-director <DIRECTOR> [--director-worktree <總監的 worktree>]`（或 config 的 `protect_director`、`director_worktree`）：worker 的 hook matcher 改成 `Bash|PowerShell|Write|Edit`，`hook_guard.py --protect` 擋 Write / Edit 改 `orders/` 和 `DIRECTOR_LOG.md`（處理相對路徑、大小寫、`..`、junction、8.3 短檔名）。總監自己的 worktree 維持舊項目。舊的 hook_guard 項目在 `--apply` 時就地換掉，不重複追加。不加 `--protect-director` 和 v0.12 完全相同。這只是防手誤，不是安全隔離（限制見 `docs/11`、`tools/README.md`）。
- Codex 對抗式審查後的修正：
  - `DISPATCH` 只認整行的固定格式（前面可加 `<日期> |`，後面可加 `| <依據>`）。引文、縮排、`>` 開頭和 code fence 裡的都是資料，不算派工（R01、R01b）。`gate_check.py` 和 `evidence_record.py --rerun` 共用同一個 parser。給了 `--dispatch-log` 卻找不到這張工單的 DISPATCH 行，各治理模式都失敗。
  - 工單身分：標題 ID 和檔名 ID 要一致；工單改了 GOVERNANCE 或 ID，雜湊就對不上派工紀錄，不能自己降級（G01）。報告的 `ORDER:` 行要指這張工單（G02）；HEAD、ORDER、ORDER_SHA256、RESULT 各只能寫一次（G02b）。
  - 裁決綁工單和 commit：`--verdict` 搭 `--match` / `--candidate` 時，裁決的 `ORDER:` 行要指到比對的工單和版次，`CANDIDATE_HEAD:` 要等於候選 commit（G04）。`trace_report.py` 不顯示 CANDIDATE_HEAD 和報告 HEAD 不同的裁決，沒有可配的就寫「未配對」（G04b）。
  - 證據：Strict 只收本版讀得懂的 schema（Standard 提示），`git.dirty` 必須是 false（G03、G03a）。紀錄列出的產物重新算雜湊（相對路徑以紀錄的 cwd 為準；沒有 cwd 的舊紀錄只提示），不見或變了：Strict 失敗、Standard 提示（G03c）。
  - `verify --rerun` 由審查端自己物化候選：git 一律關掉 replace objects；有 `refs/replace/`、assume-unchanged 或 skip-worktree 的檔案就拒跑；從 git 物件把候選的 tree 寫進新的暫存資料夾（逐個 blob 驗雜湊），在那裡跑核准的檢查、算產物雜湊；跑完再讀一次 repo（HEAD、tree、狀態、標記）。核准指令的程式要是絕對路徑、候選裡的路徑或 `python`，不讓 PATH 決定（R02–R06）。
  - `scope_check.py`：三段 diff 分開取（base..HEAD、HEAD..index、index..worktree），已暫存或已 commit 的改名不再重複算成未暫存（S01）。一律 `--ignore-submodules=none`，設定擋不掉 FORBIDDEN 的 submodule（S04）。assume-unchanged / skip-worktree 的檔案拿去和 index 比雜湊，不同就算未暫存，另印一行 `FLAGGED:`（S03）。清單項目用反引號包起來就照字面讀，檔名裡的 ` #` 不會被切掉；`gate_check.py --order` 會提示沒包反引號、` #` 後面緊接著字而被切掉的項目（S02）。
  - `hook_guard.py --protect`（Windows）：去掉磁碟或 UNC 路徑的 `\\?\`、`\\.\` 字首，NTFS 資料流算檔案本身，其他裝置路徑（GLOBALROOT、volume GUID）一律擋（H01、H02）。目標或它的上層資料夾已存在時，再用檔案識別（磁碟序號＋檔案編號）和 `DIRECTOR_LOG.md`、`orders/` 底下每個項目比對，UNC 別名和既有檔案的 hardlink 也擋得到。
  - `setup_project_settings.py`：已裝的 hook_guard 指令和這份工具要寫的不是逐字相同，就是 `MISSING (hooks.PreToolUse command)`，`--apply` 換掉。項目到位後實際跑一次 hook（一筆要放行、一筆要擋，有 `--protect` 時再加一筆寫進 `orders/` 的 Write），答得不對是 `HOOK_FAIL`、exit 1（H04）。
  - `gate_check.py --preflight 報告 工單`（只讀）：舊版本做的審查要照現在的 Strict 重審前，一項一行 `LACKS` 列出缺什麼，並給補法（M01–M03，見遷移第 7 步）。
  - 證據綁工單（G03b）：`evidence_record.py run --order 工單` 把工單 ID、REVISION 和雜湊寫進紀錄的 `order` 欄；雜湊就是 `gate_check.py --hash` 印給 DISPATCH 行的那一個（同一個函式、同樣讀工單檔的位元組）。`--match --evidence-dir` 時，有綁的紀錄要和工單現在的 ID、版次、雜湊相同，或 `--dispatch-log` 有總監寫的整行 `EVIDENCE_EQUIVALENT <WO-ID> rev=<舊> sha=<舊雜湊> to rev=<新>`（和 DISPATCH 用同一套整行規則：引文、縮排、code fence、寫在 NOTE 句子裡的都不算）。沒綁的紀錄：REVISION 1 照收，印 `WARN evidence not bound to the order`；REVISION 2 以上 Strict 失敗、Standard 提示。`--preflight` 對 REVISION 2 以上沒綁的紀錄印 `LACKS`。`evidence_record.py verify --rerun` 也用同一套規則（同一個 `check_binding`）比對紀錄的 `order` 欄：Strict 工單綁錯工單、綁舊版次又沒有 EVIDENCE_EQUIVALENT 行、或 REVISION 2 以上沒綁，結論是 `MISMATCH`、exit 1；Standard 印 `~` 提示。
- `selftest.py` 加上面各項的正反案例（285 → 524 項）。

對齊初衷：
1. 幫到誰：外部稽核（Codex）和 SDD 報告指出的漏洞，先在暫存 fixture 逐項重現才修：Strict 少給旗標只出提示、`--rerun` 會執行紀錄裡被竄改的指令、`artifacts=42` 丟 traceback、DISPATCH 版次不同照收、已暫存後改回的 FORBIDDEN 修改看不到、裁決配到別版的報告。重現腳本修正前 A01–A11 是 exit 0 或 traceback，修正後是 1 或 2。第二輪 Codex 對抗式審查找到的繞道（改 GOVERNANCE 自己降級、引文裡的 DISPATCH 被當授權、別的 commit 的 PASS 裁決、用 replace refs 或 assume-unchanged 騙過重跑、用裝置路徑繞過 hook）也先用審查附的重現腳本重現，修完再跑一次。
2. Desktop：在 Desktop Code 分頁的 worker session 實作，Python 3.11 跑 selftest 全過。junction 和 8.3 短檔名案在 Windows 實跑，沒有 SKIP；一般帳號沒有建立 symlink 的權限（WinError 1314），symlink 沒測。`--protect-director` 還沒在真實 worker 資料夾裝過；`CHECKS` 和 `--candidate` 還沒在真實工單上跑過，都是 NOT_VERIFIED。
3. 服務：成品要真的對（5）：重跑只跑總監核准的檢查，證據、報告、裁決指向同一個 commit。PO 不用盯細節（3）：工具查得出版次和 Git 狀態不一致。零成本（7）：只用標準函式庫。
4. 核心：每輪必讀變小（13,417 → 12,392 bytes），規則沒有刪，理由搬到 `docs/10`。Direct 不多步驟。PO 不多操作：新參數都是總監下的。
5. 舊檔案和舊指令：可能新不通過的有四種。Strict 審查少了 `--candidate`、`--dispatch-log` 或 `--evidence-dir`；單獨寫 `verify --rerun` 沒給 `--order`（exit 2）；`scope_check.py` 看到以前漏掉的已暫存或已 commit 修改（當 bug 修，Standard 也會報）；DISPATCH 或報告的版次和工單不同。審查修正後再加四種：LOG 裡引用、縮排或放在 code fence 的 DISPATCH 不再算派工；報告 header 欄位重複；Strict 證據的 `git.dirty` 沒寫或 schema 不認得；候選裡有 assume-unchanged / skip-worktree 檔案或 `refs/replace/` 時重跑拒跑；REVISION 2 以上的 Strict 工單，證據沒用 `--order` 綁版次（G03b）。沒有 `CHECKS` 和 `REQUIRED_CHANGES` 的舊工單，`--order` 結果不變。這些照本檔政策是 MAJOR；0.x 升 MAJOR 等於 1.0，Owner 定為 1.0.0-rc.1。

遷移：
1. 把 `tools/` 整個重新複製到 `DIRECTOR/tools/`。
2. Strict 的審查指令補上三個參數：`gate_check.py --match 報告 工單 --dispatch-log DIRECTOR_LOG.md --evidence-dir 證據資料夾 --candidate <git rev-parse worker 分支>`。少一個就失敗。
3. `CHECKS:` 在 v0.13 只是建議：Strict 工單有 AUTO 條件卻沒寫，只印提示。v0.14 起會變成必要，現在就開始在工單 E 節寫。
4. `evidence_record.py verify --rerun` 改成執行工單核定的檢查：`verify 紀錄 --rerun --order 工單 --dispatch-log DIRECTOR_LOG.md --repo <候選 commit 的乾淨 worktree> --candidate <40 位>`。舊行為（跑紀錄裡寫的指令）改名 `--rerun-recorded`，不算重跑驗證。重跑會執行候選 commit 的測試碼，在 `git worktree add --detach` 開的乾淨目錄跑。
5. 報告的 `ORDER:` 行寫 REVISION；裁決加 `ORDER:` 和 `CANDIDATE_HEAD:` 兩行（`templates/GATE_VERDICT.md`）。
6. 要擋 worker 改工單：重跑 `setup_project_settings.py --hooks --protect-director <DIRECTOR> --director-worktree <總監的 worktree> --apply`，舊的 hook 項目會被換掉，裝好後印出 hook 實測結果。
7. 舊版本做的審查要照新 Strict 重審，先跑 `gate_check.py --preflight 報告 工單 --evidence-dir 證據資料夾 --dispatch-log DIRECTOR_LOG.md --repo <受信任的 checkout>`，照每行 `LACKS` 補：
   - 報告 HEAD 不是完整 40 位（M01）：在受信任的 checkout 用 `git rev-parse <短碼>` 解出完整 commit（給 `--repo` 時 preflight 直接印出），寫進新報告，舊報告留著當紀錄。解不出唯一的 commit，就請 worker 重交。
   - 只用 `--match` 比對格式不需要 `CHECKS`，舊工單照樣相容（M02）。要用核准重跑（`verify --rerun`），總監要先寫 `CHECKS:`、升 REVISION、記新的 DISPATCH 行，worker 在新版次重新收證。
   - 證據紀錄沒有 `schema`、`git.head` 不是 40 位或 `git.dirty` 不是 false（M03）：在候選 commit 用這版 `evidence_record.py` 重新收證（或 `verify --rerun`）。已結案的審查保留原檔不動。
8. `DIRECTOR_LOG.md` 的 DISPATCH 行頂格寫成一整行（`gate_check.py --hash` 印的那行）；引用、縮排、放進 code fence 的不算派工。報告和裁決的 header 欄位各寫一次。
9. 證據綁工單（G03b）：worker 收證一律加 `--order`。REVISION 2 以上的 Strict 工單，沒綁的舊證據要在候選 commit 重新收，例如：
   `python -I -X utf8 DIRECTOR/tools/evidence_record.py run --out-dir <證據資料夾> --label AC-1 --order DIRECTOR/orders/WO-001-parser.md -- python -I -m unittest tests.test_parser`
   舊版次的證據確定仍然有效時，總監改在 `DIRECTOR_LOG.md` 頂格寫一整行 `EVIDENCE_EQUIVALENT WO-001 rev=1 sha=<紀錄 order 欄的 sha> to rev=2`，不必重收。
   Codex 重現腳本的 M-C05（對照組，REVISION 2 配沒綁的紀錄）和 M-C03（同一份對照組用 `verify --rerun` 重跑，重跑本身通過，但 `--rerun` 也比對工單綁定）因此從 0 變 1：這是預期變更（G03b 優先），不是退步。

Deprecated：
- 證據未綁工單，下個 MAJOR 起必填 `--order`。現在 `evidence_record.py run` 不加 `--order` 仍可用；REVISION 1 的工單照收，但 `gate_check.py --match --evidence-dir` 會印 WARN。

沒做：
- 兄弟 repo 共用 `<上層>/DIRECTOR/director_work.json`（稽核 P1-5 / A12）：要設計 config 綁 repo 的欄位，延到 v0.14。
- hook 不擋 MultiEdit、NotebookEdit 和用 Bash / PowerShell 寫檔：延到 v0.14 評估。
- `CHECKS` 從提示改成失敗：v0.14。
- `REQUIRED_CHANGES` 對 SCOPE / FORBIDDEN 的檢查是把每一條當路徑比對，glob 對 glob 只是近似。
- `hook_guard.py --protect` 的已知限制（審查 H03、H05）：經由別名（網路磁碟、`subst`、UNC 共用）建立還不存在的 `DIRECTOR_LOG.md` 或 `orders/` 資料夾、hook 執行時目標還不存在的 junction、沒權限建立而沒測的 symlink、MultiEdit、NotebookEdit 都擋不到。真的要擋，請用作業系統的寫入權限保護 DIRECTOR 資料夾。
- 清單項目沒包反引號時，` #` 之後仍是註解（設計如此，S02）；檔名含 ` #` 請用反引號包起來。
- 派工後沒有 ACK 的閒置監看工具（`NO_ACK` 狀態）：這版只在 `docs/06b` 寫規則和三個測試案例的規格，`tools/` 沒有監看工具，延到之後的版本。

## 0.12.0 — 2026-11-06

補上審查工具查不出來或會誤報的地方：worker 改工單後重算雜湊、只有 `{"exit_code": 0}` 的證據檔、檔名排序選錯報告、沒資料時印 0、檔案被悄悄略過。版本照總監派工單定為 MINOR；會讓舊檔案不通過的項目列在「對齊初衷」第 5 題和遷移。

- `gate_check.py --match 報告 工單 --dispatch-log DIRECTOR_LOG.md`：LOG 裡 `DISPATCH <WO-ID> rev=<n> sha=<雜湊>`（`--hash` 會印好）要和工單現在的雜湊相同。worker 改了工單又重算 `ORDER_SHA256`，報告和工單仍一致，只有這條查得出來。LOG 沒有紀錄：Strict 失敗、Standard 提示、Direct 不查。
- 驗收表（工單和報告）：同一個 AC 兩列、表頭兩欄同名、某列欄數和表頭不同都失敗，不再悄悄取最後一列；反引號裡的 `|` 和 `\|` 不當成欄位分隔。
- `--evidence-dir`：證據檔要有 `evidence_record.py run` 寫的每個欄位且型別正確；沒有 `schema` 的舊紀錄照讀並提示。報告的 HEAD 要是 7 到 40 位十六進位。紀錄時有未提交改動、label 沒寫這條 AC、HEAD 不是雜湊：Strict 失敗，Standard 提示。label 可以寫多條 AC，一份紀錄給多條 AC 共用。
- `evidence_record.py verify` 分三項報告：完整性（檔案雜湊）、測試（紀錄的 exit code，加 `--rerun` 才重跑）、產物（有沒有缺）。只有 `verify --rerun` 算重跑驗證；`gate_check.py` 只讀紀錄。
- `gate_check.py --since`：找不到日期的檔案也跳過，印 `UNDATED`，最後一行另計；要查它就不加 `--since`。
- `metrics_report.py`：沒有裁決時返工印 `UNKNOWN`，沒有 `RESUMED` 行時中斷重做印 `UNKNOWN`，不再印 0。像工單卻沒算進去的檔案、`--since` 略過的和沒有日期的工單，列在文末「沒計入的檔案」。PO 介入的來源可在 `director_work.json` 設 `po_pending_files`、`po_item_pattern`、`po_open_pattern`，加 `--config`；每項的 `CREATED:` 給 `--since` 用，沒寫的照算並標 `UNDATED`。設定或規則式寫壞時印 FAIL、exit 1。
- `trace_report.py`：沒算進去的檔案列在文末。同一工單多份報告時，依 `ORDER:` 行的 REVISION、`ATTEMPT: n`、報告裡第一個日期取最新的，不看檔名；全部相同就都不取並寫明。另列每份報告和選了哪份。
- `templates/PO_PENDING.md` 加 `CREATED:`；`director_work.example.json` 加三個 `po_` 欄位（選用，`schema_version` 不變）。
- `selftest.py` 加上面各項的正反案例（共 285 項）。另一組照外部稽核的跑法同時加 `--order`、`--report`、`--match`、`--evidence-dir`：紀錄由 `evidence_record.py run` 寫出、欄位完整，每案只改壞一項（報告 HEAD、紀錄 HEAD、未提交改動、label）。Strict 每項單獨 exit 1 且只有這一條問題；Standard 下紀錄 HEAD 不符仍 exit 1，其他三項只提示。

對齊初衷：
1. 幫到誰：外部深度分析報告和總監的對抗測試找到的漏洞，在隔離 fixture 逐項重現後才修。worker 放寬或刪掉驗收條件再重算雜湊會通過（對抗測試 T7–T9）。只有 `{"exit_code": 0}` 的檔案能當證據。`report-9.md` 會蓋過 `report-10.md`。真實專案 21 份工單只算 17 份，沒有說明。沒有裁決時返工印 0。
2. Desktop：在 Desktop Code 分頁的 worker session 實作。selftest 在 Python 3.11 通過；3.9 只用 `ast` 檢查語法，實跑交給 GitHub Actions。用真實 `DIRECTOR` 資料唯讀重跑三個工具；真實專案還沒有 `DISPATCH` 紀錄，`--dispatch-log` 在真實工作上 NOT_VERIFIED。
3. 服務：成品要真的對（5）：證據要完整，工單被改查得出。PO 不用盯細節（3）：總監用工具核對，不靠讀檔猜。用數字決定規則留不留：沒資料印 UNKNOWN，不印 0。零成本（7）：只用標準函式庫。
4. 核心：每輪必讀不變（13,417 / 13,428 bytes）。Direct 不多步驟（`--dispatch-log` 對 Direct 不查）。PO 不多操作：`CREATED:` 由總監寫。
5. 舊檔案：可能新不通過的有三種。驗收表有重複 AC、重複欄或欄數不符；加 `--evidence-dir` 時證據紀錄欄位不全；Strict 工單的證據有未提交改動、label 不符或 HEAD 不是雜湊。用真實 21 份工單比對 0.11.1 和本版的 `gate_check.py --warn` 輸出，完全相同。舊檔案先用 `--warn` 只警告。`PURPOSE.md` 第 5 題要「先只警告，或升 MAJOR」；本版靠 `--warn` 過渡，0.x 升 MAJOR 等於 1.0，要 PO 決定。

遷移：
1. 把 `tools/` 整個重新複製到 `DIRECTOR/tools/`。
2. 派工時把 `gate_check.py --hash 工單` 印出的 `DISPATCH` 行記進 `DIRECTOR_LOG`；審查改跑 `gate_check.py --match 報告 工單 --dispatch-log DIRECTOR_LOG.md`。
3. 要用 `--evidence-dir` 的工單，請 worker 用新版 `evidence_record.py run` 重記證據。
4. `PO_PENDING.md` 新項目加 `CREATED:`。待決事項放在別的檔案或格式的專案，在 `director_work.json` 設 `po_pending_files`、`po_item_pattern`、`po_open_pattern`。
5. 同一工單重做時，報告的 `ORDER:` 行寫 REVISION；同一版重做加 `ATTEMPT: n`。
6. `--since` 印 `UNDATED` 的檔案，另外不加 `--since` 查一次。

沒做：
- 這次不做（留給 PO 決定）：`hook_guard` 擴到 Write／Edit 和 `python -c`、`scope_check` 檢查 repo 外的檔案、`context_probe` 固定等 20 秒、`doctor` 指令、SQLite 狀態庫、`worker_task.py`、HTML 面板、多 CLI 轉接。
- 沒有 git 時 HEAD 排不出先後，只列出。多份裁決仍取路徑排最後的。
- `--dispatch-log` 是事後偵測：沒有 `DISPATCH` 紀錄就查不出「改完重算」。

## 0.11.1 — 2026-11-04

修第一次在 Desktop 上跑完整 Strict 工單時找到的工具誤判和文件缺漏。PATCH：規則不變，原本通過的檔案照樣通過。

- `gate_check.py` 的模糊詞檢查不再把檔名裡的 `todo`（例如 `todo.py`）當成模糊詞；單獨寫 `todo`、`etc.` 照樣擋。
- `gate_check.py --report` 不再把程式碼區段裡的 `<...>`（例如 `` `AC-<n>` ``）和 `<名稱@主機>` 這種地址當成沒填的占位字；其他 `<...>` 照樣擋。
- `gate_check.py --report`：`SCOPE_CHECK` 欄照範本貼上 `scope_check.py` 最後一行時，那行本身開頭的 `SCOPE_CHECK:` 會被拿掉再判斷，不再誤判成沒跑檢查。
- `metrics_report.py` 只把 `## A` 節裡有「下一步」的檔案算成裁決；決策紀錄、工單也有 `## A`，之前會被多算。
- `BOOTSTRAP` 第 8 步：`usage_report.py` 的 `--since` 是 UTC 日期；建置 session 不是從專案資料夾開的要加 `--project-dir`。
- `docs/11`：Strict 工單的規格審查要在 PO 發話的同一輪等到結果再開 worker；直接開 worker 可以帶 `cwd`。
- `selftest.py` 加上面各項的正反案例（共 209 項）。

對齊初衷：
1. 幫到誰：拿新專案在 Desktop 上跑一張真實 Strict 工單，總監被工具誤判卡了三次（檔名 `todo.py`、報告裡的格式說明、照範本貼的 `SCOPE_CHECK` 行），成效數字也把決策紀錄算成裁決。
2. Desktop：這次的問題就是在 Desktop 上實測找到的；修完用同一批真實工單、報告、`DIRECTOR` 資料夾重跑，三項都通過，裁決數字從 3 份變成 1 份。selftest 在 Python 3.11、3.12、3.14 通過；本機沒有 3.9，交給 GitHub Actions。
3. 服務：PO 不用盯細節（3，誤判會讓總監停下來問）、用數字決定規則留不留（數字要算對）。
4. 核心：每輪必讀不變（13,417 / 13,428 bytes）；只放寬誤判，擋的範圍沒有變大；PO 不多操作。
5. 舊檔案：原本通過的照樣通過；原本被誤判的現在通過。

遷移：把 `tools/` 整個重新複製到 `DIRECTOR/tools/`。

## 0.11.0 — 2026-11-04

驗收證據可以機器核對，成效數字可以從檔案數出來。MINOR：`gate_check.py` 不帶 `--evidence-dir` 時行為不變；新的紀錄慣例只寫在需要時才讀的文件。

- `gate_check.py --match 報告 工單 --evidence-dir 資料夾`：AUTO 條件填 PASS 時，證據欄要寫 `evidence_record.py` 的 `.json` 檔名；紀錄的指令要 exit 0、沒逾時、產物沒有缺，紀錄的 git HEAD 要和報告寫的 HEAD 相同。紀錄時有未提交的改動、label 不是這條 AC，只印提示。報告沒寫 commit 雜湊時印提示、不比 HEAD。紀錄只證明指令跑過而且通過，不證明它測對了東西。
- 新增 `tools/metrics_report.py`：從 `DIRECTOR` 的裁決、工單、`DIRECTOR_LOG`、`PO_PENDING` 數出 `PURPOSE.md` 的成效數字（返工、中斷後重做、PO 介入、導入卡住）和規格審查的花費；來源檔不存在印 `UNKNOWN`。額度仍用 `usage_report.py`。
- 兩個紀錄慣例，給 `metrics_report.py` 數：`docs/06b` 恢復程序第 7 步的 `RESUMED` 行加 `redo=`，總監記進 `DIRECTOR_LOG`；`BOOTSTRAP` 卡住時在 `DIRECTOR_LOG` 記 `BOOTSTRAP_STUCK 第 n 步 原因`。
- `docs/02`、`templates/TASK_REPORT.md`、`tools/README.md` 寫明：AUTO 條件在最後一次 commit 之後記錄，證據欄寫 `.json` 檔名。
- `selftest.py` 加上面各項的正反案例（共 202 項）。

對齊初衷：
1. 幫到誰：v0.10 的 `--match` 只查證據欄有沒有寫字，worker 寫了不存在或失敗的紀錄也會通過；`PURPOSE.md` 列了五個成效指標，但沒有工具能數，改規則前後無從比較。
2. Desktop：工具只用標準函式庫、本機執行，selftest 在 Python 3.11 和 3.9 通過，也用真的 `evidence_record.py` 紀錄在暫存 git repo 跑過一次。在 Desktop 上拿真實 Strict 工單試用、量基準數字 NOT_VERIFIED。
3. 服務：成品要真的對（5，PASS 要有通過的紀錄）、PO 不用盯細節（3，總監用工具核對）、用數字決定規則留不留（PURPOSE.md 怎麼判斷有沒有效）。
4. 核心：每輪必讀不變（13,417 / 13,428 bytes）；`--evidence-dir` 是選用的，Direct 不受影響；PO 不多操作。新增的兩行紀錄由總監和 worker 寫。
5. 舊檔案：不帶新參數時照樣通過。用 `--evidence-dir` 時，舊報告的證據欄若不是 `.json` 檔名會不通過，所以只對新報告用。

遷移：把 `tools/` 整個重新複製到 `DIRECTOR/tools/`（含 `metrics_report.py`）。要核對證據時，總監審查改跑 `gate_check.py --match 報告 工單 --evidence-dir 證據資料夾`，並在派工時告訴 worker 證據欄要寫 `.json` 檔名、最後一次 commit 之後再記錄。

## 0.10.0 — 2026-11-04

驗收條件分類型、規格和結果分開放，加上 PO 定的初衷。MINOR：新檢查對舊檔案只印提示（`  ~ ` 開頭），不會讓舊檔案不通過；`gate_check.py` 不帶新參數時行為不變。

- 新增 `PURPOSE.md`：初衷、目的、不能破壞的九項核心、改規則前的五題檢查。只有 PO 能改；其他規則和它衝突時照它。`docs/01`（每輪必讀）加一行指向它，README、`BOOTSTRAP` 1.2 加進閱讀順序。
- 工單驗收條件加「類型」欄 `AUTO / REVIEW / PO`；實際、證據、狀態改寫在 TASK REPORT 的 ACCEPTANCE 表。worker 對 REVIEW 最多填 `READY_FOR_REVIEW`，對 PO 只填 `PENDING_PO`（`vocabulary.json` 的 `ac_worker_statuses`）。
- 工單加 `REVISION`、`TRACES_TO` 和 H 節變更紀錄；報告加 `ORDER`、`ORDER_SHA256`。
- `gate_check.py` 加 `--match 報告 工單`（逐條對照、狀態符合類型、PASS 附證據、工單雜湊相符）和 `--hash`。雜湊只能查出工單被改過，擋不住修改。
- 新增 `tools/trace_report.py`：從工單、報告、裁決產生追溯表；`director_work.json` 可選加 `trace_id_pattern` 檢查編號格式（不改 `schema_version`）。
- 新增 `templates/SPEC_REVIEW.md`：Strict 工單派工前用只讀 subagent 審規格；Standard 選用；記下花費和抓到的問題。
- `docs/07` 常識閘門：有成品的工單寫成 `REVIEW` 條件，開工前寫明誰看、從哪個角度、看多大範圍。
- `selftest.py` 加上面各項的正反案例，並檢查 `PURPOSE.md` 結構和每一版 CHANGELOG 有「對齊初衷」。

對齊初衷：
1. 幫到誰：使用中的專案出過「數字全對、成品動作方向相反」和「worker 自己判過要用眼睛看的條件」；規格和結果混在工單裡，規格被改也查不出來。
2. Desktop：工具只用標準函式庫、本機執行，selftest 通過；在 Desktop 上拿真實工單試用 NOT_VERIFIED。
3. 服務：成品要真的對（5）、PO 保留最終權力（6）、PO 不用盯細節（3）、中斷不丟進度（4，追溯表從檔案重建）。
4. 核心：每輪必讀維持在上限內（13,417 / 13,428 bytes）；Direct 不多步驟；規格審查只在 Strict 必做，花費要記錄，划不來就降回選用；PO 不多操作。
5. 舊檔案：照樣通過，只多提示。

遷移：把 `tools/` 整個重新複製到 `DIRECTOR/tools/`（含 `vocabulary.json`、`trace_report.py`）。新工單和報告改用新的 `templates/WORK_ORDER.md`、`TASK_REPORT.md`；舊工單不用改。要檢查編號格式時，在 `director_work.json` 加 `trace_id_pattern`。

## 0.9.0 — 2026-11-04

第一個版本號，涵蓋到這一版為止的全部內容。還不算定案：`v1.0.0` 要等完整開發循環實測過。

- 新增 `docs/11_claude_desktop.md`：在 Claude Desktop 上開 worker、傳訊息、讀額度和上下文視窗用哪個工具。不列入每輪必讀。
- `BOOTSTRAP` 第 7.5 步：Desktop 上用 `get_usage` 確認上下文視窗。
- `gate_check.py` 加 `--warn`（只警告、exit 0）和 `--since YYYY-MM-DD`（跳過較早的檔案）。不帶這兩個參數時行為不變。
- 固定用詞集中到 `tools/vocabulary.json`；`selftest.py` 檢查 `docs/02` 和範本的寫法跟它一致。
- `selftest.py` 檢查 README 標「每輪必讀」的文件合計不超過 13,428 bytes。
- `director_work.json` 加 `schema_version`（目前 1）。沒有這個欄位的設定檔視為 1；版本不認得時 `setup_project_settings.py` 會拒絕執行。
- 工單規則：worker 不改驗收條件和規格，有問題回報 `BLOCKED`，由總監裁決。
- GitHub Actions 在 Windows 上用 Python 3.9 和 3.12 跑 `selftest.py`。

對齊初衷（補記）：幫已在用的專案導入時不被舊檔案卡住（`--warn` / `--since`）、用詞不再漂移、必讀文件不再無聲變長；服務省額度（2）和中斷不丟進度（4）；舊檔案照樣通過。

遷移：不用改任何舊檔案。已建置的專案可以把 `"schema_version": 1` 加進 `director_work.json`，不加也一樣。把 `tools/` 整個重新複製到 `DIRECTOR/tools/`，`vocabulary.json` 要一起帶過去，否則 `gate_check.py` 會無法執行。

## copier 評估（從升級說明搬來）

- 結論：**基板和變體之間不採用 copier；使用者專案可以選用**（`tools/README.md`〈推薦工具清單〉那一列）。
- copier（MIT，https://copier.readthedocs.io/ ）做的事：從一個範本 repo 產生專案，`.copier-answers.yml` 記下用的範本版本和回答；`copier update` 依範本的 git tag（PEP 440 排序）重算舊版和新版的差，套到專案上，衝突留成衝突標記或 `.rej` 檔。
- 不用在基板→變體的理由：
  - 變體是完整的 repo，不是從範本產生的：基板沒有 `copier.yml` 和 Jinja 範本檔，要用就得把基板改寫成範本，所有工具和文件的路徑都會變。
  - 變體跟上基板靠 `VARIANT_SYNC.md`＋`base_sync_check.py --sync`（落後幾版、覆寫表）和逐檔比對；copier 的 update 不知道「這個檔是變體刻意改過的」，覆寫表要另外維護，等於兩套。
  - DW 的工具只用 Python 標準庫；copier 要另外安裝（pipx／uv），不能當必要條件。
- 可以用的地方：使用者自己的專案如果是從某個範本產生、之後要跟著範本升級，用 copier 比手動合併好；DW 的版號從 4.0.0 起合 PEP 440（`+cld.N`），copier 排得出順序。

## 遷移細節：3.x 升到 4.0.0（從升級說明搬來）

這三項是 BREAKING：照舊的做法，新版的檢查會不過或被擋。

1. **共通規則搬到 `AGENTS.md`（N10）。**
   - 專案 `CLAUDE.md`（或 `CLAUDE.local.md`）裡的「總監制（Director mode）」段落，整段搬到專案根目錄的 `AGENTS.md`，照新的 `templates/AGENTS.md` 對一次；`AGENTS.md` 已經有內容就貼在最上方，原內容一字不刪。
   - 只有 Claude Code 才有的那一行（新 worktree 先跑 `setup_project_settings.py`）留在 `CLAUDE.md`。原段落的位置換成新的 `templates/CLAUDE_PROJECT_SECTION.md`：標題、一行 `@AGENTS.md`、平台專屬的那一行。`@AGENTS.md` 不要放進 ``` 區塊或行內 code，放在那裡不算匯入。
   - 檢查：`tools/memory_size_check.py --chain <必讀鏈> --rules-file CLAUDE.md` 要印出 `CHAIN AGENTS.md [imported by CLAUDE.md]`，最後一行有 `imports=1`，總量在上限內。`tools/doctor.py` 不再印 `LANG_MISMATCH CLAUDE.md`（語言行寫在匯入的 `AGENTS.md` 裡也算）。
   - 原生讀 `AGENTS.md` 的平台不用再複製一份。要從一份來源產生各平台的規則檔，見 `docs/06b`〈推薦工具清單〉的 ruler、rulesync。
2. **說完成要附實際輸出（N13）。** `gate_check.py --report`：RESULT 寫 PASS，報告卻沒寫到真的存在的檔案（log、證據紀錄、截圖），也沒貼 ``` 指令輸出，就不過（`RESULT PASS with no real output`）。`stop_gate.py --hook stop`：回覆說做完了卻沒附輸出，擋一次，之後只提醒。舊報告重跑 gate 會不過：補上證據路徑或輸出段。stop hook 這一項可以用 `runtime.stop_gate.done_needs_output: false` 關掉，要寫進 `DECISION_REGISTER.md` 並說明原因。
   - stop hook 停一次的是：說做完了卻沒附輸出（問句、「完成一半」、計畫、條件、引號裡的字、表格標題列不算）。補證據，或寫明「沒測」。改過成品卻沒有之後的驗證紀錄，由總監檢查（6.0.0）。``` 輸出段要對得上這一輪真的跑過的輸出，寫到的檔要是這一輪寫的，或是一份證據紀錄。只寫一個本來就在的檔名（例如 README.md）不算。
3. **總監只派工和審查（DW6）。** 這一條是給**採用 DW 的專案**設的，不是給建 DW 規則包的人。
   - 用平台的權限設定拿掉總監 session 的改檔權限（怎麼設由各平台變體寫；基板不寫死平台）。
   - 再加一道 DW 的擋下規則：在 `director_work.json` 的 `runtime.roles` 標出總監：`director_sessions` 列總監 session 的 `session_id`，或在總監 session 的環境變數 `DW_SESSION_ROLE` 設 `director`（變數名和值可用 `identity_env`、`director_value` 改）。總監自己的狀態檔、工單、決策登記要能寫，放進 `director_may_write`（例如 `"**/DIRECTOR/**"`）。
   - 把 `tools/hook_guard.py --hook pre-tool --config <director_work.json>` 接到平台「呼叫工具前」的事件。總監寫其他檔或跑會改 repo 的 git 指令：`DIRECTOR_WRITE_BLOCKED [DW6] ...`（exit 2）；worker 照常。
   - B9a 起 DW6 的細節：
     - 只算會改東西的 git：config、update-ref、notes、gc、fetch、replace 等也算寫入；只讀的寫法照常通過（branch／tag 不帶參數或只帶列出選項、stash list／show、worktree list、config --get／--list、notes list／show、show-ref 等）。
     - mkdir、patch 也算寫入；`write_tools` 可以寫萬用字元（預設含常見的 MCP 寫檔工具，例如 `mcp__*__write*`），專案用到別的 MCP 寫檔工具要自己加。
     - subagent 不算總監：平台在 subagent 裡觸發 hook 時會帶 `agent_id`，有這個欄位就不當總監。來源是 Claude Code 官方 hooks 文件（https://code.claude.com/docs/en/hooks），`agent_type` 在主 session 用 `--agent` 時也會出現，所以只看 `agent_id`。
     - 擋不到：用直譯器寫檔（`python -c`、`node -e`）、執行腳本檔、`curl -o`／`curl --output`／`wget -O`／`Invoke-WebRequest -OutFile`、`tar`／`unzip`／`Expand-Archive`、git alias。這些要靠平台的權限設定擋（5.0.0 KI-106：完整清單在 `tools/README.md`「hook 擋不到的寫檔」）。
   - B4 的輪數上限（跨工單第 4 輪要先有根因研究）是 ERROR：專案的 guard_check 要跑 `round_check.py --across 舊 新…`（RESUME_STATE 檔或資料夾，舊的在前），只看單一工單查不到跨工單的累計。
