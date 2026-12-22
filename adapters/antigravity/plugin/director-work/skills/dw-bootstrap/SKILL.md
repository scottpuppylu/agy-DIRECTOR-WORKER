---
name: dw-bootstrap
description: Initialize or upgrade an Antigravity repository for agy-DIRECTOR-WORKER 6.0.0+agy.13 (DIRECTOR/ inside repo, .agent/rules/, B7 hooks).
---
# `/dw-bootstrap` — 初始化或升級專案治理環境

1. 執行 dry-run 預覽安裝內容（將總監目錄建立在 `<REPO>/DIRECTOR/`、複製基底與 Antigravity 工具、由單一來源產生 `.agent/rules/director-work.md` 與 `.agents/{hooks,plugins}.json`）：
   `python -B -I -X utf8 adapters/antigravity/agy_setup.py --repo <REPO> --init-director --runtime-guard`
2. 確認預覽無誤後加上 `--apply`（一般模式啟用 `--runtime-guard`；小白模式可加 `--beginner`，維持 `--hard-only` 並強制安裝 `agydw-spec-gate`）：
   `python -B -I -X utf8 adapters/antigravity/agy_setup.py --repo <REPO> --init-director --runtime-guard --register-director <CID> --apply`
3. 驗證所有設定與 Hook 實跑探針：
   `python -B -I -X utf8 adapters/antigravity/agy_setup_check.py --strict <REPO>/DIRECTOR --repo <REPO>`
   `python -B -I -X utf8 adapters/antigravity/agy_doctor.py --repo <REPO> --probe-hooks`
4. 完成需求對談、使用者在對話裡說卡對後，總監把使用者原話照抄進 `DIRECTOR/BRIEF.md`、記確認時間、改成 `LOCKED`；下一輪 `PreInvocation` hook 從對話紀錄找到這句原話就自動核准（對話會出現 `SPEC_APPROVAL: APPROVED`）。總監不自己跑 `spec_gate.py approve`（`spec_gate_hook.py` 永遠攔截）。看到 `SPEC_APPROVAL: APPROVED` 或 `spec_gate.py check` 的 `SPEC_GATE: PASS` 才派工。LOCK 前 Plan Mode 照常可用，寫 BRIEF 與 DIRECTOR 狀態檔不會被擋；全程不叫使用者開終端機、貼東西、關 Plan Mode、關 hook 或手動存檔。
