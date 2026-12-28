# 技術手冊重點

完整 Word 技術手冊請見同資料夾中的 DOCX。主程式 `app_v2.py` 的主要模組：

1. `timestamp()`：產生本機時區時間。
2. `log_event()`：將事件寫入 `events_v2.csv`。
3. `send_line()`：透過 LINE Messaging API Push API 傳送文字訊息。
4. `EventGate`：管理候選連續影格、警報鎖定與人工確認。
5. `main()`：解析命令列參數、讀取影像、執行 YOLO、ROI 篩選、觸發事件與顯示狀態。

注意：`best.pt`、LINE Token、User ID 及私人測試資料不應提交到公開儲存庫。
