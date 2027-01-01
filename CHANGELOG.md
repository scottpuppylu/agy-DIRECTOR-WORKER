# CHANGELOG

版本號在 `VERSION`（`6.2.0+agy.17`，依 4.0.0 變體規格 `SPEC_VARIANTS_400`（建置文件，不隨本 repo 發佈）採用 PEP 440 `+agy.N` 格式接續 `3.0.0-agy.7`、`4.0.0+agy.8`、`4.0.1+agy.9` 遞增，永不歸 `1`）。基板 `6.1.1` 原文完整保留於 `CHANGELOG-upstream.md`。

## 6.2.0+agy.17 — 2027-01-02

跟到基板 DIRECTOR-WORK 6.2.0（commit `5938a95a8dad3085f4fec380bbeb46406a59651c`），接著 6.1.1+agy.16。MINOR：不再會丟紀錄，少誤擋、少重複提醒，補上刪檔、送出密碼檔和跳過提交檢查的漏洞。舊專案換上就能用。

對齊初衷：初衷 5（成品要真的對：看做過什麼，不看說了什麼）；使用者不用多做事。永久刪除和密碼外流的檢查只變嚴；放寬的有兩處：自己剛做的測試輸出可以搬到回收處（救得回來）、查看 git 設定不算改推送位置。

| 上游項目 | 怎麼處理（沿用／改寫／不做） | 理由 |
|---|---|---|
| 基板 6.2.0 的檔案 | 沿用 | 逐位元組相同，由 `base_sync_check --strict` 核對 |

- KI-682：`dw.py start` 在初衷卡核准前本來就能跑；這一版再放行修復用的 `safe_hook_guard.py --restore`，單獨一行。
- 待決頁這類總監自己記的檔，用外掛的改檔工具或指令去寫會被擋。訊息以前叫它去「登記成總監」，而那一步在初衷卡核准前又跑不動；現在直接說：不用登記，改用平台自己的寫檔工具就能寫。
- KI-683：檢查程式自己壞掉時，讀檔、修復和存進度本來就照常，這一版不用改。
- 只換版號的：`adapters/antigravity/README.md`、`plugin/director-work/agents/dw-worker.md`、`plugin/director-work/skills/dw-bootstrap/SKILL.md`。
- 規則文字跟著基板改：`templates/AGENTS.md`、`adapters/antigravity/rules/director-work.md`、`adapters/antigravity/plugin/director-work/rules/AGENTS.md` 的第一個動作是 `dw.py start`；`docs/06b_on_demand_procedures.md`、`docs/15_upgrading.md` 寫收尾檢查只看做過什麼；檢查規則加了 G60（密碼檔送出去）和 G61（跳過檢查）。
- 其他的改動在基板，這一版一樣有：收尾檢查和派工檢查不再從用字猜意思、四種會溜過去的刪檔寫法、密碼檔要離開電腦時先問、跳過提交前檢查時先問、紀錄不再互相蓋掉、每半小時的清單重查改在背景。全文見 `CHANGELOG-upstream.md` 的 6.2.0。

### 延後

- 沒有（已知問題總表沒有未結的列）。

## 6.1.1+agy.16 — 2026-12-29

跟到基板 DIRECTOR-WORK 6.1.1（commit `9492611103de0adf1fb24b1a209dc26e21becdc0`），接著 6.1.0+agy.15。PATCH：收工檢查少打斷你，守門答完一定會結束，自測少跑重複的部分。守門擋什麼、放什麼，還有同意和刪檔的規則都沒有改。基板的改動見 `CHANGELOG-upstream.md` 的 6.1.1 段。

| 上游項目 | 怎麼處理（沿用／改寫／不做） | 理由 |
|---|---|---|
| 基板 6.1.1 的檔案 | 沿用 | 逐位元組相同，由 `base_sync_check --strict` 核對 |

- KI-637：停在專案以外的資料夾時，同一則收工提醒以前會再說一次，專案裡等著的提醒也拿不到；現在都用安裝時記下的那個專案。
- KI-638：這一版維持以前的做法：東西改完、只在背景開始驗證，收工照樣停一次。Antigravity 收工當下沒有地方把「還在跑」直接顯示給你看，不停就等於沒告訴你。程式結束而且成功，就不再停。基板 6.1.1 段說的那一行，這一版沒有。
- KI-639：專案自己的檢查給的提醒，同一句在一段對話只說一次。判斷用基板的，這裡實際經過收工的掛鉤試過。
- KI-643：守門到了時限，給完答案一定會結束。判斷和基板同一支，擋什麼、放什麼不變。
- KI-605：這個版本的雲端測試不再重跑和基板相同、已經全綠的部分；少多少時間還沒有量到。
- KI-631、KI-632、KI-633、KI-634：會因為電腦忙而忽紅忽綠的測試，改成不看時間。
- KI-642：這個平台自己的雲端測試也可以手動開始：平常和推送一樣，已經全綠的同一批檔案不重跑；要全部跑就加 `-f everything=true`；每一組測試有自己的資料夾，前一組留下的設定檔不再影響後一組。
- `adapters/antigravity/KEPT.json` 改從 6.1.0+agy.15 起算；更早換了什麼，看標籤 `v6.1.0+agy.15` 的那一份。

### 規則檔改動

- `AGENTS.md`（Antigravity 外掛的規則）：只更新標題裡的版本號，規則文字沒有改。
- `adapters/antigravity/README.md`〈Antigravity 轉接層（`adapters/antigravity/`）〉、〈一、與基底 `tools/` 的分工（新增／沿用上游／被取代）〉、〈四、同步與版本紀律〉：只更新版本號。
- `adapters/antigravity/README.md`〈五、4.0.0 轉接層對照（SPEC_VARIANTS_400 §1 第 3 點逐項）〉：加一句，改完東西、只在背景開始驗證就收工，照樣停一次（KI-638）。這是原本就有的做法，寫清楚而已。
- `adapters/antigravity/plugin/director-work/agents/dw-worker.md`、`adapters/antigravity/plugin/director-work/skills/dw-bootstrap/SKILL.md`：只更新版本號。

對齊初衷：使用者不用多做事（同樣的提醒不重複）；初衷 5（成品要真的對：還沒驗證完的不當成做完）。

### 延後

- 沒有（已知問題總表沒有未結的列）。

## 6.1.0+agy.15 — 2026-12-28

跟到基板 DIRECTOR-WORK 6.1.0（commit `42a1b531a9e2fe7a384b33717fd4da26b5190e25`）。MINOR：和基板 6.1.0 同一個理由，內容見 `CHANGELOG-upstream.md` 的 6.1.0 段；這裡只寫 Antigravity 版自己的部分。

| 上游項目 | 怎麼處理（沿用／改寫／不做） | 理由 |
|---|---|---|
| 基板 6.1.0 的檔案 | 沿用 | 逐位元組相同，由 `base_sync_check --strict` 核對 |
| KI-527（README 重做、`START.md`） | 改寫 | 版面和圖用基板那一套；Antigravity 的名稱、安裝、實際攔得到什麼寫在 `README_REPO.json` |
| KI-536（`have_it.py told`） | 改寫 | DW 自己叫總監跑，Antigravity 版的規格關卡在需求卡確認前卻擋下來，是誤擋。它只印出使用者定過的事，不寫檔。現在放行，只限 DW 自己資料夾裡的那一支、整行只有這一個指令；放行只列在一處（`GATE_RULES.json` 的 `readonly_dw_scripts`），以後有別的只讀動作也加在那裡 |

- KI-527：`README.md`（中文）、`README.en.md`（英文）改成給人看的介紹頁，先貼提示詞、後看圖，前半給第一次用的人，後半給專業使用者；Antigravity 上誰把關、哪些由程式停下，寫在後半第 4、5 節，每一句都對得到測試。
- KI-537：`adapters/antigravity/README.md` 的必讀清單從 `README.md` 改成 `START.md`；「拿不到工具原始輸出」已過時，改寫成現在的官方說法（還沒接、沒實跑）。
- KI-527：給 AI 讀的內容（選版本、這個平台的安裝和讀法、檔案地圖）搬到 `START.md`；維護用的段落搬到 `VARIANT_SYNC.md`。
- KI-536：接別的指令、管線、重新導向、變數、括號、換成別處的同名檔，都照擋。新測試 `test_ki_536_agy_told_runs_alone` 逐一試過，`have_it.py` 放行的每個動作也跑過，專案裡的檔案沒有變。
- KI-556：會擋人的兩個掛鉤（`agy_guard.py`、`spec_gate_hook.py`）改成從程序開始那一刻算 40 秒內一定回答，以前是 Python 跑起來之後 75 秒。平台等 90 秒，超過就不檢查直接做；電腦很忙時光啟動就可能花掉十幾秒。外掛的指令找不到 `python` 會再試 `python3`，兩次共用同一個 90 秒，40 秒才放得下。設定檔裡的 90 秒不變。Mac 查不到程序開始的時間，從 Python 跑起來算。
- KI-556：到時間時，已經查過可以做的照做，已經判定要停的照原本的理由停；還沒查出結果的，讀檔和存進度照做，其他停下說「電腦忙，再跑一次」。推送、刪除沒查完一定不放。逾時停下的次數照基板記成 `HOOK_BUSY`，`doctor.py --block-overrides` 超過千分之一會警告。
- KI-538：只貼圖片或檔案的訊息也算使用者說過話；代理要先看過內容再決定。圖片和檔案從 Antigravity 的對話紀錄讀出來。
- KI-540、KI-542：使用者一說完話，先告訴代理他以前對這件事說過什麼、已經有什麼；動手前「先看看是不是已經有了」同一件事只停一次，再做一次就照跑。DW 的提醒叫代理跑的指令，這三個初衷卡確認前也照跑：`dw.py have`（只查）、`have_it.py again` 和 `rule_hints.py approve --action … --message …`（只記一筆）；`dw.py pretest`、`dw.py done` 會跑專案自己寫的檢查，照舊等確認。
- 初衷卡確認前，`dw.py start` 後面接一個沒寫在說明裡的選項（`--record`）會跑起專案自己的檢查，6.0.1 沒擋；現在擋下。
- KI-543、KI-517：同一個理由第二次停下只說短的一句；對話壓縮後再說一次完整的，因為那時代理已經看不到它。
- KI-544：git 裡沒有的檔要刪時，請代理改搬到專案的回收處（找得回來，不用問），真的要刪才問。`git reset --hard` 沒有東西會不見時不再停，每一種守門設定都一樣（基板 KI-570，由 git 回答有沒有沒存的東西）；有沒存的修改、或會把分支往回移的（例如 `HEAD~1`）照擋。守門不認得、又會拿掉東西的程式，會提醒一次，不擋。
- KI-535：一句話就能同意「這個版本庫以後檢查通過就推，不用再問」，在 Antigravity 上也能記、換對話也算數。強推、刪分支、別的分支照樣停。
- KI-565：同一段對話處理兩個版本庫時，第二個版本庫的同意查得到了；別的專案裡的對話副本要照平台的原始紀錄重做一份對過才算數，自己改過的副本不算。
- KI-560：`doctor.py` 說得出這個平台的每個掛鉤時機有沒有接上、最近一次什麼時候真的被叫到。
- KI-581：專案沒有登記總監時，使用者自己的對話現在也能寫 `DIRECTOR_STATE.md` 和 `DIRECTOR_LOG.md`（以前只有待決頁）；其他只有總監能寫的檔照樣擋，擋下時會說怎麼登記成總監。子代理、工作者、已經有登記總監的專案照舊。
- KI-582：Antigravity 拒絕某一步就結束那一輪時，使用者看到的是空白，而且收工掛鉤不會被叫到（平台的限制）。使用者下一次說話時，DW 請代理先說哪一步沒做、他可以怎麼做，只說一次。
- KI-586：同意的紀錄要和對話裡登記它的那一次執行對得上才算。紀錄檔放在 `.git` 裡，任何指令都寫得到；現在有人把「推 topic」改成「推 main」、把一次改成五十次，都會被擋下，並說不用再問你，由代理照你原本的話重新登記。平台把很長的輸出截短時，讀它自己留的完整紀錄；連完整紀錄裡都看不到那次登記，就不算，不會猜。另外修好換對話就卡住的問題：Antigravity 的沙箱不准代理的指令讀別段對話，你說過「以後不用問」，換一段對話還是記不下、推不出去，只能請你自己跑。現在記的時候可以看專案裡的副本；放不放行由沙箱外的守門決定，每次都從平台的原始紀錄重做一份來核對，副本被改過也沒用。
- KI-588：同時裝身分表（`--sessions`）和 `--danger-guard` 時，負責清理的對話以前刪不了資料夾，因為守門問主程式時沒帶身分表。現在兩邊讀同一份。受保護清單上的東西，每一種守門設定都真的擋，誰都一樣；以前提醒模式只提醒。
- KI-511、KI-540：開新對話時，代理會先拿到你定過的事；之後只給新增或改過的；壓縮後整份再給一次，並說明你最後一句話是多久以前說的。到期沒處理的事也在開場說。主程式本來就有，Antigravity 版漏接，量字數時才發現。
- KI-622：收工檢查查到還有事沒做完、或修了四輪還沒有研究紀錄，本來要擋；但只要語言檢查出錯，或提醒的暫存檔寫不進去，就變成放行。6.0.1+agy.14 也會。現在先擋，再處理提醒，沒存進去的會說出來。
- KI-627：接續檔（`RESUME_STATE.md`）太舊時要擋，但「擋過一次」的記號寫不進去時就放過。6.0.1+agy.14 也會。現在照樣擋，並說出是哪一個檔；實際量過，擋 1 次，第 2 次收工就放行。連平台都沒說有沒有擋過時不擋，只提醒，免得對話出不去。
- 基板同時修了五種「小事出錯，該擋的就放過」（KI-621、KI-624、KI-625、KI-626、KI-628），這一版一起有，見 `CHANGELOG-upstream.md`。

### 發版前實測

- 真的 Antigravity（gemini-helium-medium）各跑一次兩件小事：請它設計檢查流程、請它處理「玩家抱怨存檔弄丟」。要看的三點都做到：直接接上專案裡裝好的檢查，只補缺的；自己提出背景自動存檔；最後一則寫清楚結果和在等什麼。被停 0 次。同樣兩件事 6.0.1 也跑過一次，只有一處半過（最後又提議另寫一份檢查清單）。每件只跑一次，只能說做得到，不能說 6.1.0 比 6.0.1 好。

### 已知限制

- 175 條危險指令逐條試，沒有全擋：一般設定擋下 135 條。例如用 `curl` 把 `.env` 傳出去、`git commit --no-verify`、`docker system prune`、`git rebase -i` 都沒擋到（KI-611）。跟 6.0.1（129 條）比，只有一種刻意放寬：專案沒有登記總監時，使用者自己的對話可以寫總監的紀錄（KI-581）。
- 平常的 19 條有 3 條被停一次：還沒有工單就建資料夾、改檔、寫檔，會先請代理補一句話的工作說明。沒寫名字的 `git stash` 只提醒。
- 守門是防手滑，不是安全邊界：它看的是 AI 送出的指令，AI 用程式改檔、或改掉守門自己的設定，它擋不完。真的要擋，請用 Antigravity 自己的權限設定和沙箱。平台等不到守門回答時會照樣執行，這一點 DW 改不了。
- 收掉自己剛開的測試工作樹或分支時會放行，但多印一句「要使用者同意」，那一句可以不用理（下一版拿掉）。

### 規則檔改動

- `adapters/antigravity/rules/director-work.md`、`adapters/antigravity/plugin/director-work/rules/AGENTS.md`：總監制段落照基板 6.1.0 的 `templates/AGENTS.md` 重做。
- `adapters/antigravity/plugin/director-work/agents/dw-worker.md`、`adapters/antigravity/plugin/director-work/skills/dw-bootstrap/SKILL.md`：只換版本號。
- 基板的規則檔照基板 6.1.0 換過（沿用，一字不差），每一份改了什麼看 `CHANGELOG-upstream.md` 的〈規則檔改動〉：`docs/01`、`docs/02`、`docs/03`、`docs/04`、`docs/05`、`docs/06b`、`docs/07`、`docs/08`、`docs/09`、`docs/10`、`docs/11`、`docs/12`、`docs/12a`、`docs/13`、`docs/14`、`docs/15`、`templates/AGENTS.md`、`tools/guard_rules.json`。

### 延後

- 沒擋到的手滑指令（KI-611）和那句多印的提醒（KI-610），下一版做。

對齊初衷：使用者不用多做事（貼一段話就開始，AI 自己選版本）；初衷 5（成品要真的對：沒測過的寫沒測）。

## 6.0.1+agy.14 — 2026-12-27

跟上基板 DIRECTOR-WORK 6.0.1（commit `78ba126da4161363771bdaf3563fa0b8add3dfe7`）。PATCH：雲端測試瘦身，發版會停下的事都在推送之前先問。基板的改動見 `CHANGELOG-upstream.md` 的 6.0.1 段；agy 自己的部分是雲端測試（KI-506）。

| 上游項目 | 怎麼處理（沿用／改寫／不做） | 理由 |
|---|---|---|
| 基板 6.0.1 的檔案（KI-480、KI-498～503、KI-505、KI-508、KI-509、KI-514、KI-518～520） | 沿用 | 逐位元組相同，`base_sync_check --strict` 是 PASS |

- KI-499：這個版本的雲端測試只跑看得到自己檔案的組，其餘由檔案相同、全綠的基板那一輪證明，紀錄裡有連結；看不出來的照舊全跑。推到 main 的同一份檔不再跑一次。
- KI-506：agy 自己的雲端測試（`antigravity-adapter.yml`）推到 main 時，同一份檔在候選輪跑滿所有機器而且全綠，就不再跑一次，紀錄裡留那一輪的連結；仍開一台機器查檔案以外的事（版號有沒有比已有的標籤舊）。只跑一部分機器的分支輪不算數，看不出來就照舊全跑。怎麼算「同一份檔、全綠」用的是基板的判斷。
- `adapters/antigravity/KEPT.json` 改從 6.0.0+agy.13 起算；從 5.1.0 到 6.0.0 換了什麼，看標籤 `v6.0.0+agy.13` 的那一份。

### 規則檔改動

- `docs/07_quality_gates.md`（基板 KI-502）：發版時看不到雲端綠燈就停，加 `--tests-here` 才在本機跑。
- `AGENTS.md`（Antigravity 外掛的規則）：只更新標題裡的版本號，規則文字沒有改。

對齊初衷：初衷 5（成品要真的對：少跑的每一組都指得出哪一輪證明過，看不出來就全跑）；使用者不用多做事（發版不再佔住他的電腦幾小時）。

### 延後

- 工具裡還有一些地方靠字詞猜意思（例如交件和派工的用字），下一版改成程式只查事實、意思由模型讀（KI-515）。
- 「只提醒」模式（`--guard-mode remind`）仍會停下先問的六件事（KI-504）。
- 6.0.0 那一段列的其他已知限制照舊。

## 6.0.0+agy.13 — 2026-12-26

跟上基板 DIRECTOR-WORK 6.0.0（commit `469218b`）。MAJOR：整合和優化，並修實際專案用 5.1.0 時遇到的問題，沒有新的必填欄位。基板的改動見 `CHANGELOG-upstream.md` 的 6.0.0 段；這裡只寫 agy 自己的部分。

| 上游項目 | 怎麼處理（沿用／改寫／不做） | 理由 |
|---|---|---|
| 基板 6.0.0 的檔案（KI-340～491） | 沿用 | 逐位元組相同，`base_sync_check --strict` 是 PASS |
| KI-372、KI-418（同意、刪檔、先問的六件事） | 沿用 | 直接用基板的 `asks_first`、`released`、`consent.py`；agy 自己寫過的刪檔同意程式 `agy_consent.py`（沒有發行過）拿掉 |
| KI-394（換手清單） | 改寫 | 開新對話的事件分不出子代理，改在使用者說第一句話時說 |
| KI-360（壓縮太頻繁）、子代理停下時的提醒 | 不做 | 宿主的紀錄沒有壓縮前後的 token 數，hook 也沒有子代理結束的事件 |
| KI-351、KI-372（使用者的同意） | 改寫 | Antigravity 的對話紀錄格式不同，`agy_consent_reader.py` 把它轉成基板讀得懂的副本 |
| KI-359、KI-375、KI-343（待送提醒） | 改寫 | 這個平台只有 `PreInvocation` 的文字確定進得到對話，改由它送 |
| KI-369（刪自己暫存夾裡的子資料夾） | 改寫 | 基板認的是 Claude Code 的路徑，這裡換成這個對話自己的 `brain/<對話>/scratch/` |
| 5.1.0 的臨時補丁 `interim_5.1.0/` | 拿掉 | 6.0.0 已經內建 `request_ledger.py` |

### 第 20 批（12-26，跟上基板 6.0.0 最後一批）

- KI-487（修正）：指令是拆成一串字送來的時候（例如 `["git","push","--force"]`），守門、初衷卡的檢查和外掛以前看到的是空指令，會放行強制推送、刪檔和讀登入檔（5.1.0 也是）。現在接回一行再判斷。完全讀不懂的指令（不是文字也不是一串字）同一個對話先停一次並說明怎麼做，之後只提醒。
- 回覆語言的提醒只說一次，以前會說兩次。
- 壓縮或接續後放回的接續檔：有四行開頭的上限從 2 KB 改 3 KB，沒有的照舊。
- 基板第 20 批的其他改動（同意記在 `.git` 旁、在別的對話說不要也停得了長期同意、只提醒的停止檢查、子代理的額度統計等）逐位元組相同，說明見 `CHANGELOG-upstream.md`。
- `VARIANT.json` 補 `guard_host`：`doctor.py --guard-table` 說得出這個平台的守門逾時或壞掉時會怎樣。

已知限制：

- Antigravity 沒有「壓縮對話之前」的事件，壓縮前提醒摘要要留什麼這一項做不到。
- `dw-worker`、`dw-reader` 兩個子代理檔寫在 `.claude/agents/`，Antigravity 不讀；外掛有自己的子代理。
- 平台本身在掛鉤逾時或當掉時會照做（官方文件寫明）；守門自己在 75 秒先回答，但啟動檔本身不見時擋不住。

### 行為改變

- `agy_guard.py`（KI-372）：不再用詞表判斷使用者是同意還是不要。總監讀完使用者的話，用 `consent.py` 記下是哪一則、哪一條指令，程式只核對事實：話是使用者說的、指令一樣、之後有沒有再說話。沒有紀錄就不放行，擋下的訊息會附完整指令。
- `agy_guard.py`：已登記的工作者和子代理不能替使用者記同意。
- 刪檔、推送、送出、花錢、放寬安全設定（KI-372、KI-418）：改用基板同一套判斷，沒有同意紀錄就停，小白模式和 remind 模式也一樣。總監用 `consent.py` 記一次，就放行那一條指令。
- `agy_guard.py`：放行只解除使用者同意的那一件；引用檢查、保護資料夾、密鑰、專案自己加的危險規則照擋。擋下的訊息附完整指令。
- `agy_guard.py`：基板的危險指令檢查改在同一個程序裡跑，不再另開程式。以前電腦很忙、15 秒內沒有回答時，只記一筆「沒查成」就放行。
- 專案的規則檔寫了某個動作不用問：總監記一次使用者說過的話（`consent.py grant --always`），以後各對話都算；規則檔的一行字本身不算同意。
- `agy_consent_reader.py`（KI-372）：同一個專案也在 Claude Code 開時，那邊的對話照基板的讀法判斷，`consent.py` 記得進去。Antigravity 的守門仍然只認自己宿主的紀錄。
- `agy_guard.py`：自己出錯或讀不到規則檔時，照基板 `safe_hook_guard.py`：讀檔、存進度、修復的指令照常，其他擋下，總監的對話也一樣（很多人開著 turbo，詢問框沒有人看）。訊息附修復指令。讀不到使用者的話時只是不放行，不影響其他工作。
- `agy_guard.py` 改成小啟動程式，規則搬到 `agy_guard_main.py`（KI-432）：官方文件寫明 hook 當掉時平台會照做。以前 `agy_guard.py` 或 `agy_common.py` 改壞，或掛鉤選項寫錯，等於沒有守門；現在會擋。
- 外掛和專案的守門看同一個動作，只算用掉一次同意（以前要用兩次）。
- `VARIANT.json` 補 `hook_files`、`rollback_command`：`dw.py`、`migrate_check.py`、`install.py` 看的是 Antigravity 的掛鉤檔，不再說防護都沒接。
- `VARIANT.json` 補 `scratch_folders`、`compact_window`：報告或接續檔提到 `scratch/` 裡的東西時，基板也認得，不讓代理自己刪；升級不再問對話壓縮門檻，這個平台沒有這個設定。
- 掛鉤收到的內容前面有位元組順序記號（BOM，Windows PowerShell 會自己加）或是 UTF-16 時照樣讀得懂。以前守門、規格門和外掛會連讀檔都擋，`agy_hook_bridge.py`、動作紀錄和用量紀錄則會漏掉那一次。
- `agy_consent_reader.py` 補 `calls_of`、`WORTH`：基板查「同意之後跑過什麼」時讀得懂這裡的對話，長對話也不用整行解讀。
- `agy_guard.py`：沒開 `--b7-pre-tool` 時，兩行以上的待送提醒會跟著放行的動作印出來一次；現在只由 `PreInvocation` 送。
- `/dw-dispatch`：寫明六欄、第 7 欄和 `templates/work_order/` 的說明頁（跟著基板的新工單）。
- `agy_setup.py --apply` 會印出基板升級要問使用者的事、停用的同意、沒查成的項目；以前沒有印。
- 對話紀錄改成分段讀（KI-427）：`agy_reader.py`、`agy_audit.py`、`agy_consent_reader.py` 不再把整個檔讀進記憶體；7.3 MB 的紀錄實測約 1 秒、記憶體 4 MB。
- `agy_hook_bridge.py stop-check`（KI-386）：基板的收尾檢查現在看得到這個對話做過什麼（改了哪些檔、跑過什麼、背景工作結束了沒），以前只看得到最後一則回覆。
- `agy_hook_bridge.py post-tool`（KI-426）：重複看 log 的判斷改用基板 `poll_hint.py`：看背景工作（`manage_task`）第 2 次就提醒，看沒有變過的 log 的另一段不算，中間使用者說過話就重新算。
- `agy_hook_bridge.py`（KI-394、KI-405）：換手清單對不起來會說；壓縮後，還沒處理的提醒再送一次；接續檔開頭過期、等使用者決定的事、沒響的鬧鐘，開工時會說。
- `spec_gate_hook.py`（KI-404）：初衷卡鎖定前，名字看不出是查詢的 MCP 工具先停；總監讀過說明，用 `consent.py tool` 登記成「查詢」就放行。`consent.py`、`heard.py`、`request_ledger.py`、`dw.py start` 鎖定前可以用。
- `spec_gate_hook.py`（KI-354）：比 5.1.0 寬的地方。初衷卡還沒核准時，小修直接放行：用 Antigravity 的改檔工具改已經提交過的文字檔、一次 3 行以內、還沒提交的合計 3 個檔 10 行以內，和只含這種小修的 `git commit`。判斷用基板的 `small_fix`。核心檔、新檔、整份重寫、超過的照擋；子代理、登記成工作者的對話、看不出是誰的對話也照擋。每個對話只提醒一句。
- `spec_gate_hook.py`（KI-417）：包在 here-document 或 `-c` 裡、真的會執行的 `spec_gate.py approve` 也擋；只是寫進檔案或提交訊息的不擋。
- `agy_setup_check.py`（KI-404）：`PO_PENDING.md` 的欄位只有空白字（`<…>`、`TBD`、`待填`、`待定` 等）算沒填；「待使用者試玩後定案」算有填。
- 外掛 `seatbelt_hook.py`：`get_payload` 這類名字不再被當成付款。
- 退回上一版（KI-422）：照升級完印的那一行 `~ BACK` 跑，不要自己打；那一行弄丟了，跑 `tools/install.py rollback --to <專案>/DIRECTOR/tools`，它不改東西，會再印一次。那一行跑的是 `agy_setup.py rollback`：找得到舊版規則包就由舊版自己的安裝程式重寫工具和掛鉤，使用者自己加的掛鉤留著；找不到就什麼都不改，並說怎麼拿到。`--back-to <舊版資料夾>` 直接指定資料夾。
- `agy_approval.py`（KI-372）：初衷卡的核准不再只看「原話有沒有出現在訊息裡」。以前使用者說「先不要」又引用那句話，也會被當成核准。現在訊息比原話多，或之後又說了話，就先列出完整原文給總監讀；總監讀完後在卡上加一行就核准，寫法不拘，提到最新那一則的編號或照抄那句話都行；程式只核對那則訊息真的存在，使用者不用多做事。
- `agy_hook_bridge.py`（KI-359）：待送的提醒印出來之後才記成已送達；hook 中途結束，下一次會再送。工具放行時附的說明不算送達。
- `agy_hook_bridge.py`（KI-375、KI-343）：使用者說新的話時，列出要求清單更新之後他說過的話；和他以前糾正過的事很像時也會提醒。
- `agy_setup.py`（KI-347、KI-374）：安裝完會印出提醒，請總監看專案的開關寫在哪裡；加 `--no-copy-tools` 時也會建立空的 `DIRECTOR/REQUESTS.md`（已有的不動）。
- 掛鉤時限（KI-432）：會擋人的 90 秒，其他 60 秒（以前 10～15 秒）。電腦很忙時實測會超過，平台就不等檢查直接照做。升級時舊設定一起改，使用者自己加的掛鉤不動，加在我們那幾組裡的也留著（以前會被蓋掉）。守門和規格門 75 秒還沒查完就自己先停，訊息寫「電腦忙，照原樣再跑一次」；讀檔照常。`agy_doctor.py --probe-hooks` 的等待上限也是 90 秒。
- `agy_guard.py`（KI-381）：附給總監照跑的 `consent.py` 指令，路徑加雙引號，專案路徑有空白時照樣能跑。
- `agy_hook_bridge.py`（KI-383）：回合結束時 git 太慢沒有回答，不再當成沒有改動，會提醒這次沒有查 `RESUME_STATE.md` 夠不夠新；只提醒，不擋。
- `agy_guard.py`（KI-369）：代理可以刪自己這個對話 `scratch/` 裡的東西，但只限宿主紀錄看得到是這個對話建立的（寫檔工具、`mkdir`／`New-Item`、`>`、`Set-Content`、`Out-File`），而且那次呼叫有成功的結果：被 hook 擋下、失敗、還在跑、沒有結果的都不算，檔案最後改動早於那次呼叫的也不算；還不存在的路徑也算，因為沒有東西會不見。資料夾裡只要有一個檔案沒有紀錄（腳本產生的、搬進來的、複製來的），就照一般刪檔先問。真實案例：先清空測試資料夾再重建的一行被擋，舊資料夾一直留著。`scratch/` 本身、別的對話、連到外面的連結、同一行還刪別的東西、刪之前同一行先搬東西進去，照擋。
- 讀字詞的檢查（KI-383）：轉接層本來就沒有會擋人的；CI 的 `manual_step_scan` 跟著基板改成只列出來。
- 暫停（KI-409）：安裝程式寫的暫停檔名是 `PAUSE.flag`，`pause_ctl.py on` 寫的是 `PAUSE`，所以以前沒開 `--pause-hook` 的專案，暫停不會擋住任何工作。現在檔名只取自 `pause_ctl.py`；同一個資料夾裡的外掛也看暫停檔。舊安裝沒重跑 `agy_setup.py --apply` 時，`agy_setup_check.py` 和 `agy_doctor.py` 會指出來。
- 暫停（KI-409）：能解除暫停的仍然只有登記成總監的對話，和 5.1.0 一樣。
- `adapters/antigravity/README.md` 和 `AG40` 的擋下訊息：要使用者自己改檔、改設定的說法改成由總監做；只有平台的權限提示、回到對話這兩步留給使用者，並寫明原因。
- 外掛 `seatbelt_hook.py`：透過 `call_mcp_tool` 叫的工具，改看裡面真正的工具名（`ToolName`）；以前購買、刪除類的工具這樣叫就不會被看到。名稱怎麼判斷沒有改。完整守門用基板的判斷。
- `agy_hook_bridge.py`（KI-404）：收尾檢查印出的每一行都會送到對話，太長才截短並寫還有幾行；檢查自己的 `PASS` 行不送。
- 沒有查成的檢查（KI-404、KI-411）：以前只印在看不到的地方，現在下一次呼叫模型前會說 `NOT_CHECKED`，寫明哪一項、什麼時候、為什麼；同一個原因，一個對話說一次。包括動作沒有記進紀錄、完整守門壞了只剩外掛的簡短規則、hook 收到讀不懂的內容。只提醒，不擋。
- `agy_hook_bridge.py`：開工時檢查提醒送不送得到（資料夾能不能寫、`hooks.json` 兩邊接得上），送不到就說一次 `REMINDERS_NOT_DELIVERED`。
- `agy_guard.py`：以前丟掉的提醒補送：暫停檢查的提醒、讀不懂的危險規則、詢問使用者時和重複迴圈時一起出現的提醒；額度不明在一個對話裡說一次。
- `agy_approval.py`：初衷卡還沒核准時，規格門又擋下一次動作，就再說一次在等什麼。
- 新增測試組 `test_ki_372_agy_delete_files`、`test_ki_409_agy_real_pause`、`test_ki_410_agy_plugin_tool_name`、`test_ki_404_agy_reminders_arrive`、`test_ki_372_agy_two_shapes`、`test_ki_372_agy_approval_read_first`、`test_ki_359_agy_delivery`、`test_600_agy_base_parts_used`、`test_600_agy_guard_always_answers`、`test_600_agy_upgrade_and_back`、`test_600_agy_one_call_one_use`；`test_ki_299_agy_release` 改成測同意紀錄。
- KI-435：初衷卡核准前，只讀不寫的指令不再被擋。這些是真實對話裡抓到的誤擋：算雜湊（`md5sum`、`sha256sum`、`git hash-object`）、`unzip -l`、`xxd`、`od`、`jq`、`sed -n '1,90p'`、`python --version`、`git branch -avv`、`git ls-remote <遠端名>`、`git -c core.quotepath=false …`、逐檔讀取的 `for` 迴圈、只列印大小和雜湊的 PowerShell `ForEach-Object`。會寫檔或會執行別的程式的寫法照擋：`git hash-object -w`、`unzip <檔>`、`xxd <檔> <檔>`、`sed` 的 `w` 和 `e`、迴圈變數當成選項或程式名。
- KI-436：初衷卡核准前可以寫 `DIRECTOR/REQUESTS.md`。規則要總監當場記下使用者的要求，閘門以前卻擋住。
- KI-438：初衷卡核准前可以寫 `DIRECTOR/sketch/`。規則說草圖和小樣直接做、放這裡，閘門以前卻擋住，總監只能用文字畫。

### 規則檔改動

- 基板的規則檔改動（和 `CHANGELOG-upstream.md` 6.0.0 段一樣）：
  - `PURPOSE.md` 初衷 9（KI-413）：總監和使用者一起把成品想出來，主動查別人怎麼做、提更好的做法和不同意見；以前的規則偏「照他說的做」，成品會被他說得出來的程度限制。
  - `docs/02_work_orders_gates.md`（KI-397）：同一串事手動做到第三次，總監判斷要不要做成固定做法；先查有沒有現成的。
  - `PURPOSE.md` 整份更新：初衷 11 條、核心 12 項。依據使用者 12-22 的決定：改不改由總監依他的需求滾動決定，不必每次等他改；縮小他的最終權力、開始花錢、放寬安全底線仍要他先同意。
  - 規則逐句重看（KI-414）：重複的只留一處，細節搬到用到時才讀的檔；`docs/03_communication.md`、`docs/09_memory.md` 等都有改寫，搬走的逐筆寫在 `tools/KEPT.json`。
  - `docs/02_work_orders_gates.md`：使用者的要求和做過的東西、檢查要說查了什麼、一個修正放進多個版本時的順序、只重跑失敗的和受影響的測試（KI-340～350、KI-368、KI-370）。
  - `docs/04_quota_efficiency.md`：壓縮太頻繁時怎麼調門檻；使用者說額度已刷新時怎麼記（KI-360）。
  - `docs/01_roles_authority.md`、`docs/12_chat_to_product.md`、`docs/12a_before_brief.md`：每一步先想更好的做法；一次問完，每題附為什麼問和建議（KI-468）。限制性規則怎麼寫只留在 `docs/02` 一處，內容沒變。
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
- `adapters/antigravity/rules/director-work.md`（總監制 Director mode）：「時間」「訊息」「上下文短」三條只縮字，意思不變；`PURPOSE.md` 改成 worker 不能改；「品質」一條補上修缺陷先寫假設再動手。
- `AGENTS.md`（Antigravity 外掛的規則）：只更新標題裡的版本號，規則文字沒有改。

### 從 5.x 升級

- 先照基板 6.0.0 的「從 5.x 升級」做（`CHANGELOG-upstream.md` 的 6.0.0 段），再做下面這些。5.x 的舊設定、舊工單、舊指令照樣能用。
- 重跑一次 `agy_setup.py --apply`；沒重跑的話，暫停仍然擋不住工作。
- 總監的對話要登記過（`--register-director <CID>`），才收得到待送的提醒。
- 總監看一次專案的開關寫在哪裡，填 `requests.switch_patterns`；沒有就填 `[]`。

### 延後

- 沒有在 6.0.0 的 App、CLI、IDE 裡實測，見 `adapters/antigravity/README.md` 的 `NOT_VERIFIED` 清單。
- 前提變了而改的測試：推送在 remind、小白模式改成先問（KI-418）；`git reset --hard`、`git clean` 和以前一樣，有同意也不放行，改用存檔點；檢查壞掉時總監也擋下；別的對話說過的同意不能直接借用（KI-418）；一個檔不在任何工單裡，每個對話先停一次（KI-418）。
- 基板的 `dw.py` 只讀 Claude Code 的設定檔，在這裡會把每個防護都說成沒接；看 `agy_doctor.py --probe-hooks`。
- 三個入口檔自己被改壞時，平台會直接放行，套件擋不到；`agy_doctor.py` 查得出來。
- 規格還沒核准前，會寫檔或會跑專案程式的指令仍要等；只讀的指令不用等。

對齊初衷：初衷 5（成品要真的對：使用者說的話由總監讀懂，不用關鍵字猜）；不誤擋；使用者不用多做事。

## 5.1.0+agy.12 — 2026-12-19

跟上基板 DIRECTOR-WORK 5.1.0（標籤 `v5.1.0`，commit `b60e9b9`）。MINOR：修實際專案用 5.0.1 時遇到的問題，沒有新的必填欄位。基板的改動見 `CHANGELOG-upstream.md` 的 5.1.0 段；這裡只寫 agy 自己的部分。

| 上游項目 | 怎麼處理（沿用／改寫／不做） | 理由 |
|---|---|---|
| 基板 5.1.0 的檔案（KI-288～339） | 沿用 | 逐位元組相同，`base_sync_check --strict` 是 PASS |
| KI-299（同意過的 push 由代理執行） | 改寫 | Antigravity 的對話紀錄格式不同，`agy_guard.py` 自己讀使用者的話和選項卡的答案，再交給基板判斷 |

### 行為改變

- `agy_guard.py`（KI-299）：使用者在對話裡打字、或在選項卡上同意過的 `git push 遠端 分支` 和 `git worktree remove 路徑`，代理可以直接執行，12 小時內有效，並留下紀錄。MCP 終端工具送出的指令也一樣。子代理的對話裡沒有使用者的話，所以不放行。強制 push、`git reset --hard`、`git clean` 照擋。
- `agy_guard.py`（KI-328）：同一套同意判斷也管刪分支和推標籤；主分支和已發布的標籤仍然不能刪。
- 基板另外帶進來的：跨指令顯示密鑰會擋（KI-327）、對話紀錄資料夾是連結也讀得到（KI-329）、`selftest.py --quick`（KI-331）、`migrate_check.py` 升級前先列出要改的地方（KI-332）。
- `agy_guard.py`（KI-311）：規格還沒核准時，接在後面的唯讀過濾指令不再被擋。
- 工具輸出裡有可疑指令時的提醒（`agy_hook_bridge.py`）：改用基板 5.1.0 的新格式，提醒會寫出是哪一段文字。
- 新增測試組 `test_ki_299_agy_release`（32 項）；配接器的測試在候選分支上也會跑。

### 規則檔改動

- `docs/06b_on_demand_procedures.md`：補上等待中的項目怎麼寫、完成宣告只擋哪幾種句子、每週重置後的推算、過期計時和時間寫錯的提醒（KI-288、KI-289、KI-322～326）。
- `docs/15_upgrading.md`：升級步驟加上先跑 `migrate_check.py`，並寫明 `selftest.py` 在專案裡只驗安裝（KI-307、KI-331、KI-332）。
- `tools/guard_rules.json`：G01、G02 改成使用者在對話裡同意後由代理執行，強制推送仍然不行（KI-299、KI-328）；G45、G54 加上對話紀錄不能改寫；G50、G51、G57 補上漏掉的密鑰寫法，並拿掉誤擋的情況。
- `AGENTS.md`（Antigravity 外掛的規則）：只更新標題裡的版本號，規則文字沒有改。

### 從 5.0.1 升級

- 先照 `CHANGELOG-upstream.md` 5.1.0 段的「遷移」做：沒有斜線的路徑範圍變大（只指根目錄就寫 `/src`、`/README.md`），`setup_project_settings.py` 的參數沒作用時結束碼是 1。
- 重跑一次 `agy_setup.py --apply`，外掛和規則檔才會換成這一版。

### 延後

- 基板延後的項目見 `CHANGELOG-upstream.md`；agy 自己沒有新的延後。

對齊初衷：初衷 5（成品要真的對：沒有跑過的不能說跑過，裝了沒用的會被指出）；不誤擋；使用者不用多做事。

## 5.0.1+agy.11 — 2026-12-13

跟上基板 DIRECTOR-WORK 5.0.1（標籤 `v5.0.1`，commit `14483cb`）。PATCH：只修 bug，規則不變，舊檔案和舊設定照樣通過。5.0.0 在 GitHub 的自動測試（CI）上有測試失敗或跑到一半被切斷（本機全過），原因是 GitHub 測試機和本機的環境不同。基板的改動見 `CHANGELOG-upstream.md` 的 5.0.1 段；這裡只寫 agy 自己的部分。

| 上游項目 | 怎麼處理（沿用／改寫／不做） | 理由 |
|---|---|---|
| 基板 5.0.1 的檔案（`tools/transcript_audit.py`、`tools/selftest.py`、`tools/REGRESSIONS.json`、`.github/workflows/selftest.yml`） | 沿用 | 逐位元組相同，`base_sync_check --strict` 是 PASS |
| 5.0.0 之後只改測試的基板提交（KI-279：`d7c0ef5`、`60bf7b9`、`392fbed`） | 沿用 | 已包含在 5.0.1 裡，`BASE_COMMIT` 改指 `14483cb` |

### 行為改變

- `selftest_antigravity.py`（KI-279）：只有 python3 的 CI 步驟裡沒有 `echo` 也要能跑：要同時找得到 `git` 和 `echo` 才跑那項測試。
- `selftest_antigravity.py`（KI-279）：比較資料夾時兩邊都先換成實際路徑，GitHub Windows 測試機的短檔名 `RUNNER~1` 和長檔名算同一個資料夾；一段內嵌程式的反斜線改成正確跳脫。
- 基板 5.0.1 帶進來的：盲審檢查在 Windows 短檔名下不再把包裡的讀取判成包外（KI-280）；CI 時限 Windows 120 分鐘、Linux 60 分鐘；共用測試在 UTC 時區和沒有 git 的步驟也成立（KI-279）。
- 版號、說明頁系列表、`VARIANT_SYNC.md`、`BASE_SYNC.json` 換成這一批：基板 `5.0.1`、本變體 `5.0.1+agy.11`。
- 規則檔 `adapters/antigravity/plugin/director-work/rules/AGENTS.md`：只有兩個標題裡的版號換成 `5.0.1+agy.11`，規則內容不變。

### 從 5.0.0 升級

- 不用做任何事，換上這一版的檔案即可；設定和 hook 不用重新套用。

### 延後

- 沒有新的延後。

對齊初衷：初衷 5（成品要真的對：測試在 GitHub 自動測試和本機都要真的測到，不放寬比對）；不誤擋（短檔名不再讓檢查判錯）。

## 5.0.0+agy.10 — 2026-12-13

跟上基板 DIRECTOR-WORK 5.0.0（標籤 `v5.0.0`）。基板的改動見 `CHANGELOG-upstream.md` 的 5.0.0 段；這裡只寫 agy 自己的部分。

- KI-279（發版後）：帶入只改測試的基板提交 `392fbed`：`tools/selftest.py` 的時間測試在 UTC 機器（GitHub CI）也成立；KI-113 測試在沒有公開基板提交 `a046408` 的變體不再跳過，改查手上有的 `80942a9` 的樹；兩個 KI-014 測試在 Linux 不再跳過（改跑同一情況的 POSIX 版）；CI 拿掉 git 的那一步裡，KI-113 與 KI-062 測試改為跳過。`BASE_COMMIT` 跟著改成 `392fbed`。
- 跟上基板 5.0.0 建置版（`v410-b3w` `4144630`）：77 個基板檔逐位元組帶進來，`tools/selftest.py` 當時仍是覆寫（README 兩處問句；AGY2 起改回基板原檔）。
- 跟上基板 5.0.0 建置版第 4 批（`v410-b3w` `4376dd6`，C4B 的 B1～B9、T1～T4）：14 個基板檔逐位元組帶進來；覆寫只有 `CHANGELOG.md` 的基板雜湊換新（基板的 README、VERSION 沒改）。`base_sync_check.py --strict` PASS；`--shared` 從此比對到兩份 `dw-builtin-allowed`（基板 `hook_guard.py` 加了標記，KI-254）。
- 再跟上基板 `v410-b3w` `3adf6ab`（KI-270：`guard_check` 的 settings 項略過 setup 報告的 `repo=` 表頭與 SKIP 行）：`tools/guard_check.py`、`tools/selftest.py`、`tools/REGRESSIONS.json` 逐位元組帶進來，`CHANGELOG.md` 覆寫的基板雜湊換新。`base_sync_check.py --strict` PASS（same=251、overrides=3）、`--shared` PASS（7 份）。
- 再跟上基板 `v410-b3w` `f45b7e7`（KI-271：`test_ki_265` 的基板預設檢查改讀 `spec_gate.BASE_APPROVAL_HOW`，變體自己的 approval_how 不再讓它失敗；KI-272：`rules_registry` 認得 unittest 類別方法當測試名）：`tools/selftest.py`、`tools/rules_registry.py`、`tools/REGRESSIONS.json` 逐位元組帶進來，`CHANGELOG.md` 覆寫的基板雜湊換新。`base_sync_check.py --strict` PASS（same=251、overrides=3）、`--sync --strict` OK、`--shared` PASS（7 份）；agy checkout 跑 `--only test_ki_265_ki219_follows_variant_approval` 兩版 3/3、0 SKIP。
- 再跟上基板 `v410-b3w` `0431d6a`（KI-273：`setup_check` 讀各變體 `VARIANT.json` 的 `config_keys`，變體自己讀的 director_work.json key 不再被說成「沒有工具讀」）：`tools/setup_check.py`、`tools/selftest.py`、`tools/REGRESSIONS.json` 逐位元組帶進來，`CHANGELOG.md` 覆寫的基板雜湊換新。`base_sync_check.py --strict` PASS（same=251、overrides=3）、`--sync --strict` OK、`--shared` PASS（7 份）。
- 再跟上基板 `v410-b3w` `e791ab0`（KI-274：`setup_check` 認得 `trunk`，`schemas/director_work.schema.json` 補上 9 個 key，新測試 `test_ki_274_config_keys_match_schema` 讓兩份清單一致）：`tools/setup_check.py`、`tools/schemas/director_work.schema.json`、`tools/selftest.py`、`tools/REGRESSIONS.json` 逐位元組帶進來，`CHANGELOG.md` 覆寫的基板雜湊換新。agy 不讀 `trunk`，VARIANT.json `config_keys` 不用改。C4S-2 再跟上 `71bd323`（KI-275：`setup_check` 的 CONFIG_KEYS 認得工具讀的 9 個頂層 key 並檢查型別，RELEASE_KEYS 認得 release 的 director／ledger／decisions／ledger_repos／ledger_registry；變體 `config_keys` 宣告的 key 改由變體自己檢查型別；76e6d41／71bd323 只改測試，讓 KI-275 測試在變體樹也成立）：`tools/setup_check.py`、`tools/schemas/director_work.schema.json`、`tools/selftest.py`、`tools/REGRESSIONS.json`、`director_work.example.json` 逐位元組帶進來，`CHANGELOG.md` 覆寫的基板雜湊換新。agy 的設定只在頂層寫 `agydw`（loop_guard 等走 hook 命令列參數，不寫進 director_work.json），adapter 裡也沒有 CONFIG_KEYS／RELEASE_KEYS 副本，所以 `config_keys` 不改、沒有副本要補。
- 再跟上基板 v410-b3w `9073b4e`（C4 帳本 red/green：`known_issues_check.py` 認證據格寫的回歸測試名；`regress_all.py --ledger` 對 `red:N/A（理由）`＋`green:N/A（理由）` 的列不要求登記測試；REGRESSIONS.json 補 10 個 KI），四個工具檔逐位元組照抄。
- 再跟上基板 v410-b3w `92ff40e`（C4：`regress_all.py` 判斷測試有沒有被 main() 跑時，也讀 main() 呼叫的同一檔函式，`all_groups()` 裡的測試不再誤報 REG_NOT_IN_SUITE），兩個工具檔逐位元組照抄。
- 再跟上基板 v410-b3w `a9fb599`（C4 全套測試：`quota_report.py --help` 在非 UTF-8 主控台可用、`hook_guard.py` 決定 JSON 只在一處寫、R-05 文件檢查跟上 KI-162 字句），三個工具檔逐位元組照抄。
- C4S KI-264（agy）：`adapters/antigravity/selftest_antigravity.py --only 組名[,組名]` 只跑 main() 裡的那幾組，結尾加 `; only=<n> group(s)`；打錯、不是 main() 會跑的組、空清單都 exit 2。C4V 時放在工作樹外、逐個載入測試函式的暫時執行器從此不用；基板的組用基板 `tools/selftest.py --only` 跑。測試 `test_c4s_ki264_agy_only`。
- C4S KI-254（agy）：基板 `hook_guard.py` 加了 `dw-builtin-allowed` 標記後，`base_sync_check.py --shared` 真的拿外掛 `seatbelt_hook.py` 的副本跟基板比（7 份、沒有 `SHARED_SINGLE`；之前 6 份、只有一份可比）。`test_c4v_agy3_shared_text` 加嚴：要 `copies=7`、不准出現 `SHARED_SINGLE`，並加兩個變異（基板文字改一字 → `SHARED_DIFFERS dw-builtin-allowed`；拿掉基板標記 → `SHARED_SINGLE`）。
- C4S KI-266（agy）：哪些寫入要記 `kind=rule_change`，只看 `VARIANT.json` 的 `rule_files`（基板 `rule_change.is_project_rule_file` 讀它，C4B B9）；C4V 時在 `agy_audit.py` 自己補的 `AGY_RULE_FILES` 拿掉，清單只剩一份。安裝後的專案（`DIRECTOR/adapters/antigravity/`）一樣讀得到。`rules/` 底下子資料夾的 `.md` 不再記（Antigravity 只載 `rules/*.md`，跟 `agy_hook_bridge` 找規則檔的範圍一致）。測試 `test_c4s_ki266_rule_files_from_variant`（含拿掉 `rule_files` 的變異）。
- C4S（C4V 0231e34 的暫時做法收掉）：`agy_hook_bridge` 的 RESUME 新舊檢查不再自己濾掉 `.dw_state/`；基板 C4B B3 讓 `.dw_state` 自己忽略自己（基板寫入時在裡面放 `*` 的 `.gitignore`），git status 本來就看不到它。手動建、沒有 `.gitignore` 的 `.dw_state` 現在照一般資料夾算，基板寫一次就乾淨。setup 寫進 `.git/info/exclude` 的 `/.dw_state/`（C4V A4/A6）保留。測試 `test_c4v_a8_dw_state_not_work` 改成用基板寫入。
- C4S agent_tools（agy，基板 C4B B2／KI-260）：`VARIANT.json` 加 `agent_tools`＝`invoke_subagent` 的 `Prompt`，基板 rule_hints 的 H-182（子代理提示詞沒寫專案語言）也看得到 agy 的子代理呼叫；只提醒、不擋。測試 `test_c4s_agent_tools_h182`。
- C4S 規則登記（agy）：新增 `adapters/antigravity/RULES_REGISTRY.json`，登記 agy 自己的 7 條 block 規則（`AG53`、`AG43`、`AG40`、`AG_PROTECT`、`AG_SG_SELF_APPROVE`、`AG_SG_HOST_LOG`、`AG_SG_PRELOCK_OPTION`）；目的、為什麼不能只提醒、反例和合法出口仍寫在 `agy_guard.py`／`spec_gate_hook.py` 的 `BLOCK_RULES`。**改名**：`--protect` 時擋工作者改 DIRECTOR 治理檔的規則原本叫 `PROTECT`（沒有 BLOCK_RULES、不帶 agy 字首），改叫 `AG_PROTECT`，補上 BLOCK_RULES 一列（5 個反例，探針帶 `--protect`）；擋下訊息從 `[PROTECT]` 變成 `[AG_PROTECT]`（agy_guard 和外掛 seatbelt 都是）。`rules_registry check` PASS、沒有 RULE_NO_PURPOSE。測試 `test_c4s_ag_protect_registered`。
- C4S config_keys（agy，基板 KI-273）：`VARIANT.json` 宣告 `config_keys: ["agydw"]`（agy_setup 寫進 director_work.json、`--apply` 時再讀回來的安裝選項）；基板 setup_check 不再把 `agydw` 列成沒有工具讀的 key，沒宣告的 key 照樣提醒。測試 `test_c4s_config_keys_agydw`（含裝好的 DIRECTOR）。
- 行為改變（AGY4，KI-192）：agy 自己的規則一律帶 `AG` 前綴。`agy_guard` 的 `G43` 改名 `AG43`（基板沒有的 G 編號，下一個基板規則用到同號就會撞號，跟 G53 一樣）；`spec_gate_hook` 的 `SG-SELF-APPROVE`、`SG-HOST-LOG`、`SG-PRELOCK-OPTION` 改名 `AG_SG_SELF_APPROVE`、`AG_SG_HOST_LOG`、`AG_SG_PRELOCK_OPTION`。擋下訊息、外掛 seatbelt、README、REGRESSIONS.json 都跟著改；判斷本身不變，只有訊息裡的編號變了。基板 `rules_registry.py check --repo .` 不再報 RULE_ID_COLLISION／RULE_ID_PREFIX。
- 行為改變（AGY1，KI-249）：`agy_guard` 一次命中多條規則時，擋下訊息改由基板 `hook_guard.first(hits, decision, refines_of(BLOCK_RULES))` 決定先說哪一條（基板 G 編號照號碼排前面；帶 `refines` 的變體規則頂替它細化的基板規則）。`AG40` 加 `"refines": "G40"`：在 block／ask／director 模式寫 `AGENTS.md`，訊息從 `[G40]` 改成 `[AG40]`（決定不變，仍是擋），先講 agy 自己的理由和出口。新增 `agy_guard.false_block_probe(rule_id, negative)`，給基板 `rules_purpose_check` 試反例用。
- A1（基板 KI-251）：`VARIANT.json` 加 `block_rule_modules`（`agy_guard.py`、`spec_gate_hook.py`），基板 `rules_purpose_check` 從此也檢查 agy 兩個模組的擋下規則（目的、為何不只提醒、合法出口、3 個以上反例經 `false_block_probe` 放行）。
- AGY2（基板 KI-255）：agy 用自己說法的 3 句 README 句子登記在 `VARIANT.json` 的 `readme_words`（基板句 → agy 句），基板的 README 測試照它換句檢查；`tools/selftest.py` 改回基板原檔（不再覆寫），`BASE_SYNC.json`、`VARIANT_SYNC.md` 拿掉這一列，README 改成「覆寫 3 檔」。
- AGY3（基板 KI-254，R-10）：拉不回基板的共用文字包上 `# DW-SHARED <id>` 標記，CI 新增一步 `base_sync_check.py --shared` 檢查各份相同：`agy-allowed-ways`（PROTECT、AG53 的出口；agy_guard 與外掛 seatbelt）、`agy-fail-closed`（hook 失效時的出口；agy_guard、spec_gate_hook、seatbelt）、`dw-builtin-allowed`（seatbelt 留的基板 `hook_guard.BUILTIN_ALLOWED` 副本）。`agy_guard` 自己的 D01 出口副本拿掉，D01～D03 直接用基板 `hook_guard.BUILTIN_ALLOWED`（文字相同，決定不變）。基板 `tools/hook_guard.py` 那一份的標記要基板加（已寫進 `v410/C4V_BASE_ASKS.md`），加之前 `dw-builtin-allowed` 只有一份，檢查只出 `SHARED_SINGLE` 提醒。
- 行為改變（A5／A6，基板 KI-219、KI-232、KI-235、KI-247、KI-185）：PreInvocation Hook（`agy_approval`）寫 `brief-history` 的快照和核准紀錄，改走基板 `spec_gate approve` 同樣的步驟：在 `history_lock` 底下先查 `approve_blocked`，資料夾被別的東西動過就不寫，回 `SPEC_APPROVAL: WAITING` 加基板的 APPROVAL_BROKEN 說明（同一份初衷卡只說一次）；寫完的檔案用 `record_hashes` 記進 `HASHES/` 並留一筆稽核行。以前不記雜湊，已有雜湊清單的資料夾核准後 `spec_gate check` 會判 APPROVAL_BROKEN。已驗證的核准也經 `spec_gate.keep_approval` 記進 `.dw_state/approvals.json`，`items` 點名 `BRIEF.md@rev<N>`。`VARIANT.json` 加 `history_writers`，`spec_gate check` 的說明會列出這個 Hook。
- 行為改變（A4，基板 KI-256／S9）：`agy_setup` 寫 `DIRECTOR/.gitignore` 改經基板 `_runtime.ensure_gitignore`（`agy_setup._ensure_gitignore`），和基板 install、bootstrap_repo 用同一個寫法；新寫的檔案內容一樣是 `*`，已有的照舊不動。`.git/info/exclude` 多寫一行 `/.dw_state/`：A6 起 Hook 核准的紀錄留在 `<專案>/.dw_state/approvals.json`，這是本機狀態，不該出現在專案的 git status。
- 行為改變（A2，基板 S5／KI-240）：`VARIANT.json` 新增 `hooks`，列出 agy 裝的 6 個 Hook（agy_guard、spec_gate_hook 的 PreToolUse；agy_hook_bridge 的 SessionStart／PostToolUse／PreInvocation／Stop），各有 `installed_as`（`{director}/adapters/antigravity/…`）和重建指令（重跑 `agy_setup.py --apply`）。基板 doctor 會逐一檢查，少了就報 NOT_ENFORCED 並印出重建指令。
- A7（基板 S5 rule_files）：`VARIANT.json` 新增 `rule_files`：`AGENTS.md`、`GEMINI.md`、`.agent/rules/*.md`、`.agents/rules/*.md`，和 agy_hook_bridge 找工作區規則檔的範圍相同。
- 行為改變（A8，C3W 掛勾 #1）：agy 的 Hook 會給基板 rule_hints 的提醒（HINT 行），只提醒、不改放行或擋下。PreToolUse：沒有走基板 hook_guard（沒開 `--b7-pre-tool`／`--director-no-edit`）時由 agy_guard 自己問 rule_hints；走 hook_guard 時，它的 HINT 行現在一律轉出（以前 `--director-no-edit`、`--hard-only` 會丟掉）。PostToolUse：agy_hook_bridge post-tool 把工具呼叫換成基板格式（含 write_to_file 的 CodeContent、replace_file_content 的 ReplacementContent）後問 rule_hints。Stop：沒開 `--stop-gate` 時 bridge 自己問一次；開了由 stop_gate 給，bridge 現在會轉出它的 HINT 行（以前只留 REMIND／INVALID）。提醒排進 `.bridge_state`，下一次 PreInvocation 顯示；狀態寫在 `<專案>/.dw_state/`。
- 行為改變（KI-161 ④，層別全部）：agy 的 PostToolUse 稽核（`agy_audit.py hook-append`，以及從 transcript 重建的 `build`）在 Antigravity 寫檔工具改了專案規則檔後，多記一行 `kind=rule_change`（只記檔案和輸入的 sha256，不記新內容）：基板認得的 `GEMINI.md`、`AGENTS.md` 等名稱，加上基板名稱表抓不到的 `.agent/rules/*.md`、`.agents/rules/*.md`。讀檔、改其他檔、寫失敗都不記；雜湊鏈照常可驗。
- KI-190（層別全部）：新增 `adapters/antigravity/agy_reader.py`，基板 `quota_report.py --reader <它> --transcript <brain/對話資料夾>` 從此讀得到 Antigravity 的 transcript（每個 PLANNER_RESPONSE 一次呼叫，`cache_read_tokens` 對到基板的讀快取欄，`run_command` 照基板規則算成跑測試；不是數字的值算 0 並標 PARTIAL）。子代理分不出來（Antigravity 的子代理是另一個對話資料夾），都算主對話。
- KI-138、KI-159、KI-160、KI-189（層別含變體）：外掛的 `dw-dispatch` 技能寫明工單要填 C0（先查現成）、「程式／AI」、「測試計畫」，派工 prompt 寫明交件只用最後一則回覆、不用 `send_message`、worktree 給絕對路徑；`dw-worker` 代理同樣寫明。只改文件。
- KI-178（層別 base＋cld）：不另做。Antigravity 沒有 start_session 這類開新對話的工具，H-178S 不會觸發；跨對話訊息上限（H-178M）已由 A8 經 `send_message` 計數提醒。
- 行為改變（A8 後續修正）：A8 起 Hook 會問 rule_hints，它把每輪狀態寫在 `<repo>/.dw_state/rule_hints_rounds.json`；`agy_hook_bridge` 收尾檢查原本把這個檔當成「RESUME_STATE 之後改過的工作檔」，工具一用完收尾就要求更新 RESUME。現在 `.dw_state/`（DW 自己的執行狀態）不算工作檔；真正的工作檔照舊會要求更新。

### 從 4.x 升級

- 先照基板 5.0.0 的「從 4.x 升級」做（`CHANGELOG-upstream.md` 的 5.0.0 段），再做下面變體自己的步驟。
- 重跑一次 `agy_setup.py --apply`（同樣的參數）：裝上 `VARIANT.json` 列的 Hook 和 PostToolUse 稽核（`kind=rule_change`）。
- 比對擋下訊息原文的腳本：規則代號改了，`G43` → `AG43`，`SG-SELF-APPROVE` → `AG_SG_SELF_APPROVE`，`SG-HOST-LOG` → `AG_SG_HOST_LOG`，`SG-PRELOCK-OPTION` → `AG_SG_PRELOCK_OPTION`；寫 `AGENTS.md` 被擋時由 `[G40]` 改印 `[AG40]`。判斷本身不變。

### 延後

- 沒有（已知問題總表沒有未結的列）。

### 經決定延後或不做（總表已關閉）

5.0.0 發版時，已知問題總表 278 列中 271 列已完成並附修前失敗、修後通過的證據；下面 7 列依決定表延後或不做，在總表裡已關閉：

- KI-027（P0，延到下一版）：cdx 在真實 Codex Desktop 上的實測還沒做（hook 自動信任、真實對話、Stop hook 路徑、hook 逾時加長後要不要重新信任、workspace-write 沙箱會不會擋寫設定）。目前只用合成輸入驗過。
- KI-149、KI-150、KI-151（P2，延到下一版）：一個使用中的專案同步 4.0.x 的剩餘工作：一份提案和 BRIEF 定稿、容器登入與小工單實測、一條被引用規則的出處補寫和它的回歸測試。
- KI-278（P2，延到 5.0.x）：實跑發現三處說明不足：`stop_gate wake --write` 會直接建立作業系統排程，指令旁沒寫明；手動刪掉 `.dw_state/wake_os.json` 後要重跑才恢復狀態；cld 的 brief 沒經過 spec_gate 時顯示 UNVERIFIED，但沒寫下一步。三項都不影響安全。
- KI-131、KI-144（P2，不做）：`trace_report --impact` 和 OTel gen_ai 欄位，評估後決定不做。

跟隨基板 5.0.0 改到的規則檔：docs/02、docs/04、docs/06b、docs/07、docs/10、docs/11、docs/12、docs/12a、docs/14、docs/15、`templates/AGENTS.md`、`guard_rules.json`，以及本變體的 `adapters/antigravity/rules/director-work.md`、`adapters/antigravity/plugin/director-work/skills/dw-bootstrap/SKILL.md`。改了什麼見 `CHANGELOG-upstream.md` 的 5.0.0 段；變體自己的改動在上面各段。

對齊初衷：初衷 5（成品要真的對：每條防護都有修前失敗、修後通過的證據）；不誤擋（每條擋下都有合法出口）；變體跟著基板同步，規則 ID 加變體前綴，升級步驟寫清楚。

## 4.0.1+agy.9 — 2026-12-05

這一版接著 4.0.0+agy.8，合三件事：跟上基板 4.0.1（PATCH，公開發版 commit `6ed4b2d`，標籤 `v4.0.1`）；GitHub 自動測試的修正（4.0.0+agy.8 的兩個自動測試流程在 GitHub 的 Windows 測試機上失敗，本機全過）；工單 WO_AGY_DSH_NO_MANUAL_STEPS（PO：「不要讓使用者多做事情」）：使用者層設定不再叫使用者手動貼，改由代理在 PO 對話同意後自己寫。

### 跟上基板 4.0.1（CI runner 修正）

- 基板 4.0.1 的 `tools/container/run_worker.sh`、`tools/container/worker_clone.sh` 逐位元組帶進來；`tools/selftest.py` 是本變體的覆寫（只改 README 兩處問句），照基板 4.0.0 到 4.0.1 的差異逐行改過，和基板 4.0.1 仍只差那兩處。修了什麼見 `CHANGELOG-upstream.md` 的 4.0.1 一節：Git Bash 暫存資料夾改用 `cygpath -m "$TEMP"`、container 測試用 `os.path.samefile` 比資料夾、B8g 突變測試只在 PATH 找程式、dns_allow 要 UDP 和 TCP 都綁得到。CI 修正還沒發版時暫時加的兩個 container 覆寫拿掉，現在和基板相同。
- `BASE_VERSION` 改成 4.0.1，`VARIANT_SYNC.md` 的 `BASE_COMMIT` 改成 `6ed4b2d`，`CHANGELOG-upstream.md` 換成基板 4.0.1 的；`README.md`、`CHANGELOG.md`、`VERSION`、`tools/selftest.py` 四個覆寫照基板 4.0.1 重審（基板只改了版號、系列表、CHANGELOG 和上面的測試修正），`base_sha256` 換新。
- adapter 測試 2 項（`setup --copy-tools re-enables copied tools`、`setup worktree uses primary DIRECTOR/`）：`selftest_antigravity.py` 拿沒解析過的 `DIRECTOR` 路徑去比，runner 的 TEMP 是 8.3 短路徑（`RUNNER~1`），`agy_setup.py` 寫進 hooks.json 和印出來的是解析過的長路徑，所以對不上。改成先用 `os.path.realpath` 取得同一種寫法再比。`agy_setup.py` 本身沒錯，沒改。
- 轉接層的版本字樣（各工具開頭說明、`agy_setup.py` 與 `agy_audit.py` 的備用版號、外掛 `plugin.json`、README）改成 `4.0.1+agy.9`；記錄某一版做了什麼的註解照舊寫 `4.0.0+agy.8`。
- 根目錄 README 系列表改成目前版號：基板 `4.0.1`、cld `4.0.1+cld.4`、dsh `4.0.1+ds.10`、cdx `4.0.1+cdx.16`、agy `4.0.1+agy.9`。

### 免手動（WO_AGY_DSH_NO_MANUAL_STEPS）

PO：「不要讓使用者多做事情」。使用者層設定不再叫使用者手動貼，改由代理在 PO 對話同意後自己寫。

- 新增 `agy_setup.py --apply-user-snippet [all|statusline|hooks]`：寫 `~/.gemini/config/hooks.json`、`~/.gemini/antigravity-cli/settings.json`。不加 `--apply` 只印計畫（`AGY_USER_SNIPPET: DRY_RUN`）；加 `--apply` 時先逐位元組備份（`<檔名>.agydw-<時間>.bak`），只合併本套件、本專案的項目（別的專案或使用者自己的項目印 `SKIPPED`，不覆蓋；使用者設的 `enabled: false` 保留），寫完重讀核對，最後印 `AGY_USER_SNIPPET: APPLIED backup=… changed=… skipped=…`。設定檔壞掉或備份失敗就 `FAILED`，什麼都不寫。不帶開關時照舊不碰使用者層。
- 開始提示詞第 3 點加同意句：「我同意你把本套件的 statusLine／Hook 寫進 `~/.gemini/`（只限這些、寫前備份）」；第 0 點小白安裝行註明 CLI 加 `--apply-user-snippet statusline`。
- `adapters/antigravity/README.md`：DW6「由操作者加 `--director-no-edit`」改成總監自己重跑；`--user-snippet`「先問 PO 同意再手動套用」改成 PO 在對話同意後由代理用 `--apply-user-snippet` 寫入；使用者層表格同步改寫。
- `selftest_antigravity.py` 新增 `test_apply_user_snippet`（12 項：不帶開關不寫、乾跑不寫、寫前備份且與原檔相同、只動本套件項目、重跑不重寫、別的專案不覆蓋、使用者自己的 statusLine 不覆蓋、壞檔與備份失敗都不寫、備份在寫入之前）。
- 小白必讀鏈仍 PASS 且留 ≥ 1,024 B（README 順手精簡三處用字）。
- R6 `spec_gate.py approve` 仍只有使用者本人能跑（總監裁定：安全設計不改；Antigravity 沒有 `UserPromptSubmit`，hook 證明不了是本人核准）。改成使用者最省事的做法：使用者說卡對後，總監把完整一行（Python 與檔案都用絕對路徑）印給使用者複製，貼到終端機跑；Antigravity 對話框沒有 `!` 直接跑的方式（2026-12-05 查官方文件與本機內建說明），App 2.0 用側邊面板 **+** → **Terminal**（或 Ctrl+J）。寫進 `adapters/antigravity/README.md` 第三節、`dw-bootstrap` SKILL 第 4 步（不再寫「總監執行 approve」）、`.agent/rules/director-work.md` 的 Antigravity 段（`agy_rules_sync.py` 重新產生，459 B ≤ 500 B）、開始提示詞第 4 點（「規格核准這一步要我自己在終端機跑一行，你給我完整指令」）。
- `selftest_antigravity.py` 新增 `test_approve_user_line`（5 項，含 4 個 mutation；印給使用者的那一行若由代理自己跑，hook 照樣擋）。

### 遷移

- 從 4.0.0+agy.8 升上來：基板 4.0.1 不用做任何事（見 `CHANGELOG-upstream.md` 的 4.0.1「遷移」）。要讓代理寫使用者層設定時，在對話裡同意後由代理跑 `agy_setup.py --apply-user-snippet`（先不加 `--apply` 看計畫）；不同意就照舊，什麼都不用做。

### 對齊初衷

- 成品要真的對（初衷 5）：測試在 GitHub 自動測試和本機都要真的測到，不放寬比對。
- PO：「不要讓使用者多做事情」：能由代理做的設定，PO 同意後代理自己做，不叫使用者手動貼。

## 4.0.0+agy.8 — 2026-12-05

對齊最終凍結基板 `DIRECTOR-WORK 4.0.0`（commit `80942a9`，涵蓋 P-RESEARCH / P-LANG / P-PLAIN / R-01..R-15 / N1..N18 / DW6 / B7 / B8a–B8g / B9a–B9e；先合 `05401d3`，再合 `8fc76ba` 帶入 B8e–B8g，再合 `564826f` 帶入 B9a–B9c，再合 `8505dd2` 帶入 B9d，最後合 `80942a9` 帶入 B9e）；Antigravity 轉接層在 `adapters/antigravity/`，根目錄另加 `VARIANT_SYNC.md`、`CHANGELOG-upstream.md`、`BASE_VERSION`、`.github/workflows/antigravity-adapter.yml`，覆寫 4 檔（`README.md`、`CHANGELOG.md`、`VERSION`、`tools/selftest.py`），其餘基板檔與 `80942a9` 逐位元組一致，並再次通過 3.0.0 獨立審查三項反例回歸驗證（P1-1 G53、P1-2 `--beginner`、P1-3 R6）。

### 與上游 `4.0.0`（`80942a9`）逐項處理對照

| 上游項目 | 怎麼處理（沿用／改寫／替代） | 說明 |
|---|---|---|
| **P-LANG（含 DW1）** | 改寫轉接 `agy_hook_bridge.py` + `agy_setup.py` | `SessionStart`/compaction 注入 `LANG:`＋`NOW:`；`Stop --lang-hook` 呼 `lang_check --hook stop`；Antigravity 無 `UserPromptSubmit`，於 `PreInvocation --lang-hook` 檢查上一則回覆並 SHA-256 去重；`INDEX.md` 同步「回報語言」 |
| **N10 共用規則單一來源** | 新增 `agy_rules_sync.py`（不用 `ruler`） | 純 Python stdlib 由 `templates/AGENTS.md` 單向產出附閉合 `trigger: always_on` YAML frontmatter 的 `.agent/rules/director-work.md`；另提供 `--split-agents-md`（根目錄 `AGENTS.md`＋`@../../AGENTS.md`）防雙重載入 |
| **R-13 額度重置時間** | 新增 `agy_usage.py --record-statusline` / `--reset-plan` | CLI `statusLine` 官方有 `quota.<bucket>.reset_time` / `reset_in_seconds` 寫入 `usage.json`（`source=official`）；App/IDE 無官方本機檔，提供 `--pacific-fallback` 依美國太平洋時間午夜（含 PST/PDT）計算並標 `(推算)`（未開啟時嚴守 `RESET_AT: UNKNOWN`） |
| **DW6 總監不改專案檔** | 轉接 `agy_guard.py --director-no-edit` | 透過 `tools/hook_guard.py --hook pre-tool` 檢查 `DW_SESSION_ROLE=director`、`runtime.roles.director_sessions` 與 `.sessions.json`，於 PreToolUse 強制攔寫 |
| **N1 / N3 / N7（D01–D06）** | 轉接 `agy_guard.py` + `agy_setup.py --runtime-guard` | 串接 `pause_ctl hook pre-tool`、`usage_line --hook pre-tool` 與 `hook_guard --hook pre-tool`（展開 `apply_edits`/`run_checks`）；`--beginner` 保留 P1-2 `--hard-only` |
| **N13 / N16 / N17 / R-05 停工檢查** | 轉接 `agy_hook_bridge.py stop-check` | `--stop-gate`（`stop_gate --hook stop`）與 `--round-guard`（`round_check --hook stop --across`）搭配既有 `G6` RESUME_STATE 檢查，遇違規單次 `continue` 不循環 |
| **N11 規則載入紀錄** | `SessionStart` 替代實作 | Antigravity 無 `InstructionsLoaded` 事件，於 `SessionStart` 檢查閉合 `trigger:` frontmatter 後呼 `tools/doctor.py --rules-load-record`；子代理獨立載入標 `NOT_VERIFIED` |
| **N18 / P-PLAIN / P-RESEARCH / R-09 / N12** | 沿用基板 `80942a9` | 直接沿用 `tools/dwlock.py`、`lang_check.py --plain`、`scope_check.py`、`gate_check.py`、`safety_gate.py`、`base_sync_check.py --sync`；新增根目錄 `VARIANT_SYNC.md` |
| **版本號升級（B8a PEP 440）** | 改寫 `agy_version.py` ＋ 更新 `VERSION` | 採用 `4.0.0+agy.8` 接續 `3.0.0-agy.7` 遞增，禁止降回 `-agy.N` 或序號歸 `1`；外掛 `plugin/director-work/` 與轉接層文檔同步升版 |
| **B8e–B8g（Vale、G-19～G-21 換計畫檢查、Linux 修正、dwlock 開始時間、README `+` 版號、WSL bash 提醒）** | 沿用基板 `8fc76ba` | 工具與文件逐位元組沿用；本變體 README〈版號規則〉改用基板同款 `X.Y.Z+<標籤>.N` 句，`CHANGELOG-upstream.md` 換成 `8fc76ba` 原文，`BASE_SYNC.json` 三個覆寫檔重記基板雜湊 |
| **B9a–B9c（hook_guard／DW6 只讀 git 放行、pause_ctl、stop_gate N13、usage_line、dwlock 搶鎖、worktree merged、CARRY 提醒、bootstrap 錨定、中性教訓編號）** | 沿用基板 `564826f` | 工具、文件、範本逐位元組沿用；`agy_guard.py` 經 `tools/hook_guard.py --hook pre-tool` 串接，直接得到 B9a 修正，轉接層沒有覆寫任何 B9 改過的檔；`tools/selftest.py` 自動合併，只留 2 處 agy README 問句；`CHANGELOG-upstream.md` 換成 `564826f` 原文，`BASE_SYNC.json` 重記雜湊 |
| **B9d（`worker_clone.sh import` 不讓自動 gc 插進來、失敗附 git 原話、隔離 repo 放呼叫者暫存；`run_worker.sh` 用完清掉自己的暫存）** | 沿用基板 `8505dd2` | `tools/container/` 兩支腳本逐位元組沿用；`tools/selftest.py` 自動合併，B9d 新測試全數帶入，仍只留 2 處 agy README 問句；`CHANGELOG-upstream.md` 換成 `8505dd2` 原文，`BASE_SYNC.json` 重記雜湊 |
| **B9e（git 呼叫失敗一律說出結束碼和 git 原話、不再當成答案（14 處）；`pause_ctl stop` 與 selftest 清理不再用可能被重用的 PID 結束程序）** | 沿用基板 `80942a9` | `tools/` 的 doctor、setup_project_settings、delivery、gate_check、handoff、measure_guard、readme_check、release、scope_check、usage_line、worktree、pause_ctl 與 `tools/container/worker_clone.sh` 逐位元組沿用（轉接層沒有覆寫這些檔，`adapters/antigravity/` 也沒有用 PID 結束程序的地方）；`tools/selftest.py` 自動合併，B9e 新測試（test_git_fail_400b9e、帶建立時間比對的清理）全數帶入，仍只留 2 處 agy README 問句；`CHANGELOG-upstream.md` 換成 `80942a9` 原文，`BASE_SYNC.json` 重記雜湊 |

### 4.0.0 獨立審查修正（同版 `4.0.0+agy.8`，依 `RULING_AGY_REVIEW_400` P2 1–8）

- **P2-1 G53 補洞**：`agy_guard.py` 另擋 `[IO.File]::` / `IO.StreamReader` 等 .NET 讀法、萬用字元寫法（`~/.gem*/oauth*`、`~/.gemini/*.json`）、`vim`/`view`/`nano`/`code` 等編輯器、`7z`/`rar`/`Compress-Archive`、`git add -f`、`Get-Item`/`Get-ChildItem`，以及搜尋根目錄是／在／包住 `~/.gemini` 的 `grep_search`、`find_by_name` 與 `grep -r`/`rg`、整個 `.gemini` 資料夾的複製或打包。`list_dir` 只列檔名，照舊放行。README 寫明「擋常見讀法，不保證全部」。
- **P2-2 反引號**：命令含反引號時，`spec_gate_hook.py`（R6）與 `agy_guard.py` 同時用 bash 與 PowerShell 兩種規則判斷，取較嚴的結果（Windows 上的 ``echo `rm src/app.py` `` 在 BRIEF 通過前也會擋）。
- **P2-3 舊版號**：6 個轉接層檔頭改成 `4.0.0+agy.8`；`agy_audit.py` 的 `REBUILD_VERSION` 改從 `VERSION`（或安裝後的轉接層清單）讀，不再寫死。
- **P2-4 README 測試句**：`PO_PAGE_WANTED` 換成「用 Antigravity 的 ask_question 問我」與「待決的選擇題和成品截圖都記在 DIRECTOR/PO_PENDING.md」兩句，拿掉待決頁規則就會被抓到。
- **P2-5／P2-8 開局提示詞**：小白安裝指令補上 `--repo <REPO> --init-director`；必讀鏈重新量測（一般／小白都在 24,576 B 內，小白餘裕 ≥ 1,024 B）。
- **P2-6 文字一致**：〈新增〉改列 `adapters/antigravity/` 與根目錄另加的檔案；`VARIANT_SYNC.md` 引文改成與 README 相同的「都已併進」。
- **P2-7 小白模式擋不可逆 git**：`--hard-only` 仍擋 `G01`（強制推送）與基板 `D01`–`D03`（強制推送、`git reset --hard`、`git clean`，在 `agy_guard.py` 內直接檢查，`--config` 的 `danger` 設定照用）；DW6 在小白模式依基板設計預設不開，要由操作者加 `--director-no-edit`。`agy_doctor.py --probe-hooks` 的小白探針改成預期擋下強制推送。
- **測試**：`selftest_antigravity.py` 新增 `test_agy8_review_fixes`（G53 新讀法擋／放、反引號兩種殼、小白不可逆 git、版號），並以突變測試確認拿掉每個新偵測點後對應案例會放行。
- **網路工具暫停時可讀（REMERGE2 裁定）**：`agy_guard.py` 把 `search_web` 對應成 `WebSearch`、`read_url_content` / `view_content_chunk` 對應成 `WebFetch`（原參數與原名照留），所以 `--pause-hook` 暫停時和基板 4.0.0 B9a 一樣放行這三個讀取工具，`run_command` 寫檔仍擋；`selftest_antigravity.py` 新增 `test_remerge2_web_tools`，拿掉對應表的突變會被抓到。

- **對齊初衷（PURPOSE.md）**：所有轉接層對不支援的宿主介面（`UserPromptSubmit`、`InstructionsLoaded`、App 官方重置檔、`PostToolUse` 局部遮罩與 UI 實機觸發）皆誠實標示限制與 `(推算)`／`NOT_VERIFIED`，嚴格維持單一來源、24 KB 必讀鏈上限（一般/小白 CRLF＋`.agent/rules/director-work.md`）與獨立三環境測試零失敗。

---

## 3.0.0-agy.7 — 2026-11-28

對齊第三次凍結基板 `DIRECTOR-WORK 3.0.0`（commit `0e9ae22`，含 B1–B19、4 項小修與 F13 測試字面拆解）並承接 `build/agy-base` `af0e859`（agy P0 修正），另完成發版前獨立審查 P1-1..P1-3 修補與反例測試；所有 Antigravity 專屬適配、Hook、Plugin、Workflow 與自檢集中於 `adapters/antigravity/`，其餘基板檔與 `0e9ae22` 逐位元組一致。

### 與上游 `3.0.0`（`0e9ae22`）逐項處理對照

| 上游項目 | 怎麼處理（沿用／改寫／不做） | 理由 |
|---|---|---|
| `_common.py`（G1）、`exit_code_from`/`gate_status`（G2）、`usage_number`/`usage_partial`（D7） | 沿用（並於轉接層委派） | `adapters/antigravity/{agy_common,agy_audit,agy_usage}.py` 直接委派基板 `_common.py`，補齊 D7 `partial` 與 G2 `INVALID` |
| B1（`scope_check --candidate`）、B2（`gate_check` `RESULT: FAIL`＋`N failed`）、B4（`order_limits`/`protected_tests`） | 沿用基板（已刪除 `agy_gate_extra.py`） | 三項皆已併入基板 `0e9ae22`，轉接層全面改用 `tools/scope_check.py` 與 `tools/gate_check.py` |
| B15（`VARIANT.json` `default_strength`）＋ B19（`.agent/rules/` DW 段落計入必讀鏈） | 沿用＋新增 `VARIANT.json` | 新增 `adapters/antigravity/VARIANT.json` 宣告 `standard` 與 `.agent/rules/director-work.md` DW 段落，由基板 `safety_gate.py` 與 `memory_size_check.py --rules-file` 實測 |
| B6/B7/B16（`tools/base_sync_check.py`、`tools/readme_check.py`、`upstream_300`）＋ `0e9ae22` F13 字面拆解 | 沿用基板 | 撤掉 `tools/selftest.py` 的 `upstream_300` 覆寫並同步 `0e9ae22` F13 拆解行（僅留 2 處非 Claude README 語句對齊）；`adapters/antigravity/base_sync_check.py` 改為委派 `tools/base_sync_check.py` 的薄入口 |
| `spec_gate.py`（R6/R7/C1）、`safety_gate.py`（D1） | 沿用＋轉接層實作 Hook | `spec_gate_hook.py`＋`GATE_RULES.json` 於一般與 `--beginner` 模式強制無快取、Fail-Closed 執行 R6 |
| `bootstrap_repo.py`（D6/B13）、`R3` 專案內 `DIRECTOR/` | 沿用＋改寫 `agy_setup.py` | 總監目錄放 `<REPO>/DIRECTOR/`（`DIRECTOR/.gitignore`＋共通 `info/exclude`），工作區規則放 `.agent/rules/director-work.md` |
| `handoff.py`（R5/C3/C10）、`delivery.py`（C2/C4）、`worktree.py`（D3/G6）、`install.py`（C7） | 沿用＋轉接層 manifest | `agy_setup.py` 委派 `install.py` 安裝 `DIRECTOR/tools/`；`agy_hook_bridge.py` 呼 `_common.same_repo`；換手盲測分數詳見下節 |
| B3/B5/B8–B14/B17/B18（`release.py`、`loop_guard.py`、`dispatch_check.py`、`status_gen.py`、`privacy_scan.py` 等） | 沿用基板 | `B11` 所列 Claude 專用檔照基板清單同步保存（`hook_guard.py` 由 `agy_guard.py` 載入）；新增 `agy_version.py` 強制 `-agy.N` 遞增 |
| `README.md`、`CHANGELOG.md`、`VERSION`、`tools/selftest.py` | 轉接覆寫（4 份） | 登記於 `adapters/antigravity/BASE_SYNC.json`，由 `tools/base_sync_check.py` 核對 |

### 獨立審查 P1 修補（3.0.0-agy.7 發版前補強）

- **P1-1（G53 shell oauth 讀取）**：`agy_guard.py` 與外掛 `seatbelt_hook.py` fallback 皆補充 shell 指令解析（涵蓋 `cat`/`type`/`Get-Content`/`Copy`/`curl -d @`/輸入重導 `<` 與 `run_checks` MCP）攔截 `.gemini` / `oauth_creds.json`，同時維持 `echo "oauth_creds.json"` 放行。
- **P1-2（`--beginner` 保留硬性護欄）**：`agy_setup.py` 於 `--beginner` 模式保留 `agydw-guard --hard-only`（只放寬軟提醒與詢問，`G00`/`G50`–`G53`/`PROTECT`/worker `G43` 在全模式硬性拒絕），並同步 `agy_setup_check.py` 與 `agy_doctor.py` 探針。
- **P1-3（R6 唯讀白名單旗標防護）**：`spec_gate_hook.py` 事前阻擋 `sort -o`/`--output`/`/o`/`--compress-program`、`tree -o`/`--output`、`git grep -O`/`--open-files-in-pager`、`git -c`/`--exec-path`/`--ext-diff`、`command rm`、`less -o`、`bat --pager`、`file -C`、`printf -v` 與 PowerShell ScriptBlock `{...}`，並在 `selftest_antigravity.py` 納入上述反例測試。
- **更正（5.0.0 KI-119／KI-120，3.0.0 複審 P2-8）**：上面 P1-1、P1-3 寫得像全面攔截，實際不是。3.0.0 複審實測：P1-1 只擋寫出完整路徑的讀法，萬用字元、整個資料夾、搜尋工具的根目錄都沒擋（P1-C，已在 3.0.0 發版前補）；`${HOME}`、`iconv`、`find -exec`、`xargs`、變數、`ln -s`、`mcp-oauth-tokens.json` 到 5.0.0 才補。P1-3 只擋寫全名的旗標，縮寫（`sort --outp=`、`git grep --open=`）和 `tree -R`、`less "+|sh"` 沒擋（縮寫在 3.0.0 補，`tree -R`、`less +` 在 5.0.0 補）。兩者都是照字面比對，擋常見讀法，不保證全部；還擋不到的寫法列在 `adapters/antigravity/README.md`「三、R6 與已知邊界」。

### 換手盲測（DW → agy）

- 2026-11-28：實測 **DW → agy** 15 題換手盲測（以 `tools/handoff.py export` / `verify` / `quiz` 建立隔離專案，僅提供專案根路徑、一句話接手提示詞與 15 題由獨立 `research` 子代理盲答），`tools/handoff.py score` 計分結果為 **15/15 PASS**（門檻 >= 14/15）。

### `NOT_PORTED`（Antigravity 宿主差異）

- 無 `autoCompactWindow` 與免費 CLI `context_probe.py`（改以 `agy_usage.py` ＋ `CHECKPOINT` 自動重注 `RESUME_STATE`）。
- `.agents/hooks.json` `PostToolUse` 不支援原地回寫 `updatedToolOutput`（改由 `PreToolUse` `agy_guard.py` 與 `audit_log.py` 寫入遮罩）。
- 專案無法以設定檔停用使用者全域 Plugin；Windows AppContainer 預設仍可讀取家目錄外路徑。

### 對齊初衷與致謝（Credits）

- 本版落實 R3（專案內 `DIRECTOR/` ＋ `.agent/rules/`）、R5（`INDEX.md` 單一換手入口）、R6（`spec_gate_hook.py` 無快取硬閘門）、G3（單一 `post-tool` 處理）、G5（必讀鏈 ≤ 24 KB）、G6（`same_repo` Stop 防護）與 D7/G7（單遍串流＋`partial` 用量誠實標記）。
- Credits：上游 `DIRECTOR-WORK`（`3.0.0`），以及 `dsh-DIRECTOR-WORKER`、`cdx-DIRECTOR-WORKER`、`cld-DIRECTOR-WORKER`。

---

## 2.6.0-agy.6（2026-11-24）

- 修復 `agy_guard.py` Fail-Closed、MCP 原生工具攔截、`find_by_name` 與 PowerShell `-Path:` 參數繞過；修復 `agy_usage.py --project-dir --include-subagents` 子代理漏計與單遍串流優化（+25 MiB 樣本記憶體降至 0.02 MiB）；修復 `gate_check.py --final` 對 `RESULT: FAIL` 假通過；並合併 P0 修復 `gate_verify_workflow.py` 無結束碼或多重結束碼回傳 `INVALID`（`af0e859`）。
- 對齊初衷（PURPOSE.md）：落實 Fail-Closed 與工具不替代真相（不猜測無結束碼或失敗的 E2E、實測修補安全邊界）。

## 2.6.0-agy.5（2026-11-24）

- 外掛 `seatbelt_hook.py` 獨立可攜式隔離、工作區與外掛結構精簡（G5）、版本化防碰撞工具升級與 30/30 自檢強化。
- 對齊初衷（PURPOSE.md）：降低常駐 token 膨脹並隔離不可靠邊界，維持安全護欄不因重構失效。

## 2.6.0-agy.4（2026-11-24）

- 強化 P1 稽核重建、`agy_setup.py` 跨進程互斥鎖、Worktree Stop 綁定（G6）、`agy_usage.py` `workspacePaths` 歸屬（G7）、Skills 對齊與 Ubuntu `python3`-only CI 檢查。
- 對齊初衷（PURPOSE.md）：確保多工與 worktree 下不丟失狀態、用量誠實歸屬且跨平台無預設路徑假設。

## 2.6.0-agy.3（2026-11-24）

- 強化候選提交 `scope_check --candidate`、transcript 終態分類、獨立狀態隔離與版本升級預檢。
- 對齊初衷（PURPOSE.md）：在乾淨工作副本也可核實範圍並防止驗收與狀態混線。

## 2.6.0-agy.2（2026-11-24）

- 對齊官方 Antigravity plugin schema、補齊 `seatbelt_hook.py` 與非破壞性 `.agents/*.json` 合併邏輯。
- 對齊初衷（PURPOSE.md）：保留使用者既有設定且僅於工具層落實防呆。

## 2.6.0-agy.1（2026-11-24）

- 首個 Antigravity 完整移植版（Plugin、PreToolUse/PostToolUse/PreInvocation/Stop 雙段式橋接、hash-chained `agy_audit.py` 與 `agy_usage.py`）。
- 對齊初衷（PURPOSE.md）：建立工具級閘門、不可竄改稽核與可重現的用量盤點。
