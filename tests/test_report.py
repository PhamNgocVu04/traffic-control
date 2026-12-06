"""Sprint 5: xuat bao cao Excel."""
from io import BytesIO

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app import models
from app.database import SessionLocal
from app.main import app

client = TestClient(app)


def test_xuat_excel_co_3_sheet_va_so_lieu():
    db = SessionLocal()
    try:
        cam = db.query(models.Camera).filter(models.Camera.direction == "West").first()
        for so_xe, md in ((4, 2.0), (6, 3.0)):
            db.add(models.TrafficCount(camera_id=cam.id, vehicle_count=so_xe, density_score=md,
                                       breakdown={"car": 2, "motorbike": so_xe - 2, "bus": 0, "truck": 0}))
        db.commit()
    finally:
        db.close()
    r = client.get("/api/reports/excel?hours=1&bucket=60")
    assert r.status_code == 200 and r.content[:2] == b"PK"           # file .xlsx la file zip
    wb = load_workbook(BytesIO(r.content))
    assert wb.sheetnames == ["Tổng hợp", "Lưu lượng", "Nhật ký"]
    tay = [row for row in wb["Tổng hợp"].iter_rows(min_row=5, values_only=True) if row[0] == "Tây"]
    assert tay and tay[0][3] == 2.5                                   # mat do TB = (2 + 3) / 2


def test_chua_dang_nhap_khong_xuat_duoc():
    luu = dict(app.dependency_overrides)
    app.dependency_overrides.clear()
    try:
        assert client.get("/api/reports/excel").status_code == 401
    finally:
        app.dependency_overrides.update(luu)
