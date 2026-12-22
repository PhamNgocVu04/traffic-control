"""VisionEngine: doc video, phat hien va dem xe theo ROI.
Sprint 1: doc video (lap lai khi het) va thu nho khung hinh.
Sprint 2: phat hien xe bang YOLOv8, dem xe trong vung ROI, ve ket qua."""
import threading
import time

import cv2
import numpy as np

from app.config import YOLO_MODEL, YOLO_CONF, CLASS_CONF, MAX_BOX_RATIO

FRAME_WIDTH = 640   # thu nho khung hinh de 4 luong chay muot (video goc co the la 4K)
STREAM_FPS = 10     # so khung hinh/giay gui len Dashboard

# Ma lop trong bo du lieu COCO ma YOLO da hoc -> ten loai xe dung trong du an
COCO_TO_VEHICLE = {2: "car", 3: "motorbike", 5: "bus", 7: "truck"}
VEHICLE_CLASSES = tuple(COCO_TO_VEHICLE.values())
# He so quy doi ra "xe con tuong duong" de tinh mat do (xe lon chiem nhieu cho hon)
PCU = {"car": 1.0, "motorbike": 0.3, "bus": 2.5, "truck": 2.5}
COLORS = {"car": (0, 200, 0), "motorbike": (255, 160, 0), "bus": (0, 140, 255), "truck": (0, 0, 230)}


class YoloDetector:
    """Boc YOLOv8. Nap mo hinh o lan dung dau tien; dung lock vi 4 camera dung chung 1 mo hinh."""

    def __init__(self, model_path: str = YOLO_MODEL, conf: float = YOLO_CONF):
        self.model_path, self.conf = model_path, conf
        self.model = None
        self.lock = threading.Lock()

    def detect(self, frame) -> list[dict]:
        with self.lock:
            if self.model is None:
                from ultralytics import YOLO  # import tai day de may chua cai YOLO van chay duoc Sprint 1
                self.model = YOLO(self.model_path)
            result = self.model(frame, classes=list(COCO_TO_VEHICLE), conf=self.conf, iou=0.5, agnostic_nms=True, verbose=False)[0]
        out = []
        for box, cls, conf in zip(result.boxes.xyxy.tolist(), result.boxes.cls.tolist(), result.boxes.conf.tolist()):
            out.append({"cls": COCO_TO_VEHICLE[int(cls)], "box": tuple(int(v) for v in box), "conf": round(conf, 2)})
        return out


def loc_ket_qua(detections: list[dict], width: int, height: int) -> list[dict]:
    """Bo nhan dien nham: (1) xe buyt/xe tai co do tin cay thap, (2) box qua lon so voi khung hinh."""
    max_area = MAX_BOX_RATIO * width * height
    out = []
    for d in detections:
        x1, y1, x2, y2 = d["box"]
        if d["conf"] < CLASS_CONF.get(d["cls"], YOLO_CONF):
            continue
        if (x2 - x1) * (y2 - y1) > max_area:
            continue
        out.append(d)
    return out


def tao_detector():
    """Tra ve YoloDetector neu da cai ultralytics, nguoc lai None (chi phat video, khong dem)."""
    try:
        import ultralytics  # noqa: F401
        return YoloDetector()
    except ImportError:
        return None


def roi_sang_pixel(roi, width: int, height: int):
    """ROI luu dang ti le 0..1 (khong phu thuoc do phan giai) -> doi sang toa do pixel.
    roi = None nghia la dem tren toan khung hinh."""
    if not roi:
        return None
    return np.array([[int(x * width), int(y * height)] for x, y in roi], dtype=np.int32)


class VisionEngine:
    def __init__(self, detector=None):
        self.detector = detector

    @staticmethod
    def thu_nho(frame, width: int = FRAME_WIDTH):
        """Giu nguyen ti le, thu nho chieu ngang ve `width` pixel."""
        h, w = frame.shape[:2]
        if w <= width:
            return frame
        return cv2.resize(frame, (width, int(h * width / w)))

    def doc_khung_hinh(self, stream_url: str, max_frames: int | None = None):
        """Generator: tra ve tung khung hinh da thu nho.
        Video file: het video thi quay lai tu dau (gia lap camera chay lien tuc).
        max_frames: chi dung cho test, de generator dung lai."""
        cap = cv2.VideoCapture(stream_url)
        if not cap.isOpened():
            raise FileNotFoundError(f"Khong mo duoc nguon video: {stream_url}")
        count = 0
        try:
            while max_frames is None or count < max_frames:
                ok, frame = cap.read()
                if not ok:                               # het video
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)  # tua ve dau
                    ok, frame = cap.read()
                    if not ok:
                        break
                count += 1
                yield self.thu_nho(frame)
        finally:
            cap.release()

    @staticmethod
    def ma_hoa_jpeg(frame) -> bytes:
        ok, jpg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
        return jpg.tobytes() if ok else b""

    @staticmethod
    def dong_goi_mjpeg(jpg: bytes) -> bytes:
        return b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n"

    def mjpeg_stream(self, stream_url: str, max_frames: int | None = None):
        """Phat video tho (khong nhan dien). Dung khi chua chay CameraWorker."""
        for frame in self.doc_khung_hinh(stream_url, max_frames):
            jpg = self.ma_hoa_jpeg(frame)
            if not jpg:
                continue
            yield self.dong_goi_mjpeg(jpg)
            if max_frames is None:
                time.sleep(1 / STREAM_FPS)

    def phat_hien_xe(self, frame) -> list[dict]:
        """Tra ve [{'cls': 'car', 'box': (x1, y1, x2, y2), 'conf': 0.87}, ...]."""
        if self.detector is None:
            return []
        h, w = frame.shape[:2]
        return loc_ket_qua(self.detector.detect(frame), w, h)

    @staticmethod
    def dem_xe(detections: list[dict], roi_polygon=None) -> dict:
        """Dem xe co diem giua canh duoi box (vi tri banh xe tren mat duong) nam trong ROI."""
        counts = {c: 0 for c in VEHICLE_CLASSES}
        trong_roi = []
        for d in detections:
            x1, y1, x2, y2 = d["box"]
            point = ((x1 + x2) / 2, y2)
            if roi_polygon is None or cv2.pointPolygonTest(roi_polygon, point, False) >= 0:
                counts[d["cls"]] += 1
                trong_roi.append(d)
        counts["total"] = sum(counts[c] for c in VEHICLE_CLASSES)
        counts["density"] = round(sum(counts[c] * PCU[c] for c in VEHICLE_CLASSES), 1)
        # Sprint 6: van toc trung binh (km/h) cac xe trong ROI da do duoc van toc (ke ca xe dung yen)
        speeds = [d["speed"] for d in trong_roi if d.get("speed") is not None]
        counts["speed"] = round(sum(speeds) / len(speeds)) if speeds else None
        return counts

    @staticmethod
    def lay_fps(stream_url: str, mac_dinh: float = 25.0) -> float:
        """FPS goc cua video: de doi so khung hinh -> giay (do van toc theo thoi gian that cua video)."""
        cap = cv2.VideoCapture(stream_url)
        fps = cap.get(cv2.CAP_PROP_FPS) if cap.isOpened() else 0
        cap.release()
        return fps if 1 <= fps <= 240 else mac_dinh

    @staticmethod
    def ve_den(img, mau: str | None, giay: int | None = None):
        """Ve cot den 3 bong (do - vang - xanh) o goc phai tren, bong sang theo den cua huong nay.
        Sprint 6: ben duoi cot den hien so giay con lai cua mau dang sang."""
        if mau is None:
            return img
        h, w = img.shape[:2]
        r = max(8, w // 70)                       # ban kinh bong den, theo co khung hinh
        p = r // 2
        x0, y0 = w - 2 * r - 2 * p - 10, 10
        x1, y1 = x0 + 2 * r + 2 * p, y0 + 6 * r + 4 * p
        cv2.rectangle(img, (x0, y0), (x1, y1), (30, 30, 30), -1)
        bong = [("RED", (0, 0, 255)), ("YELLOW", (0, 200, 255)), ("GREEN", (0, 210, 0))]
        for i, (ten, sang) in enumerate(bong):
            tam = (x0 + r + p, y0 + p + r + i * (2 * r + p))
            cv2.circle(img, tam, r, sang if ten == mau else (70, 70, 70), -1)
        if giay is not None:
            chu, scale, net = f"{giay:02d}", r / 14, max(1, r // 6)
            (tw, th), _ = cv2.getTextSize(chu, cv2.FONT_HERSHEY_SIMPLEX, scale, net)
            bw = max(tw + 2 * p, x1 - x0)
            bx = x1 - bw                          # can phai, rong it nhat bang cot den
            cv2.rectangle(img, (bx, y1 + 3), (x1, y1 + th + 2 * p + 3), (30, 30, 30), -1)
            cv2.putText(img, chu, (bx + (bw - tw) // 2, y1 + th + p + 3), cv2.FONT_HERSHEY_SIMPLEX,
                        scale, dict(bong)[mau], net, cv2.LINE_AA)
        return img

    @staticmethod
    def ve_ket_qua(frame, detections: list[dict], roi_polygon, counts: dict | None):
        """Ve vung ROI, khung tung xe va dong chu tong so xe len khung hinh."""
        img = frame.copy()
        if roi_polygon is not None:
            cv2.polylines(img, [roi_polygon], True, (255, 255, 0), 2)
        for d in detections:
            x1, y1, x2, y2 = d["box"]
            if roi_polygon is not None and cv2.pointPolygonTest(roi_polygon, ((x1 + x2) / 2, y2), False) < 0:
                continue  # xe ngoai ROI: khong dem nen cung khong ve
            color = COLORS[d["cls"]]
            cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
            nhan = d["cls"] if d.get("speed") is None else f"{d['cls']} {d['speed']}km/h"
            cv2.putText(img, nhan, (x1, max(y1 - 4, 10)), cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)
        if counts is not None:
            chu = f"Xe: {counts['total']}  Mat do: {counts['density']}"
            if counts.get("speed") is not None:
                chu += f"  V TB: {counts['speed']} km/h"
            (tw, _), _ = cv2.getTextSize(chu, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            cv2.rectangle(img, (0, 0), (tw + 12, 26), (0, 0, 0), -1)
            cv2.putText(img, chu, (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        return img