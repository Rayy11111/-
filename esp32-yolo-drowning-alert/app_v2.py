"""OV5640 + pretrained drowning detector. Demonstration only, not a safety device."""
from pathlib import Path
import argparse
import csv
import json
import os
import time
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parent
LOG = ROOT / 'events_v2.csv'
WINDOW = 'OV5640 AI V2 - Q quit | R acknowledge | I set ROI'


def timestamp():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def log_event(event, event_id='', confidence='', duration='', detail=''):
    new = not LOG.exists() or LOG.stat().st_size == 0
    with LOG.open('a', newline='', encoding='utf-8-sig' if new else 'utf-8') as f:
        w = csv.writer(f)
        if new:
            w.writerow(['time', 'event', 'event_id', 'confidence', 'duration_s', 'detail'])
        w.writerow([timestamp(), event, event_id, confidence, duration, detail])


def send_line(message):
    token = os.getenv('LINE_CHANNEL_ACCESS_TOKEN', '').strip()
    target = os.getenv('LINE_USER_ID', '').strip()
    if not token or not target:
        return 'NOT CONFIGURED'
    data = json.dumps({'to': target, 'messages': [{'type': 'text', 'text': message}]}, ensure_ascii=False).encode('utf-8')
    req = Request('https://api.line.me/v2/bot/message/push', data=data,
                  headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'}, method='POST')
    try:
        with urlopen(req, timeout=8) as response:
            return 'API ACCEPTED' if 200 <= response.status < 300 else f'HTTP {response.status}'
    except HTTPError as e:
        return f'FAILED HTTP {e.code}'
    except (URLError, TimeoutError, OSError):
        return 'FAILED NETWORK / TIMEOUT (delivery unknown)'


class EventGate:
    def __init__(self, high, frames):
        self.high = high
        self.frames = frames
        self.start = None
        self.count = 0
        self.last = None
        self.latched = False
        self.acknowledged = False

    def update(self, score, now):
        # A gap is not evidence of continuous detection.
        if self.last is not None and now - self.last > 2.0:
            self.start, self.count = None, 0
        self.last = now
        if score is None:
            self.start, self.count = None, 0
            if self.acknowledged:
                self.latched = self.acknowledged = False
            return False, 0.0
        if self.start is None:
            self.start = now
        self.count += 1
        duration = now - self.start
        if not self.latched and (score >= self.high or self.count >= self.frames):
            self.latched = True
            return True, duration
        return False, duration

    def acknowledge(self):
        # No new notification while the same detection remains active.
        if self.latched:
            self.acknowledged = True
            if self.count == 0:
                self.latched = self.acknowledged = False


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', default='http://192.168.4.1/stream')
    p.add_argument('--conf', type=float, default=0.5)
    p.add_argument('--high-conf', type=float, default=0.8)
    p.add_argument('--frames', type=int, default=2)
    p.add_argument('--camera-only', action='store_true')
    p.add_argument('--select-roi', action='store_true')
    p.add_argument('--device', default=None, help='0 for NVIDIA GPU, cpu for CPU; default automatic')
    p.add_argument('--test-line', action='store_true')
    a = p.parse_args()
    if not 0 < a.conf <= a.high_conf <= 1 or a.frames < 1:
        p.error('Require 0 < conf <= high-conf <= 1 and frames >= 1')
    if a.test_line:
        result = send_line('【專題測試】LINE 通知連線測試，非真實溺水事件。')
        print('LINE:', result)
        return 0 if result == 'API ACCEPTED' else 1

    import cv2
    model = None
    if not a.camera_only:
        from ultralytics import YOLO
        weight = ROOT / 'best.pt'
        if not weight.is_file():
            raise SystemExit('Missing best.pt in the same folder as app_v2.py')
        model = YOLO(str(weight))
        print('Model classes:', model.names, flush=True)
        if 'drowning' not in [str(n).lower().strip() for n in model.names.values()]:
            raise SystemExit('Expected drowning class not found; verify model.')
    source = int(a.source) if a.source.isdecimal() else a.source
    if isinstance(source, str) and source.startswith(('http://', 'https://')):
        cap = cv2.VideoCapture(source, cv2.CAP_FFMPEG, [cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000, cv2.CAP_PROP_READ_TIMEOUT_MSEC, 5000])
    else:
        cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        cap.release()
        raise SystemExit('Cannot open camera/video. Check URL, Wi-Fi and close browser stream.')
    gate = EventGate(a.high_conf, a.frames)
    roi = None
    select_next = a.select_roi
    line_status = 'READY' if os.getenv('LINE_CHANNEL_ACCESS_TOKEN') and os.getenv('LINE_USER_ID') else 'NOT CONFIGURED'
    pool = ThreadPoolExecutor(max_workers=1)
    pending = []
    event_id = ''
    fps = 0.0
    prev = None
    print('Q quit | R acknowledge | I choose ROI. Prototype only.', flush=True)

    def collect(wait=False):
        nonlocal line_status
        for future, eid in pending[:]:
            if wait or future.done():
                try:
                    line_status = future.result()
                except Exception:
                    line_status = 'FAILED INTERNAL ERROR'
                print('LINE:', line_status, flush=True)
                log_event('line_result', eid, detail=line_status)
                pending.remove((future, eid))

    try:
        while True:
            collect()
            ok, frame = cap.read()
            if not ok or frame is None:
                print('CAMERA LOST / END OF VIDEO - MONITORING STOPPED', flush=True)
                log_event('camera_lost_or_end', event_id)
                break
            h, w = frame.shape[:2]
            scale = min(3.0, 960 / w, 720 / h)
            if select_next:
                print('ROI selection: monitoring paused; drag rectangle, ENTER to confirm, ESC to cancel.', flush=True)
                log_event('roi_selection_paused', event_id)
                preview = cv2.resize(frame, None, fx=scale, fy=scale)
                x, y, rw, rh = cv2.selectROI('Select bathtub ROI', preview, False, False)
                cv2.destroyWindow('Select bathtub ROI')
                if rw > 0 and rh > 0:
                    roi = (x / preview.shape[1], y / preview.shape[0], (x+rw) / preview.shape[1], (y+rh) / preview.shape[0])
                    log_event('roi_changed', detail=str(roi))
                gate.start, gate.count, gate.last = None, 0, None
                select_next = False
            if roi:
                x1, y1, x2, y2 = [int(v * dim) for v, dim in zip(roi, (w, h, w, h))]
                x1, y1 = min(x1,w-1), min(y1,h-1)
                x2, y2 = max(x1+1,min(x2,w)), max(y1+1,min(y2,h))
            else:
                x1, y1, x2, y2 = 0, 0, w, h
            score = None
            duration = 0.0
            if model is not None:
                # Inference on full frame; ROI filters alert candidates by box overlap.
                opts = dict(conf=a.conf, imgsz=640, verbose=False)
                if a.device is not None:
                    opts['device'] = a.device
                result = model.predict(frame, **opts)[0]
                if result.boxes is not None:
                    for cls, conf, box in zip(result.boxes.cls.tolist(), result.boxes.conf.tolist(), result.boxes.xyxy.tolist()):
                        if str(model.names[int(cls)]).lower().strip() != 'drowning':
                            continue
                        bx1, by1, bx2, by2 = box
                        if min(bx2,x2) > max(bx1,x1) and min(by2,y2) > max(by1,y1):
                            score = max(score or 0.0, float(conf))
                frame = result.plot()
                trigger, duration = gate.update(score, time.monotonic())
                if trigger:
                    event_id = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
                    log_event('suspected_drowning', event_id, round(score, 4), round(duration, 2))
                    print('WARNING: suspected drowning; check immediately', event_id, flush=True)
                    msg = f'【疑似溺水預警】\n時間：{timestamp()}\n位置：浴缸監控區域\n模型信心分數：{score:.0%}\n請立即前往現場確認安全。\n此為實驗性 AI 預警。'
                    if line_status != 'NOT CONFIGURED':
                        pending.append((pool.submit(send_line, msg), event_id))
                        line_status = 'SENDING / QUEUED'
                    else:
                        log_event('line_result', event_id, detail=line_status)
            cv2.rectangle(frame, (x1,y1), (x2-1,y2-1), (0,255,255), 1)
            now = time.monotonic()
            if prev is not None and now > prev:
                instant = 1 / (now-prev)
                fps = instant if fps == 0 else 0.85*fps + 0.15*instant
            prev = now
            view = cv2.resize(frame, None, fx=scale, fy=scale)
            status = 'CAMERA ONLY' if model is None else ('CHECK NOW - ALERT LATCHED' if gate.latched else ('SUSPECTED - CHECK' if score is not None else 'NO ALERT - NOT PROOF OF SAFETY'))
            lines = [status, f'FPS: {fps:.1f} | ROI: {"CUSTOM" if roi else "FULL FRAME"}',
                     f'Detection: {duration:.1f}s | Confidence: {score:.0%}' if score is not None else 'Detection: --',
                     'LINE: ' + line_status, 'Q quit | R acknowledge | I set ROI']
            panel = cv2.copyMakeBorder(view, 110, 0, 0, 0, cv2.BORDER_CONSTANT, value=(24,24,24))
            for i, line in enumerate(lines):
                color = (70,70,255) if i == 0 and (gate.latched or score is not None) else (240,240,240)
                cv2.putText(panel, line, (8,20+i*21), cv2.FONT_HERSHEY_SIMPLEX, .48, color, 1, cv2.LINE_AA)
            cv2.imshow(WINDOW, panel)
            key = cv2.waitKey(1) & 255
            if key in (ord('q'),ord('Q')) or cv2.getWindowProperty(WINDOW,cv2.WND_PROP_VISIBLE) < 1:
                break
            if key in (ord('r'),ord('R')):
                gate.acknowledge()
                log_event('acknowledged', event_id)
            if key in (ord('i'),ord('I')):
                select_next = True
    except KeyboardInterrupt:
        print('Stopped by user')
    except Exception as e:
        print('MONITORING ERROR:', type(e).__name__, flush=True)
        log_event('monitoring_error', event_id, detail=type(e).__name__)
        raise
    finally:
        cap.release()
        cv2.destroyAllWindows()
        collect(wait=True)
        pool.shutdown(wait=True)
        print('Monitoring stopped.', flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
