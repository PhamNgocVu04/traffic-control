"""Tao san 4 camera (4 huong) khi CSDL con trong."""
import os

from app.database import SessionLocal
from app import models

DEFAULT_CAMERAS = [
    ("Cam_Huong_Bac", "North", "data/videos/north.mp4"),
    ("Cam_Huong_Nam", "South", "data/videos/south.mp4"),
    ("Cam_Huong_Dong", "East", "data/videos/east.mp4"),
    ("Cam_Huong_Tay", "West", "data/videos/west.mp4"),
]

# ROI mac dinh (da chinh bang tools/chon_roi.py) -> ban online CSDL moi tao van dem dung vung
DEFAULT_ROI = {
    "North": [[0.998, 0.997], [0.733, 0.925], [0.177, 0.544], [0.531, 0.317], [0.703, 0.256], [0.87, 0.283], [0.998, 0.567]],
    "South": [[0.909, 0.269], [0.881, 0.878], [0.084, 0.781], [0.064, 0.508], [0.092, 0.308], [0.572, 0.228]],
    "East": [[0.021, 0.385], [0.2, 0.206], [0.767, 0.281], [0.965, 0.524], [0.986, 0.969], [0.008, 0.994], [0.003, 0.398]],
    "West": [[0.0, 0.0], [0.583, 0.0], [0.62, 0.042], [0.658, 0.322], [0.57, 0.997], [0.394, 0.997], [0.0, 0.331]],
}

# Sprint 6: hieu chinh do van toc cho 4 video mau. 4 diem: xa-trai, xa-phai, gan-phai, gan-trai.
#  South: duong cao toc My, 1 lan xe 3.66 m (12 ft) x 7 chu ky vach dut 12.19 m (10 ft vach + 30 ft khoang)
#  East : Autobahn Duc, 1 lan xe 3.75 m x 3 chu ky vach dut 18 m (6 m vach + 12 m khoang)
#  North, West: khong co vach chuan -> uoc luong tu mo hinh camera (chan troi, chieu cao camera,
#  co xe may ~0.75 m); sai so lon hon. Chinh lai bang: python tools/hieu_chinh_toc_do.py <Huong>
DEFAULT_SPEED = {
    "North": {"points": [[0.4022, 0.588], [0.5978, 0.588], [0.8266, 0.7183], [0.1734, 0.7183]], "width_m": 10.0, "length_m": 28.0},
    "South": {"points": [[0.2815, 0.5537], [0.456, 0.5537], [0.6851, 0.9556], [0.3854, 0.9556]], "width_m": 3.66, "length_m": 85.33},
    "East": {"points": [[0.2719, 0.437], [0.3464, 0.4389], [0.1797, 0.7611], [0.0125, 0.7602]], "width_m": 3.75, "length_m": 54.0},
    "West": {"points": [[0.339, 0.1671], [0.661, 0.1671], [0.8294, 0.8068], [0.1706, 0.8068]], "width_m": 6.0, "length_m": 9.0},
}


def seed_cameras():
    """Huong nao chua co camera thi them camera mac dinh cho huong do (kem ROI + hieu chinh van toc).
    Camera mac dinh da co nhung chua hieu chinh van toc (CSDL tu truoc Sprint 6) -> bo sung."""
    db = SessionLocal()
    try:
        for name, direction, url in DEFAULT_CAMERAS:
            cam = db.query(models.Camera).filter(models.Camera.direction == direction).first()
            if cam is None:
                db.add(models.Camera(name=name, direction=direction, stream_url=url,
                                     roi_config={"polygon": DEFAULT_ROI[direction],
                                                 "speed": DEFAULT_SPEED[direction]}))
            elif cam.stream_url == url and "speed" not in (cam.roi_config or {}):
                cam.roi_config = {**(cam.roi_config or {}), "speed": DEFAULT_SPEED[direction]}  # gan dict moi de SQLAlchemy luu
        db.commit()
    finally:
        db.close()


# Ban online co the doi mat khau bang bien moi truong (Hugging Face: Settings > Secrets)
DEFAULT_USERS = [
    ("admin", os.getenv("ADMIN_PASSWORD", "admin123"), "Quan tri vien", "admin"),
    ("dieuphoi", os.getenv("OPERATOR_PASSWORD", "123456"), "Dieu phoi vien", "operator"),
]


def seed_users():
    """Tao san 2 tai khoan mau neu chua co (mat khau duoc bam, khong luu chu tro)."""
    from app.auth import bam_mat_khau
    db = SessionLocal()
    try:
        for username, mat_khau, ten, role in DEFAULT_USERS:
            if db.query(models.User).filter(models.User.username == username).first() is None:
                db.add(models.User(username=username, password_hash=bam_mat_khau(mat_khau),
                                   full_name=ten, role=role))
        db.commit()
    finally:
        db.close()