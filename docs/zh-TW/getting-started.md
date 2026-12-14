# 第一次審查

[English](../en/getting-started.md) · [首頁](../../README.zh-TW.md)

1. 先閱讀 [SKILL.md](../../skills/arch/SKILL.md) 和[審查指引](../../skills/arch/references/review.md)，再決定要開放哪些專案權限。
2. 準備一個只允許代理讀取的測試專案。如果工具支援 Agent Skills，找到專案的技能目錄，把整個 `skills/arch` 複製到裡面，資料夾名稱保留 `arch`。若已有同名技能，請換一個測試專案。外部[來源筆記](../en/sources.md)放在技能目錄之外，可回到這份庫查閱。
3. 確認工具能列出 `arch`。如果能手動指定技能，就選它。也可以直接閱讀[首頁的範例](../../README.zh-TW.md)，自行審查設計。
4. 檢查回答是否區分重送和第二筆訂單，能否說清楚同時送出兩筆請求時，伺服器如何更新餘額。接著請代理列出哪些結果代表修正仍有問題。

[評測範例](../../evals/README.md)附有預先編寫的參考回答，可直接在本機閱讀。
