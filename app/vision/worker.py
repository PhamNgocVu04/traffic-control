"""CameraWorker: moi camera 1 luong chay nen, doc video -> nhan dien -> dem xe -> luu CSDL.
Dashboard chi lay khung hinh moi nhat tu worker, nen nhieu nguoi xem cung khong ton them CPU."""
import threading
import time
from collections import deque

from app import models
from app.config import DETECT_EVERY_N_FRAMES, SAVE_COUNT_SECONDS, SMOOTH_WINDOW
from app.database import SessionLocal
from app.vision.engine import VisionEngine, STREAM_FPS, roi_sang_pixel, tao_detector
from app.vision.speed import HieuChinh, TheoVet
from app.controller.traffic_controller import controller

CAP_HUONG = {"North": "North-South", "South": "North-South", "East": "East-West", "West": "East-West"}


class CameraWorker(threading.Thread):
    def __init__(self, camera_id: int, direction: str, stream_url: str, roi, engine: VisionEngine,
                 detect_every: int = DETECT_EVERY_N_FRAMES, save_seconds: float = SAVE_COUNT_SECONDS,
                 max_frames: int | None = None, realtime: bool = True, speed_calib: dict | None = None):
        super().__init__(daemon=True, name=f"cam-{direction}")
        self.camera_id, self.direction, self.stream_url = camera_id, direction, stream_url
        self.roi = roi                      # ROI dang ti le 0..1, co the doi luc dang chay
        self.engine = engine
        self.detect_every, self.save_seconds = detect_every, save_seconds
        self.max_frames, self.realtime = max_frames, realtime
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.latest_jpeg: bytes | None = None
        self.latest_counts: dict | None = None
        self.error: str | None = None
        self.history = deque(maxlen=SMOOTH_WINDOW)  # cac lan dem gan nhat de lay trung binh
        self.hieu_chinh = HieuChinh.tu_cau_hinh(speed_calib)  # Sprint 6: None = khong do van toc
        self.theo_vet = TheoVet()

    def run(self):
        detections, last_save = [], time.monotonic()
        try:
            fps = self.engine.lay_fps(self.stream_url)  # doi so thu tu khung hinh -> giay cua video
            frames = self.engine.doc_khung_hinh(self.stream_url, self.max_frames)
            for i, frame in enumerate(frames):
                if self.stop_event.is_set():
                    break
                h, w = frame.shape[:2]
                roi_px = roi_sang_pixel(self.roi, w, h)
                if i % self.detect_every == 0 and self.engine.detector is not None:
                    detections = self.engine.phat_hien_xe(frame)
                    self.theo_vet.cap_nhat(detections, i / fps, self.hieu_chinh, w, h)
                    self.history.append(self.engine.dem_xe(detections, roi_px))
                    with self.lock:
                        self.latest_counts = self.lam_muot(self.history)
                img = self.engine.ve_ket_qua(frame, detections, roi_px, self.latest_counts)
                tt, cap = controller.trang_thai(time.monotonic()), CAP_HUONG.get(self.direction)
                # Sprint 5: hien den cua huong nay len video; Sprint 6: kem so giay con lai ben duoi
                self.engine.ve_den(img, tt["lights"].get(cap), tt["countdown"].get(cap))
                with self.lock:
                    self.latest_jpeg = self.engine.ma_hoa_jpeg(img)
                if self.latest_counts and time.monotonic() - last_save >= self.save_seconds:
                    self.luu_so_xe(self.latest_counts)
                    last_save = time.monotonic()
                if self.realtime:
                    time.sleep(1 / STREAM_FPS)
        except FileNotFoundError as e:
            self.error = str(e)

    @staticmethod
    def lam_muot(history) -> dict:
        """Trung binh cac lan dem gan nhat: so xe khong nhay 4 -> 12 -> 4 giua cac khung hinh."""
        n = len(history)
        avg = {k: sum(h[k] for h in history) / n for k in history[-1] if k != "speed"}
        out = {k: round(v) for k, v in avg.items() if k != "density"}
        out["density"] = round(avg["density"], 1)
        # van toc: chi lay trung binh cac lan co so lieu (lan khong co xe nao do duoc -> None)
        speeds = [h["speed"] for h in history if h.get("speed") is not None]
        out["speed"] = round(sum(speeds) / len(speeds)) if speeds else None
        return out

    def luu_so_xe(self, counts: dict):
        db = SessionLocal()
        try:
            breakdown = {c: counts[c] for c in ("car", "motorbike", "bus", "truck")}
            db.add(models.TrafficCount(camera_id=self.camera_id, vehicle_count=counts["total"],
                                       breakdown=breakdown, density_score=counts["density"]))
            db.commit()
        finally:
            db.close()

    def lay_khung_hinh(self) -> bytes | None:
        with self.lock:
            return self.latest_jpeg

    def lay_so_xe(self) -> dict | None:
        with self.lock:
            return dict(self.latest_counts) if self.latest_counts else None

    def stop(self):
        self.stop_event.set()


class WorkerManager:
    """Quan ly 4 CameraWorker; dung chung 1 VisionEngine (1 mo hinh YOLO)."""

    def __init__(self):
        self.workers: dict[str, CameraWorker] = {}

    def start_all(self):
        engine = VisionEngine(tao_detector())
        db = SessionLocal()
        try:
            for cam in db.query(models.Camera).all():
                roi = (cam.roi_config or {}).get("polygon")
                w = CameraWorker(cam.id, cam.direction, cam.stream_url, roi, engine,
                                 speed_calib=(cam.roi_config or {}).get("speed"))
                self.workers[cam.direction] = w
                w.start()
        finally:
            db.close()

    def stop_all(self):
        for w in self.workers.values():
            w.stop()
        self.workers.clear()

    def get(self, direction: str) -> CameraWorker | None:
        return self.workers.get(direction)


manager = WorkerManager()
