# 技術手冊｜ESP32-S3 + YOLO 溺水預警原型

## 1. 專題摘要

本專題使用 XIAO ESP32-S3 Sense 與 OV5640 擷取影像。ESP32 建立 `Drowning_Camera` Wi-Fi AP 並輸出 MJPEG 串流；電腦端使用 Python、OpenCV 與已訓練的 YOLOv8m 權重 `best.pt` 進行辨識。程式再透過 ROI、信心分數及連續影格條件判斷是否觸發疑似事件，並使用 LINE Messaging API 傳送通知，另將事件寫入 `events_v2.csv`。

本方案不自行訓練模型，也不在 ESP32 上執行 YOLO 推論。蜂鳴器、LED 與超音波感測器已取消。

## 2. 系統架構

```text
XIAO ESP32-S3 Sense + OV5640
          │
          ▼
Drowning_Camera Wi-Fi AP / MJPEG stream
          │
          ▼
PC: Python + OpenCV
          │
          ▼
YOLOv8m (best.pt)
          │
          ▼
ROI filtering + EventGate
          │
          ├────────► LINE Messaging API ───────► 手機通知
          │
          └────────► events_v2.csv
```

目前電腦以 Wi-Fi 連線至 `Drowning_Camera` 讀取相機串流，並透過乙太網路連接外部網際網路，讓程式能呼叫 LINE API。

預設串流網址：`http://192.168.4.1/stream`。若實際韌體使用不同網址，請以目前可正常開啟的串流 URL 為準。

## 3. 硬體與軟體

| 類別 | 使用項目 |
|---|---|
| 主控板 | Seeed Studio XIAO ESP32-S3 Sense |
| 相機 | OV5640 |
| 電腦 | Windows、NVIDIA RTX 2070 SUPER、32 GB RAM |
| Python | Python 3.11 |
| 影像處理 | OpenCV |
| AI | Ultralytics YOLOv8m、PyTorch CUDA |
| 通知 | LINE Messaging API |

開發測試機曾確認 PyTorch 2.9.1+cu128、CUDA 可用。其他電腦需依作業系統、GPU 與 CUDA 相容性安裝 PyTorch，不應直接假設版本相同。

## 4. 安裝步驟

1. 安裝 Python 3.11。
2. 執行 `install.bat` 建立虛擬環境並安裝 `requirements.txt`。
3. 若使用 NVIDIA GPU，安裝與目前電腦相容的 PyTorch CUDA 版本。
4. 執行 `python download_model.py` 下載模型權重。
5. 確認 `best.pt` 與 `app_v2.py` 位於同一個資料夾。

模型來源：<https://huggingface.co/tonett/drowningv1>

> `best.pt` 是模型二進位權重，本專案 GitHub 套件不直接附上。請依模型來源與授權條件自行取得；`.gitignore` 已排除該檔案。

## 5. 啟動方式

### 5.1 只測試相機

```powershell
python app_v2.py --camera-only
```

此模式只測試攝影機串流，不載入 YOLO。

### 5.2 測試 LINE

在 PowerShell 設定自己的憑證：

```powershell
$env:LINE_CHANNEL_ACCESS_TOKEN = "自己的 Channel access token"
$env:LINE_USER_ID = "自己的 LINE User ID"
python app_v2.py --test-line
```

環境變數只在目前 PowerShell 工作階段生效。請勿將真實 Token、User ID 或 Wi-Fi 密碼提交到 GitHub。

### 5.3 正式執行辨識

```powershell
python app_v2.py --device 0 --select-roi
```

### 5.4 使用本機影片作為來源

```powershell
python app_v2.py --source "sample.mp4" --device 0 --select-roi
```

## 6. 核心程式說明

### 6.1 `timestamp()` 與 `log_event()`

- `timestamp()`：取得本機時區時間。
- `log_event()`：將事件追加寫入 `events_v2.csv`。
- CSV 欄位：`time`、`event`、`event_id`、`confidence`、`duration_s`、`detail`。

### 6.2 `send_line()`

- 從環境變數讀取 `LINE_CHANNEL_ACCESS_TOKEN` 與 `LINE_USER_ID`。
- 使用 HTTPS POST 呼叫 LINE Messaging API Push endpoint。
- 回傳 `API ACCEPTED`、HTTP 錯誤、`NOT CONFIGURED` 或網路逾時狀態。
- `API ACCEPTED` 只代表 API 接受請求，仍應以手機實際收到訊息作為端到端測試證據。

### 6.3 `EventGate`

`EventGate` 管理候選事件的連續影格數、起始時間與警報鎖定狀態。

預設參數：

| 參數 | 預設值 | 意義 |
|---|---:|---|
| `--conf` | 0.50 | drowning 候選信心門檻 |
| `--high-conf` | 0.80 | 高信心直接觸發門檻 |
| `--frames` | 2 | 有效候選連續影格數達到此值時觸發 |

當信心分數達到 0.80，或有效候選連續出現 2 張影格，就觸發一次警報。若沒有有效候選，計數會重設；影格間隔超過 2 秒，也不會當作連續偵測。

### 6.4 YOLO 與 ROI

模型對完整影格執行 `predict(imgsz=640)`。程式只挑選類別名稱為 `drowning` 的辨識框，再檢查辨識框是否與使用者設定的 ROI 矩形區域交疊。符合 ROI 交疊且信心分數達到 `--conf` 的框，才會成為有效警報候選。

ROI 可透過 `I` 鍵重新選取；拖曳矩形後按 Enter 確認。

## 7. 操作按鍵

| 按鍵 | 功能 |
|---|---|
| `I` | 重新選擇 ROI，拖曳後按 Enter |
| `R` | 確認目前警報；有效候選消失後解除鎖定 |
| `Q` | 離開程式 |

## 8. 測試成果與限制

目前已確認：
- XIAO ESP32-S3 Sense 與 OV5640 相機初始化及影像串流。
- Python / OpenCV 讀取影像，載入現成 YOLO 模型並顯示辨識結果。
- ROI 設定、信心分數篩選、連續影格事件判斷與警報鎖定。
- LINE 測試訊息已由使用者確認收到。
- 原型以公開示範影片進行流程測試，避免真人模擬溺水。

尚未完成：
- 真實浴缸場域驗證。
- 辨識準確率、誤報率、漏報率統計。
- 標準化通知延遲測量。
- 防水與長時間部署測試。

本系統是實驗性輔助預警原型，不是經認證的救生設備。模型辨識錯誤、畫面遮擋、光線反射、相機斷線或網路中斷都可能影響結果。沒有警報不代表現場安全；系統不能取代成人看護。

## 9. 參考資料

- Seeed Studio｜XIAO ESP32S3 Camera Usage：<https://wiki.seeedstudio.com/xiao_esp32s3_camera_usage/>
- Hugging Face｜tonett/drowningv1：<https://huggingface.co/tonett/drowningv1>
- LINE Developers｜Messaging API：<https://developers.line.biz/en/docs/messaging-api/sending-messages/>
- Ultralytics：<https://docs.ultralytics.com/>

## 10. Arduino 韌體補件說明

目前收到的專案 ZIP 沒有包含已成功燒錄的 Arduino `.ino` 與相關標頭檔。請將 Arduino IDE 中實際運作的完整專案（例如 `.ino`、`camera_pins.h`、`board_config.h` 等必要檔案）放入 `firmware/`，並先移除 Wi-Fi 密碼等私人憑證。此處不可用未驗證的範例程式冒充實際韌體。
