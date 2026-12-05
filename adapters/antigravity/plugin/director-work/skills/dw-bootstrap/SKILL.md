---
name: dw-bootstrap
description: Initialize or upgrade an Antigravity repository for agy-DIRECTOR-WORKER 4.0.1+agy.9 (DIRECTOR/ inside repo, .agent/rules/, B7 hooks).
---
# `/dw-bootstrap` — 初始化或升級專案治理環境

1. 執行 dry-run 預覽安裝內容（將總監目錄建立在 `<REPO>/DIRECTOR/`、複製基底與 Antigravity 工具、由單一來源產生 `.agent/rules/director-work.md` 與 `.agents/{hooks,plugins}.json`）：
   `python -B -I -X utf8 adapters/antigravity/agy_setup.py --repo <REPO> --init-director --runtime-guard`
2. 確認預覽無誤後加上 `--apply`（一般模式啟用 `--runtime-guard`；小白模式可加 `--beginner`，維持 `--hard-only` 並強制安裝 `agydw-spec-gate`）：
   `python -B -I -X utf8 adapters/antigravity/agy_setup.py --repo <REPO> --init-director --runtime-guard --register-director <CID> --apply`
3. 驗證所有設定與 Hook 實跑探針：
   `python -B -I -X utf8 adapters/antigravity/agy_setup_check.py --strict <REPO>/DIRECTOR --repo <REPO>`
   `python -B -I -X utf8 adapters/antigravity/agy_doctor.py --repo <REPO> --probe-hooks`
4. 完成需求對談、使用者說卡對後，總監把 `DIRECTOR/BRIEF.md` 改成 `LOCKED`（記時間和原話），再把**完整一行** `spec_gate.py approve` 指令（Python 與檔案都用絕對路徑）印給使用者複製；由使用者本人貼到終端機跑（App 2.0：側邊面板 **+** → **Terminal** 或 Ctrl+J；對話框沒有 `!` 直接跑的方式）。總監不能代跑（`spec_gate_hook.py` 永遠攔截，證明不了是本人核准）。使用者跑完，總監用 `spec_gate.py check` 確認 `SPEC_GATE: PASS` 才解除 R6 初衷卡關卡。
