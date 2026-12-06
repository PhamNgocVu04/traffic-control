"""Sprint 5: dang nhap va phan quyen."""
import pytest
from fastapi.testclient import TestClient

from app import models
from app.auth import bam_mat_khau, doc_token, kiem_tra_mat_khau, tao_token
from app.main import app

client = TestClient(app)


@pytest.fixture
def dang_nhap_that():
    """Tat admin gia lap trong conftest de kiem tra dang nhap that."""
    luu = dict(app.dependency_overrides)
    app.dependency_overrides.clear()
    yield
    app.dependency_overrides.update(luu)


def login(username, password):
    return client.post("/api/auth/login", json={"username": username, "password": password})


def test_mat_khau_duoc_bam():
    h = bam_mat_khau("123456")
    assert "123456" not in h
    assert kiem_tra_mat_khau("123456", h) and not kiem_tra_mat_khau("sai", h)


def test_token_bi_sua_thi_vo_hieu():
    t = tao_token(models.User(id=1, role="admin"))
    assert doc_token(t)["uid"] == 1
    assert doc_token(t[:-1] + ("0" if t[-1] != "0" else "1")) is None
    assert doc_token("rac") is None


def test_sai_mat_khau():
    assert login("admin", "sai").status_code == 401
    assert login("khong_co", "123456").status_code == 401


def test_chua_dang_nhap_khong_duoc_dieu_khien(dang_nhap_that):
    assert client.post("/api/control/mode", json={"mode": "MANUAL"}).status_code == 401
    h = {"Authorization": "Bearer token_gia"}
    assert client.post("/api/control/mode", json={"mode": "MANUAL"}, headers=h).status_code == 401


def test_dieu_phoi_vien_dieu_khien_va_ghi_ten_vao_log(dang_nhap_that):
    r = login("dieuphoi", "123456")
    assert r.status_code == 200 and r.json()["role"] == "operator"
    h = {"Authorization": "Bearer " + r.json()["token"]}
    assert client.get("/api/auth/me", headers=h).json()["username"] == "dieuphoi"
    assert client.post("/api/control/mode", json={"mode": "AUTO"}, headers=h).status_code == 200
    log = client.get("/api/logs").json()[0]
    assert log["action"] == "SWITCH_AUTO" and log["user"] == "dieuphoi"

def test_chi_admin_duoc_sua_roi_va_them_camera(dang_nhap_that):
    roi = {"polygon": [[0.1, 0.5], [0.9, 0.5], [0.9, 1.0], [0.1, 1.0]]}
    op = {"Authorization": "Bearer " + login("dieuphoi", "123456").json()["token"]}
    ad = {"Authorization": "Bearer " + login("admin", "admin123").json()["token"]}
    assert client.put("/api/cameras/North/roi", json=roi).status_code == 401
    assert client.put("/api/cameras/North/roi", json=roi, headers=op).status_code == 403
    assert client.put("/api/cameras/North/roi", json=roi, headers=ad).status_code == 200
    log = client.get("/api/logs").json()[0]
    assert log["action"] == "UPDATE_ROI" and log["user"] == "admin"
    cam = {"name": "Cam_X", "stream_url": "data/videos/east.mp4", "direction": "East"}
    assert client.post("/api/cameras", json=cam, headers=op).status_code == 403
