"""Sprint 6: do van toc xe va dem nguoc thoi gian den."""
import numpy as np
from fastapi.testclient import TestClient

from app.config import YELLOW_TIME
from app.controller.traffic_controller import TrafficController
from app.main import app
from app.vision.engine import VisionEngine
from app.vision.speed import HieuChinh, TheoVet
from app.vision.worker import CameraWorker

W, H = 640, 360
# Nhin thang tu tren xuong: ca khung hinh = 32 m x 18 m -> 20 pixel = 1 met
TOAN_KHUNG = HieuChinh([(0, 0), (1, 0), (1, 1), (0, 1)], 32, 18)


def xe(x, y, cls="car"):
    """Khung xe 30x20 pixel, diem tiep dat (giua canh duoi) tai (x, y)."""
    return {"cls": cls, "box": (x - 15, y - 20, x + 15, y), "conf": 0.9}


def test_hieu_chinh_doi_goc_sang_met():
    calib = HieuChinh([(0.2, 0.3), (0.6, 0.3), (0.9, 0.9), (0.1, 0.9)], 3.5, 30)
    goc = [(0.2 * W, 0.3 * H), (0.6 * W, 0.3 * H), (0.9 * W, 0.9 * H), (0.1 * W, 0.9 * H)]
    m = calib.sang_met(goc, W, H)
    assert np.allclose(m, [(0, 0), (3.5, 0), (3.5, 30), (0, 30)], atol=1e-6)


def test_diem_tren_chan_troi_khong_doi_duoc():
    # Hinh thang hep dan len tren -> chan troi o phia tren; diem tren troi khong phai mat duong
    calib = HieuChinh([(0.45, 0.5), (0.55, 0.5), (0.9, 0.9), (0.1, 0.9)], 3.5, 30)
    tren_troi, mat_duong = calib.sang_met([(W / 2, 5), (W / 2, 0.7 * H)], W, H)
    assert tren_troi is None and mat_duong is not None


def test_van_toc_xe_chay_deu():
    tv = TheoVet()
    for k in range(11):                       # 10 khung/giay, moi khung di 10 px = 0.5 m -> 5 m/s = 18 km/h
        dets = tv.cap_nhat([xe(100 + 10 * k, 200)], k / 10, TOAN_KHUNG, W, H)
    assert dets[0]["speed"] == 18


def test_hai_xe_khac_toc_do_khong_bi_nham():
    tv = TheoVet()
    for k in range(11):
        # xe A 18 km/h sang phai; xe B 36 km/h sang trai, lan ben canh (cach 4 m)
        dets = tv.cap_nhat([xe(100 + 10 * k, 120), xe(600 - 20 * k, 200)], k / 10, TOAN_KHUNG, W, H)
    assert [d["speed"] for d in dets] == [18, 36]


def test_xe_dung_yen_va_rung_nhe_la_0():
    tv = TheoVet()
    for k in range(11):
        dets = tv.cap_nhat([xe(300 + (k % 2), 200)], k / 10, TOAN_KHUNG, W, H)  # rung 1 px
    assert dets[0]["speed"] == 0


def test_chua_du_thoi_gian_thi_chua_bao_van_toc():
    tv = TheoVet()
    for k in range(3):                        # moi theo duoc 0.2 giay
        dets = tv.cap_nhat([xe(100 + 10 * k, 200)], k / 10, TOAN_KHUNG, W, H)
    assert dets[0]["speed"] is None


def test_khong_hieu_chinh_thi_khong_do():
    dets = TheoVet().cap_nhat([xe(100, 200)], 0, None, W, H)
    assert dets[0]["speed"] is None


def test_van_toc_trung_binh_chi_tinh_xe_trong_roi():
    dets = [dict(xe(100, 100), speed=20), dict(xe(200, 100), speed=40), dict(xe(500, 300), speed=90)]
    roi = np.array([[0, 0], [300, 0], [300, 200], [0, 200]], dtype=np.int32)
    assert VisionEngine.dem_xe(dets, roi)["speed"] == 30
    assert VisionEngine.dem_xe([xe(100, 100)])["speed"] is None


def test_lam_muot_bo_qua_lan_khong_co_van_toc():
    hist = [{"car": 1, "total": 1, "density": 1.0, "speed": 20},
            {"car": 1, "total": 1, "density": 1.0, "speed": None},
            {"car": 1, "total": 1, "density": 1.0, "speed": 40}]
    assert CameraWorker.lam_muot(hist)["speed"] == 30


def test_ve_den_kem_so_giay():
    img = np.zeros((360, 640, 3), dtype=np.uint8)
    co_so = VisionEngine.ve_den(img.copy(), "GREEN", 25)
    khong_so = VisionEngine.ve_den(img.copy(), "GREEN")
    assert (co_so != khong_so).any()          # co ve them o so ben duoi


# ---------- Dem nguoc thoi gian den ----------
def test_dem_nguoc_khi_dang_xanh():
    tc = TrafficController(density_source=lambda: {"North-South": 10, "East-West": 10})
    tc.tick(0)
    g = tc.green_duration
    cd = tc.trang_thai(10.2)["countdown"]
    assert cd["North-South"] == g - 10                   # con lai cua den xanh (lam tron len)
    assert cd["East-West"] == g - 10 + YELLOW_TIME       # den do = xanh con lai + vang
    assert tc.trang_thai(10.2)["remaining_seconds"] == g - 10


def test_dem_nguoc_khi_dang_vang():
    tc = TrafficController(density_source=lambda: {"North-South": 10, "East-West": 10})
    tc.tick(0)
    g = tc.green_duration
    tc.tick(g)                                           # het xanh -> vang
    assert tc.trang_thai(g + 1)["countdown"] == {"North-South": YELLOW_TIME - 1, "East-West": YELLOW_TIME - 1}


def test_manual_khong_dem_nguoc():
    tc = TrafficController()
    tc.chuyen_che_do("MANUAL")
    assert tc.trang_thai(5)["countdown"] == {"North-South": None, "East-West": None}


# ---------- API hieu chinh ----------
client = TestClient(app)
CALIB = {"points": [[0.2, 0.3], [0.6, 0.3], [0.9, 0.9], [0.1, 0.9]], "width_m": 3.5, "length_m": 30}


def lay_cam(direction):
    return next(c for c in client.get("/api/cameras").json() if c["direction"] == direction)


def test_api_hieu_chinh_va_giu_roi():
    client.put("/api/cameras/South/roi", json={"polygon": [[0.1, 0.5], [0.9, 0.5], [0.9, 1.0]]})
    r = client.put("/api/cameras/South/speed-calibration", json=CALIB)
    assert r.status_code == 200 and r.json()["speed"]["width_m"] == 3.5
    cfg = lay_cam("South")["roi_config"]
    assert len(cfg["polygon"]) == 3 and cfg["speed"]["length_m"] == 30   # ca 2 cung con
    # sua ROI khong lam mat hieu chinh van toc
    client.put("/api/cameras/South/roi", json={"polygon": [[0.0, 0.5], [1.0, 0.5], [1.0, 1.0]]})
    assert lay_cam("South")["roi_config"]["speed"]["width_m"] == 3.5


def test_api_hieu_chinh_sai():
    assert client.put("/api/cameras/South/speed-calibration",
                      json={**CALIB, "points": CALIB["points"][:3]}).status_code == 422
    assert client.put("/api/cameras/South/speed-calibration", json={**CALIB, "width_m": 0}).status_code == 422
    assert client.put("/api/cameras/Khac/speed-calibration", json=CALIB).status_code == 404


def test_camera_mac_dinh_da_hieu_chinh_san():
    assert lay_cam("East")["roi_config"]["speed"]["width_m"] == 3.75
