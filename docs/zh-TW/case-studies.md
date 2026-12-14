# 拿舊版跑一次，測試會失敗嗎？

[English](../en/case-studies.md) · [首頁](../../README.zh-TW.md)

這兩個實例都早於 Arch，提供讀者查核這種驗證做法的程式與紀錄。它們無法用來估計導入技能的成效。

- [ZeroField 的複驗紀錄](https://github.com/fagemx/ZeroField/blob/61fe3c212807288e4b5100559284bbed26886bdb/docs/verification/spec16a-r16-c1/c1-independent-recheck.md?plain=1#L47)記下換回修正前的函式後，五個測試都失敗了。審查者因此能確認測試辨認得出原來的錯誤。
- [edda 的檢查腳本](https://github.com/fagemx/edda/blob/46bf30ec215546912a1833b3c3b808e53f9e0025/scripts/test-delivery-guidance.sh#L290-L291)刻意提供彼此矛盾的輸入。若檢查仍然通過，就知道哪一部分要再查。

詳見 [Arch 對這種驗證方式的說明](../../skills/arch/references/verification.md#prove-every-check-can-fail)。
