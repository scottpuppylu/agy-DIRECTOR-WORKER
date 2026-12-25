# 12 只靠聊天做出成品：模式、初衷卡、選擇頁

服務 `PURPOSE.md` 初衷 8。不列入每輪必讀：建置時讀一次，談需求、開選擇題、寫工單時再讀。談需求前必讀的短段在 `docs/12a`（小白模式的必讀鏈），本檔是它的細節。

## 規則

### 一、先選模式

1. 使用者貼完啟動提示詞，總監的**第一則回覆只問一題**：一般模式還是小白模式。各附一句說明：
   - **一般模式**：會看到 plugin、工作線、設定這類技術問題，由你決定。
   - **小白模式**：你只要說想做什麼、看起來對不對；技術的事總監照預設決定，做完告訴你。
   啟動提示詞已經寫明模式，就不再問。
   選了小白模式，**同一輪**就開始談需求：只做唯讀確認、在專案的 `DIRECTOR/` 寫最少狀態（不進 git），問第一個需求問題；完整建置延到談完需求、開第一位 worker 前（`BOOTSTRAP`「小白快速路徑」）。一般模式維持原順序。
2. 記錄：第 3 步建好 `DIRECTOR/` 後，寫進 `director_work.json` 的 `"mode": "general"` 或 `"beginner"`，和 `DIRECTOR_OPERATING_RULES.md` 開頭；在 `DECISION_REGISTER.md` 登記成 PO 指示。使用者之後隨時能換模式，換了照樣登記。
3. 兩種模式的安全底線一樣：推送、公開、付費、刪除、帳號、影響其他專案的設定，都要使用者同意（`docs/08`）。小白模式只是把問法換成白話，例如「要把成品放到網路上讓別人看嗎？」，不是跳過。

### 二、小白模式改了哪些步驟

| BOOTSTRAP 步驟 | 一般模式 | 小白模式 |
|---|---|---|
| 3、4、7、8、10 建置 | 照順序做完才談需求 | 快速路徑：談完需求、開第一位 worker 前才做（壓縮門檻只設定那位 worker 的資料夾） |
| 6 待決頁 | 第一則回覆之前發布網頁並置頂，題目同時記進 `PO_PENDING.md`、在聊天問 | 同左，問法用白話；用不了或使用者說不要，在聊天問、總監存進 `PO_PENDING.md`（`docs/11`「待決頁網頁的授權與備援」） |
| 7.7 `hook_guard.py` | 問要不要裝 | 不問；只裝擋刪對話紀錄的 G54：開第一位 worker 前，第 7 步那一行加 `--guard-only G54 --guard-mode block`（5.0.0） |
| 9 無關 plugin | 列清單問 | 不問；`plugins_off` 留空，什麼都不關 |
| 12 工作線編制 | 草案問 PO | 總監照 `docs/05` 定第一批（通常一條 worker 線），登記 DD，寫進初衷卡「由總監決定的事」；開線的同意併進「卡片對，請開助手」那一句，不另外問 |
| 13 第一份回報 | 六點，含技術數字 | 三句白話：準備好了、接下來要聊需求、有什麼要你在對話裡點頭的；技術細節只寫在檔案；快速路徑下併進那一則 |
| 每次問問題 | 可以問技術問題 | 問他看得懂、答得出來的；技術的事總監自己決定並登記 DD |

### 三、談需求，寫專案初衷卡

1. 開工前一定先有 `DIRECTOR/BRIEF.md`（`templates/BRIEF.md`），兩種模式都一樣。已有 `LOCKED` 的卡就跳過這一節。
2. 照 `docs/12a` 第 1、2 點和使用者一起想；怎麼問、問幾題由總監決定，集中一次問完，不用術語追問。他連兩次說「不知道」「你決定」，就把他會碰到的幾個決定和你的預設列出來，請他只改不對的。
3. 給他看之前，把卡片單獨給沒看過對話的代理讀，問「哪裡要用猜的、猜錯會差很多」；答案補進卡、自己決定，或併入一次問，小東西不用。談到表裡每一列都填得出來，就把整張卡用白話貼給使用者看，問「這樣對嗎？」。使用者說對，才把狀態改成 `LOCKED`、記下時間（讀系統時鐘）和使用者的原話、在 `DECISION_REGISTER.md` 登記，再由代理跑 `spec_gate.py approve --from-chat --brief <WS>/DIRECTOR/BRIEF.md`（工具自己找這個對話的紀錄，6.0.0 KI-352；別的平台的紀錄檔用 `--transcript <檔>` 指定；事後補記也一樣要指到他那句原話（更早的對話也會找），有紀錄卻找不到，工具不讓過、列出來，去問他；平台根本沒有紀錄可查的，照 `docs/02` 標 UNVERIFIED 並列出來，只限核准規格和鎖卡；只在代理自己的訊息裡就拒絕。規格閘門 hook 會自動核對並記下核准的版本不用跑這行，被擋時照它印的做）。只算整張卡寫好給使用者看之後他說的原話；之前說的，或「先別核准」「要核准嗎？」「核准規格？」這類否定和問句都不算（KI-209／KI-210）；他說的不只是那句話、或之後又說了話，工具印 `READ_FIRST` 和完整原文，代理讀完確定是核准，再加 `--read <編號>` 跑一次（6.0.0 KI-372；意思由代理讀，程式不猜）。卡貼在對話裡、使用者說對才第一次寫成 LOCKED 的，原話要是使用者寫卡前最近一則訊息；更早說的不算，要再問一次（KI-223）。卡上「未決事項」沒清掉、「現成方案調查」空白、或卡在確認後又改過，`gate_check --hash` 就不印 DISPATCH 行、`dispatch_check --log` 判 FAIL（3.0.0，兩種模式都一樣，不靠 hook）。要同時問開工，照下面第 6 點。
4. **第一版由使用者確認才開工；之後總監可以依使用者說的話滾動更新內容，不用他再確認**（`docs/12a` 第 5 點）：版次 +1，改版紀錄寫依據哪一句、改了什麼，重存快照、重算指紋再派工，用 `spec_gate.py approve --director --quote "他說的那句"` 存檔，並用白話告訴他（KI-406）。碰到「絕對不要」這類同一點列的，先問他、重新確認。
5. 有選擇頁時，把卡的摘要同步寫進 db 的 `brief/current`，讓使用者隨時看得到。
6. **一句回覆同時確認卡和授權開工**（兩種模式都適用）。把卡和開工說明放在同一則貼出，說清楚：第一批做到哪裡就交給你看、開幾位 AI 助手、用現有的 Claude 額度與額外費用（沒有就寫 0 元；時間只是估計就標「估計」；讀不到用量就說不知道）、會新增或修改哪些檔案和在哪份工作副本、公開、上傳專案內容、付費要另外問。貼卡前只備好首批工單草稿；鎖卡後、開第一位 worker 前，才跑 `gate_check --order` 和追溯核對（小白快速路徑此時 `tools/` 還沒建）；Strict 的規格審查要在貼出前做完（`docs/11`）。同一筆待決項（`templates/PO_PENDING.md`）記下卡的版次、首批工單的版次與雜湊、工作線與範圍。範本（以店員班表為例）：

   > 我把第一版整理成這張卡。它是給店員上班前看的。打開後按一下「今天」，就能看到今天的範例班表。用測試資料，先做到這個流程能用。顏色等你看到畫面再選。
   >
   > 如果你同意，我會請一位 AI 助手做這一批，再做一次獨立檢查。會用你現有的 Claude 額度，額外費用是 0 元。約 20 分鐘是估計，做到可以查看第一版就先交給你。
   >
   > 我會在專案的本機工作副本新增 `index.html`，並加上這份副本的本機設定 `.claude/settings.local.json`；Git 的本機忽略清單會加兩列，讓設定檔和 `DIRECTOR/` 留在本機。工單和檢查紀錄放在專案裡的 `DIRECTOR/`。公開、上傳專案內容或付費各自需要另外同意。
   >
   > 如果卡片對，而且你要我現在開工，回「**卡片對，請開一位 AI 助手做這一批**」就可以。想先改內容，直接說哪裡要改。

   使用者的回覆照下表判讀，兩個決定仍分別登記在 `DECISION_REGISTER.md`：

   | 使用者回覆 | 狀態 | 總監做什麼 |
   |---|---|---|
   | 只說卡對（沒說要開工） | `LOCK_ONLY` | 鎖卡；開工之後另問 |
   | 卡還是草稿，或貼了他還沒確認，就說「開工」 | `NO_START` | 不開線；還沒貼就先貼卡，問「這樣對嗎？」 |
   | 明確說卡對、而且要開一位助手 | `LOCK_AND_USER_ASKED` | 依序：記錄同意並鎖卡 → 核對範圍和工單雜湊跟貼出的一致 → 建 `tools/`，跑 `gate_check --order` 和追溯核對 → 做完開線前準備（壓縮設定，`BOOTSTRAP` 第 7 步）→ 寫 `DISPATCH` → 同一輪 `start_session` |
   | 只回「收到」「好」這類，看不出在確認哪一件 | `NO_START` | 當作還沒答，換一句白話問清楚一次 |
   | worker、計時器或 Artifact 喚醒的那一輪 | `NO_START` | 只能留提案卡（`docs/11`） |
   | 核准後範圍或工單雜湊變了 | `NO_START` | 重新貼出說明，再問一次 |
   | Strict／Standard 規格審查沒做完 | `NO_START` | 先審完再貼 |

7. **卡可以只鎖第一階段**。`templates/BRIEF.md` 有選填的「第一階段」：B 表只填這一階段已確認的使用者、核心動作、限制和可觀察的驗收；一開始就會影響能不能用的要求（無障礙、品牌）照常列 B。配色、字型、版面這類看過才知道的事，放在卡上的「待預覽」，**不編 B 號**：`trace_report.py` 把表格每列第一欄的編號都當待做需求，編成 B-6 會一直列在「沒有工單的需求」。第一個預覽先走成品檢查（`docs/07`），讓使用者實際完成核心動作；有東西可以看（真實畫面，或標明的小樣）就能請他選，小樣放在真的畫面、用真的資料，方案要真的不一樣（只換顏色不算），並說推薦哪個；連回既有的 B 號。選擇若會改到 B 項，照第 4 點更新。
8. **追溯指令**：派工前、每個 gate 前，卡和決策登記表一起查：

   ```text
   python -I -X utf8 <WS>/DIRECTOR/tools/trace_report.py --orders <WS>/DIRECTOR/orders --reports <報告資料夾> --decisions <WS>/DIRECTOR/BRIEF.md --decisions <WS>/DIRECTOR/DECISION_REGISTER.md
   ```

   舊專案還沒有 `DECISION_REGISTER.md` 才只給 `BRIEF.md` 一個，結果和以前相同。「沒有工單的需求」只有 B 開頭的列算待排項目；DD、PO、OD 的列只是決策紀錄，列出來不代表缺工單。

### 四、待決頁網頁：要使用者選的放這裡

適用：中途有兩個以上做法、使用者看了才能決定的事，例如 A 風格或 B 風格、版面、配色、角色長相。不適用：純技術選擇（總監自己決定）、要使用者動手的事（照 `docs/03` 待決頁）。

前提：網頁在第一則回覆之前就發布並置頂（`BOOTSTRAP.md` 步驟 6；啟動提示詞已同意），網址看 `DIRECTOR_STATE.md` 的 `PO_PAGE_URL`。`PO_PAGE_URL: NONE` 時走聊天和本機 `PO_PENDING.md`（`docs/11`「待決頁網頁的授權與備援」）。選擇題和成品截圖放同一頁。

1. **發布**：複製 `templates/choice_page.html`，用 Artifact 工具發布，`capabilities` 給 `{"db": {}, "user": {}, "assets": {}, "comments": {}}`（`comments` 用來叫醒總監，見第六節），`icon` 用 `checklist`，`pin: true`。私人頁面，只有使用者看得到；網址寫進 `DIRECTOR_STATE.md` 的 `PO_PAGE_URL`（置頂結果寫 `PO_PAGE_PINNED`，`BOOTSTRAP` 第 6 步第 3 點），第一份回報附上。
2. **開題**（2.1 起）：題目內容和題目狀態分開放。先用 `ArtifactData` 寫一筆版本 `choiceRevisions/<編號>-r<版>`，寫了就不再改：

   ```json
   {"questionId": "CH-01", "revision": 1, "snapshotHash": "sha256:<register 印出的值>", "brief": ["B-2"],
    "title": "主畫面要哪一種風格？", "question": "兩種都照初衷卡 B-2 做，差在感覺。",
    "options": [{"key": "A", "label": "A 明亮", "desc": "白底、大字", "image": {"url": "<圖>", "caption": "A 的主畫面"}},
                {"key": "B", "label": "B 沉穩", "desc": "深色、細線", "image": {"url": "<圖>", "caption": "B 的主畫面"}}],
    "recommended": "A", "why": "B-1 說主要在白天用手機看，亮底比較清楚。"}
   ```

   再寫 `decisions/<編號>`：`{"code": "CH-01", "status": "open", "priority": 1, "revision": 1, "snapshotHash": "sha256:…"}`。
   - `snapshotHash` 用 `choice_reconcile.py register --snapshot <這一版的 JSON>` 算，同一份也記進本機帳本（第六節）。
   - **改題就開新版**：寫 `CH-01-r2`，再把 `decisions/CH-01` 的 `revision`、`snapshotHash` 改成新版。不要改舊版的內容；使用者對舊版的回覆仍照舊版的選項讀。
   - 每題都要有 `brief`（對到哪幾條 B）、`recommended` 和 `why`（總監建議和理由，用使用者的話）。對不到初衷卡的題目不要開，先回頭問要不要改卡。例外：第一輪的模式題 `CH-00` 在初衷卡之前，`brief` 寫 `[]`。
   - 圖：問成品就截真實成品的圖；談方向可以用草圖、參考圖，圖上標「示意」。用 Artifact 工具 `asset: true` 上傳到這一頁，`url` 用上傳結果給的網址。
   - 一題只問一件事；選項少一點比較好選（通常四個以內），真的需要更多就照列。
   - 2.0 開的舊題（`decisions` 裡直接放題目、沒有 `revision`）照樣能看能答；頁面標「舊題，當時選項未留存」，因為那時沒有存下使用者當時看到的選項。
3. **頁面送出什麼**：
   - 新題：頁面新增一筆 `choiceReplies`：`{"kind": "choice", "submissionId", "questionId", "revision", "snapshotHash", "choice", "selectedOptionSnapshot": {"key", "label", "desc"}, "note", "clientAt"}`。只新增、不改 `decisions`。同一個 `submissionId` 是同一次送出（網路重試），不是第二個答案。
   - 舊題：照 2.0 改 `decisions/<編號>` 為 `answered`，`answer` 多一個 `submissionId`。
   - 留言：新增 `notes`：`{"kind": "note", "submissionId", "text", "at", "status": "new"}`。
   - 頁面保證：重畫不會吃掉打到一半的字、游標和選取範圍；輸入法選字時不重畫；送出中同一題按不了第二次；送出前用最新資料確認題目還開著、選項還在；存好後只有字沒被改過才清空。這些由 `selftest.py` 的 `test_choice_page` 檢查。
4. **讀回覆**：照 `docs/06` 每輪第一步，在唯讀收集時用 `ArtifactData` 讀 `choiceReplies`、`decisions`（舊題看 `status == "answered"`）和 `notes`（`status == "new"`），存成一份 JSON，跑 `choice_reconcile.py ingest`，照第六節處理。
5. 聊天裡只說一句「選擇頁新增了 CH-01」，不在聊天裡重複整題。

### 五、不做歪的檢查

1. 每張工單的 `TRACES_TO` 寫它服務的 B 編號（可以和 DD、OD 並列）。選擇頁的決定派出的工單，另外寫上題號和版，例如 `CH-01 r2`，工單編號用 `choice_reconcile.py plan` 給的那一個。
2. 派工前、每個 gate 前跑第三節第 8 點的追溯指令：
   - 「TRACES_TO 找不到的編號」有東西：工單對到不存在的需求，改工單。
   - 「沒有工單的需求」有東西：還有沒做的需求，排進下一批，或問使用者是不是不要了。
3. 成品交件時，對著初衷卡每一列的「怎麼算做到」檢查，結果寫進 gate 報告；最後由使用者看成品說「對」。

### 六、選擇頁不漏讀

選擇頁和待決頁一樣不准漏讀（`docs/03`「PO 的訊息不漏讀」）。也不准重複做：同一題同一版只派一張工單。

1. **送出就叫醒**：使用者在頁面送出回覆或留言時，頁面用 comments 的 `sendToClaude` 留一則給總監的訊息，掛在頁面固定的標題上（不掛在會重畫的卡片上）。訊息只寫「選擇頁有新回覆：CH-01（第 2 版）」，不帶使用者寫的內容；內容一律從 db 讀。總監的對話開著、而且這一頁的監看是「auto-replies armed」時，總監馬上被叫醒。
   - 發布後、每次恢復（壓縮、換對話）後，用 `ArtifactComments` 列出監看，確認選擇頁是 armed。不是的，請使用者在聊天裡貼一次選擇頁網址，再用 `ArtifactComments` 的 watch 打開。
   - 叫醒只是加速。對話沒開、通知沒送到，第四節第 4 步照樣會在下一輪第一個動作讀到。但沒有人開始下一輪時不會被讀到：頁面會照實寫「沒有人開始下一輪時不會被讀到，請在聊天提醒總監」，使用者要在聊天說一聲。
2. **先記帳再動手**：本機帳本 `<WS>/DIRECTOR/choice_inbox.sqlite3`，用 `tools/choice_reconcile.py`：

   ```text
   python -I -X utf8 <WS>/DIRECTOR/tools/choice_reconcile.py publish --db <WS>/DIRECTOR/choice_inbox.sqlite3 --question CH-01 --revision 2
   python -I -X utf8 <WS>/DIRECTOR/tools/choice_reconcile.py ingest --db <WS>/DIRECTOR/choice_inbox.sqlite3 --export <讀回來的 JSON>
   python -I -X utf8 <WS>/DIRECTOR/tools/choice_reconcile.py plan --db <WS>/DIRECTOR/choice_inbox.sqlite3 --question CH-01 --revision 2 --orders <WS>/DIRECTOR/orders
   python -I -X utf8 <WS>/DIRECTOR/tools/choice_reconcile.py advance --db <WS>/DIRECTOR/choice_inbox.sqlite3 --question CH-01 --revision 2 --from QUEUED --to CLAIMED --session <你的名字>
   ```

   - `ingest` 收回覆，只有 `ok` 和 `legacy` 能派工；`plan` 給固定的工單編號；`advance`、`settle` 推進和結案。每一步的細節在 `tools/README.md`〈選擇頁帳本的細節〉。
3. **回條**：總監每走一步，新增一筆 `choiceReceipts`：`{"questionId", "revision", "snapshotHash", "submissionId", "stage", "at", "wo", "resolution"}`，`stage` 是 `seen`、`claimed`、`handed`、`closed`。舊題照 2.0 也寫 `decisions` 的 `seenAt`，處理完改 `closed` 並寫 `resolution`、`closedAt`；留言改成 `read`。
   - 2.1 新題的選項讀不到時（`choiceRevisions` 還沒載入或沒有這一版），頁面顯示「載入中」或「這一版選項讀不到，請在聊天告訴總監」，不能送出。圖片和影片的網址只接受 `https:`、`/_blob/` 和相對路徑。
   - 頁面上每一筆回覆顯示三種狀態：沒有回條是「已儲存，等總監讀取」；`seen` 或 `claimed` 是「總監已收件，處理中」；`handed`、`closed` 或題目已關是「已交接／處理完成」。
   - 逾時分兩種：存好超過 10 分鐘還沒有回條，標「（沒收到）」，是叫醒或讀取出了問題；收件超過 30 分鐘還沒交接，標「（收到但卡住）」，是處理出了問題。使用者看得到卡在哪一步，可以在聊天裡提醒。
   - 處理晚了照實寫在 `resolution`：幾點才讀到、晚了多久。
4. 處理完，把叫醒用的留言串用 `ArtifactComments` resolve 掉。
5. 每輪結束前自查：跑 `choice_reconcile.py status`，最後一行要是 `clear=yes`（`not_handed`、`stuck`、`receipts_pending`、`notes`、`reconcile`、`quarantined` 都是 0）；選擇頁沒有「已回覆卻沒關閉」的題目。給程式讀用 `status --json`，只印一份 JSON。有總管時，總管例行查的「已回覆超過 10 分鐘還沒關閉」也包含選擇頁。

## 為什麼

- 使用者想做的東西會在對話裡慢慢變形：每一輪的小決定單看都合理，加起來卻偏離一開始想要的。把一開始的需求寫成使用者確認過的卡，改動都寫依據他哪一句話，每張工單都對回去，偏掉時馬上看得到。
- 風格這類選擇用文字很難描述，使用者看圖才知道要哪個；放在獨立的頁面，使用者有空時點一下就好，也不會在對話裡被其他訊息沖掉。
- 不懂技術的人被問「要不要關這個 plugin」只會卡住。小白模式把這些交給總監的預設，使用者只回答自己真的能回答的事。
