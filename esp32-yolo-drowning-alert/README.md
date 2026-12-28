# ESP32-S3 + YOLO 溺水預警原型

課程專題：基於 ESP32 與 YOLO 的浴缸異常落水預警系統。

## 系統架構

1. XIAO ESP32-S3 Sense + OV5640 擷取影像。
2. ESP32 建立 `Drowning_Camera` Wi-Fi AP，輸出 MJPEG 串流。
3. 電腦端 Python / OpenCV 讀取影格。
4. 使用已訓練的 YOLOv8m 權重 `best.pt` 辨識 `swimming` / `drowning`。
5. 使用 ROI、信心分數與連續影格條件判斷疑似事件。
6. 透過 LINE Messaging API 傳送通知，並寫入 `events_v2.csv`。

本專題不自行訓練模型，也不在 ESP32 上執行 YOLO 推論。蜂鳴器、LED 與超音波感測器已取消。

## 重要限制

這是課程用的實驗性輔助預警原型，不是經認證的救生設備。現階段主要以公開示範影片驗證流程，尚未完成真實浴缸場域驗證、準確率／誤漏報率統計、防水與長時間部署測試。沒有警報不代表現場安全，系統不能取代成人看護。

## 專案內容

- `app_v2.py`：現行 Python 主程式，包含模型推論、ROI、事件鎖定、LINE 通知與 CSV 紀錄。
- `requirements.txt`：Python 套件清單。
- `download_model.py`：從 Hugging Face 模型來源下載 `best.pt`。
- `install.bat`：建立虛擬環境並安裝 Python 套件。
- `run.bat`：Windows 啟動程式。
- `firmware/`：放置實際 Arduino 相機韌體；目前待補入已驗證的 `.ino` 與標頭檔。

## 安裝

1. 安裝 Python 3.11。
2. 在 Windows 執行 `install.bat`。
3. 若使用 NVIDIA GPU，請依自己的 Windows、GPU 與 CUDA 環境安裝相容的 PyTorch CUDA 版本。開發測試機曾使用 PyTorch 2.9.1+cu128，RTX 2070 SUPER，CUDA 可用；不同電腦不保證相同。
4. 執行 `python download_model.py` 下載模型權重，確認 `best.pt` 與 `app_v2.py` 位於同一資料夾。

模型來源：<https://huggingface.co/tonett/drowningv1>

## 網路設定

- 電腦連線至 ESP32 的 `Drowning_Camera` Wi-Fi。
- 若要傳送 LINE 訊息，電腦仍須能連上網際網路；目前測試方式為 Wi-Fi 連相機、乙太網路連外網。
- 預設串流網址：`http://192.168.4.1/stream`。

## 操作

只測試相機：

```powershell
python app_v2.py --camera-only
```

LINE 測試（請在本機設定，不要提交憑證）：

```powershell
$env:LINE_CHANNEL_ACCESS_TOKEN = "自己的 Channel access token"
$env:LINE_USER_ID = "自己的 LINE User ID"
python app_v2.py --test-line
```

使用 GPU 並設定 ROI：

```powershell
python app_v2.py --device 0 --select-roi
```

使用本機影片：

```powershell
python app_v2.py --source "sample.mp4" --device 0 --select-roi
```

按鍵：
- `I`：重新選擇 ROI，拖曳矩形後按 Enter。
- `R`：確認目前警報；有效候選消失後解除鎖定。
- `Q`：離開。

## 判斷參數

- `--conf 0.5`：drowning 偵測候選信心門檻。
- `--high-conf 0.8`：高信心直接觸發門檻。
- `--frames 2`：有效候選連續影格數達到此值時觸發。
- 辨識框需與 ROI 交疊才會成為有效候選。

這些是目前程式參數，不代表經大量資料驗證後的準確率保證。

## LINE 憑證安全

請勿將 Channel access token、User ID、Wi-Fi 密碼或 `.env` 上傳至公開 GitHub。`.gitignore` 已排除 `.env`、模型權重 `best.pt`、虛擬環境與事件紀錄。

## 技術文件

請參閱 `docs/` 中的技術手冊、影片腳本與自主學習紀錄。Arduino 相機韌體需由專題實際使用的程式補入 `firmware/`，不可用未驗證的範例取代。

## 參考資料

- Seeed Studio: <https://wiki.seeedstudio.com/xiao_esp32s3_camera_usage/>
- Hugging Face model: <https://huggingface.co/tonett/drowningv1>
- LINE Messaging API: <https://developers.line.biz/en/docs/messaging-api/sending-messages/>
- Ultralytics: <https://docs.ultralytics.com/>
