# 已知陷阱

| ID | 陷阱 | 症狀 | 檢查指令 | 讀回實際值 |
|---|---|---|---|---|
| KT-01 | 開頭多了 BOM | 欄位讀不到 | `pygrep: ^\xef\xbb\xbf` `files: \.(md\|txt)$` | 讀前 3 個位元組 |
| KT-02 | 寫死的通關密語 | 公開文字有密語 | `pygrep: open sesame` `args: -i` | 讀回檔案內容 |
| KT-03 | 數字沒寫單位 | 門檻各自解讀 | `run: python -I tools/gate_check.py --order ORDER.md` | 單位並排 |
| KT-09 | 不要再這樣做 | x | 以後小心 | y |
