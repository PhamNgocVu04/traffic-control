"""Sprint 6: do van toc xe.
1) Hieu chinh: 4 diem tren anh la 4 goc cua 1 hinh chu nhat THAT tren mat duong (rong W m, dai L m),
   vi du 1 lan xe x vai vach son dut doan. Tu 4 cap diem tinh ma tran homography H:
   toa do pixel -> toa do met tren mat duong (nhu nhin tu tren cao xuong), da khu phoi canh.
2) Theo vet: moi lan nhan dien, noi xe voi vet cu gan nhat (tinh bang met tren mat duong).
3) Van toc = do doc cua duong thang khop vi tri theo thoi gian (~1.5 giay gan nhat) x 3.6 -> km/h.
   Thoi gian la thoi gian CUA VIDEO (so khung / FPS goc), khong phu thuoc may chay nhanh hay cham."""
import math
from collections import deque

import cv2
import numpy as np

from app.config import SPEED_MAX_KMH, SPEED_MIN_SPAN, SPEED_STOP_KMH, SPEED_WINDOW


class HieuChinh:
    """points: 4 diem ti le 0..1 theo thu tu xa-trai, xa-phai, gan-phai, gan-trai."""

    def __init__(self, points, width_m: float, length_m: float):
        if len(points) != 4 or width_m <= 0 or length_m <= 0:
            raise ValueError("Can 4 diem va kich thuoc that > 0")
        self.points = [tuple(p) for p in points]
        self.width_m, self.length_m = float(width_m), float(length_m)
        self._cache: dict[tuple[int, int], np.ndarray] = {}

    @classmethod
    def tu_cau_hinh(cls, cfg: dict | None):
        """Doc tu roi_config["speed"] trong CSDL. Thieu/hong -> None (khong do van toc)."""
        if not cfg:
            return None
        try:
            return cls(cfg["points"], cfg["width_m"], cfg["length_m"])
        except (KeyError, TypeError, ValueError):
            return None

    def ma_tran(self, width: int, height: int) -> np.ndarray:
        key = (width, height)
        if key not in self._cache:
            src = np.float32([[x * width, y * height] for x, y in self.points])
            w, l = self.width_m, self.length_m
            dst = np.float32([[0, 0], [w, 0], [w, l], [0, l]])   # y tang dan ve phia camera
            self._cache[key] = cv2.getPerspectiveTransform(src, dst)
        return self._cache[key]

    def sang_met(self, points_px, width: int, height: int) -> list[tuple[float, float] | None]:
        """Doi diem pixel -> met. Diem o tren duong chan troi (khong nam tren mat duong) -> None."""
        if not len(points_px):
            return []
        H = self.ma_tran(width, height)
        p = np.hstack([np.asarray(points_px, dtype=np.float64), np.ones((len(points_px), 1))]) @ H.T
        # Dau cua w doi o duong chan troi. Tam 4 diem hieu chinh chac chan nam tren mat duong
        # -> diem nao cung dau voi tam moi nam tren mat duong.
        cx, cy = np.mean(self.points, axis=0)
        dau = np.sign((H @ [cx * width, cy * height, 1.0])[2])
        out = []
        for x, y, w in p:
            # khac phia chan troi: khong phai mat duong; |toa do| qua lon: sat chan troi, sai so rat lon
            if w * dau <= 1e-9 or abs(x / w) > 1000 or abs(y / w) > 1000:
                out.append(None)
            else:
                out.append((x / w, y / w))
        return out

    def luoi(self, width: int, height: int, buoc_m: float = 5.0) -> list[np.ndarray]:
        """Cac doan thang cua luoi 1 o = buoc_m met (de kiem tra hieu chinh bang mat)."""
        H_inv = np.linalg.inv(self.ma_tran(width, height))
        def sang_px(pts):
            p = np.hstack([np.float64(pts), np.ones((len(pts), 1))]) @ H_inv.T
            return np.int32(p[:, :2] / p[:, 2:3])
        w, l = self.width_m, self.length_m
        lines = [sang_px([[0, y], [w, y]]) for y in np.arange(0, l + 1e-6, buoc_m)]
        lines += [sang_px([[x, 0], [x, l]]) for x in (0, w)]
        return lines


class TheoVet:
    """Theo vet xe cua 1 camera, gan van toc (km/h) vao tung detection."""

    def __init__(self, window: float = SPEED_WINDOW, min_span: float = SPEED_MIN_SPAN,
                 max_kmh: float = SPEED_MAX_KMH, stop_kmh: float = SPEED_STOP_KMH):
        self.window, self.min_span = window, min_span
        self.max_mps, self.stop_kmh = max_kmh / 3.6, stop_kmh
        self.tracks: dict[int, dict] = {}
        self.next_id = 1

    @staticmethod
    def _van_toc(hist) -> tuple[float, float] | None:
        """Khop duong thang vi tri theo thoi gian (giam rung cua khung xe) -> (vx, vy) m/s."""
        if len(hist) < 3:
            return None
        t = np.array([h[0] for h in hist])
        if t[-1] - t[0] <= 0:
            return None
        xy = np.array([h[1] for h in hist])
        return float(np.polyfit(t, xy[:, 0], 1)[0]), float(np.polyfit(t, xy[:, 1], 1)[0])

    def cap_nhat(self, detections: list[dict], t: float, calib: HieuChinh | None,
                 width: int, height: int) -> list[dict]:
        """t: thoi diem cua khung hinh (giay, theo video). Them d['speed'] (km/h hoac None)."""
        for d in detections:
            d["speed"] = None
        if calib is None:
            self.tracks.clear()
            return detections
        # bo vet qua cu (xe da ra khoi khung hinh / bi che lau)
        self.tracks = {k: v for k, v in self.tracks.items() if t - v["t"] <= self.window}
        # diem tiep dat cua xe: giua canh duoi khung
        pts = calib.sang_met([((d["box"][0] + d["box"][2]) / 2, d["box"][3]) for d in detections], width, height)

        # tat ca cap (vet, xe) du gan -> ghep cap gan nhat truoc (tham lam)
        cap = []
        for tid, tr in self.tracks.items():
            dt = t - tr["t"]
            vx, vy = tr["v"] or (0.0, 0.0)
            px, py = tr["pos"][0] + vx * dt, tr["pos"][1] + vy * dt   # vi tri du doan
            # da biet van toc: cho phep lech it; vet moi: cho phep xa toi van toc toi da
            gate = 2.5 + (0.5 * math.hypot(vx, vy) * dt if tr["v"] else self.max_mps * dt)
            for i, p in enumerate(pts):
                if p is not None:
                    dist = math.hypot(p[0] - px, p[1] - py)
                    if dist <= gate:
                        cap.append((dist, tid, i))
        cap.sort()
        used_t, used_d = set(), set()
        for _, tid, i in cap:
            if tid in used_t or i in used_d:
                continue
            used_t.add(tid); used_d.add(i)
            self._noi(self.tracks[tid], pts[i], t, detections[i])
        for i, p in enumerate(pts):
            if p is not None and i not in used_d:            # xe moi xuat hien
                self.tracks[self.next_id] = {"hist": deque([(t, p)]), "pos": p, "t": t, "v": None,
                                             "speeds": deque(maxlen=5)}
                self.next_id += 1
        return detections

    def _noi(self, tr: dict, p, t: float, d: dict):
        tr["hist"].append((t, p))
        while tr["hist"] and t - tr["hist"][0][0] > self.window:
            tr["hist"].popleft()
        tr["pos"], tr["t"] = p, t
        tr["v"] = self._van_toc(tr["hist"])
        if tr["v"] and t - tr["hist"][0][0] >= self.min_span:
            kmh = math.hypot(*tr["v"]) * 3.6
            if kmh <= self.max_mps * 3.6:                    # lon hon toc do toi da: ghep nham -> bo qua
                tr["speeds"].append(kmh)
        if tr["speeds"]:                                     # trung vi 5 lan gan nhat: bo gia tri nhay vot
            kmh = float(np.median(tr["speeds"]))
            d["speed"] = 0 if kmh < self.stop_kmh else round(kmh)
