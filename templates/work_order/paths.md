# 路徑和大小

- **什麼時候要**：要改檔的單。只讀的單 `SCOPE` 寫 `- NONE`；工單檔和約定的報告位置不算越界。
- **缺了會怎樣**：`SCOPE`、`FORBIDDEN` 沒寫、空白、含糊，`gate_check.py --order` 不過，派不出去。

- 寫相對於 repo 根目錄的路徑，一行一個。不寫「相關檔案」這種話，也不要用 `*`、`**`、`.`、`/` 把整個 repo 包進來。
- `*` 不跨資料夾，`**` 跨資料夾；沒有萬用字元的名稱，底下全部都算。沒有斜線的（`*.js`、`setup.py`）符合任何資料夾，和 gitignore 一樣；只要根目錄就寫 `/*.js`。
- 路徑後面可以加「（新）」這類全形括號說明。兩邊都符合時，以 `FORBIDDEN` 為準。
- 交件時 `scope_check.py` 直接讀這兩份清單，改到外面就是越界。

這次不做什麼也要寫在第 4 欄；沒有就寫「無」。

## 一定要改到的檔（選用）

不改就等於沒做的檔，才寫：

```text
REQUIRED_CHANGES:
- src/parser.py
```

每一條都要在 `SCOPE` 裡、不在 `FORBIDDEN` 裡，不然 `gate_check.py --order` 不過。交件時沒改到會印 `MISSING` 並判越界。比的是最後結果，改了又改回的不算；總監用 `scope_check.py --order 本工單 --repo <repo> --candidate <候選 commit>` 查。

## 大小上限（選用）

`ORDER_LIMITS = files=3 lines=200 test_lines=400`。不寫就用專案設定，專案也沒設就不查。超過就拆單。
每個檔或函式另外要限行數，寫在第 4 欄；做的人自己量，結果寫進 TASK REPORT。
