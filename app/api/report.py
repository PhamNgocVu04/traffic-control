"""Sprint 5: xuat bao cao Excel luu luong tu CSDL SQL.
GET /api/reports/excel?hours=24&bucket=5  (can dang nhap)
  Sheet 1 - Tong hop : moi huong 1 dong (SQL GROUP BY: COUNT, AVG, MAX) + gio cao diem
  Sheet 2 - Luu luong: trung binh moi `bucket` phut, tach theo huong va loai xe
  Sheet 3 - Nhat ky  : cac thao tac trong khoang thoi gian, kem nguoi thuc hien"""
from datetime import datetime, timedelta, timezone
from io import BytesIO

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models
from app.auth import dang_nhap
from app.database import get_db

router = APIRouter(prefix="/api/reports")
GIO_VN = timezone(timedelta(hours=7))
HUONG = {"North": "Bắc", "South": "Nam", "East": "Đông", "West": "Tây"}
THU_TU = {"North": 0, "South": 1, "East": 2, "West": 3}
LOAI = ("car", "motorbike", "bus", "truck")
MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def gio_vn(dt: datetime) -> str:
    """CSDL luu gio UTC -> doi sang gio Viet Nam de hien trong Excel."""
    return dt.replace(tzinfo=timezone.utc).astimezone(GIO_VN).strftime("%d/%m/%Y %H:%M")


def ke_bang(ws, tieu_de: list[str], dong: list[list], hang_dau: int = 1):
    """Ghi dong tieu de (chu dam, nen xanh) tai hang `hang_dau`, roi ghi du lieu, tu chinh do rong cot."""
    for j, t in enumerate(tieu_de, 1):
        o = ws.cell(row=hang_dau, column=j, value=t)
        o.font = Font(bold=True, color="FFFFFF")
        o.fill = PatternFill("solid", fgColor="1D3557")
        o.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for d in dong:
        ws.append(d)
    for cot in ws.columns:
        rong = max((len(str(c.value)) for c in cot if c.row >= hang_dau and c.value is not None), default=0)
        ws.column_dimensions[cot[0].column_letter].width = min(max(rong + 2, 10), 50)
    ws.freeze_panes = ws.cell(row=hang_dau + 1, column=1)


@router.get("/excel")
def xuat_excel(hours: int = 24, bucket: int = 5, db: Session = Depends(get_db),
               user: models.User = Depends(dang_nhap)):
    hours, bucket = max(1, min(hours, 24 * 31)), max(1, min(bucket, 240))
    since = models.now() - timedelta(hours=hours)
    TC, Cam = models.TrafficCount, models.Camera

    # --- Sheet 2: luu luong theo moc thoi gian (gom trong Python de chay duoc tren ca SQLite va PostgreSQL) ---
    rows = (db.query(TC.timestamp, Cam.direction, TC.vehicle_count, TC.breakdown, TC.density_score)
            .join(Cam, Cam.id == TC.camera_id).filter(TC.timestamp >= since).order_by(TC.timestamp).all())
    gom: dict[tuple, list] = {}
    for ts, huong, so_xe, chi_tiet, mat_do in rows:
        moc = int(ts.replace(tzinfo=timezone.utc).timestamp() // (bucket * 60)) * bucket * 60
        gom.setdefault((moc, huong), []).append((so_xe, chi_tiet or {}, mat_do or 0.0))
    luu_luong, cao_diem = [], {}
    for (moc, huong), ds in sorted(gom.items(), key=lambda kv: (kv[0][0], THU_TU.get(kv[0][1], 9))):
        n = len(ds)
        tb = lambda f: round(sum(f(x) for x in ds) / n, 1)          # noqa: E731
        md_tb = tb(lambda x: x[2])
        thoi_gian = gio_vn(datetime.fromtimestamp(moc, timezone.utc).replace(tzinfo=None))
        luu_luong.append([thoi_gian, HUONG.get(huong, huong), n, tb(lambda x: x[0])]
                         + [tb(lambda x, c=c: x[1].get(c, 0)) for c in LOAI]
                         + [md_tb, round(max(x[2] for x in ds), 1)])
        if md_tb > cao_diem.get(huong, ("", -1))[1]:
            cao_diem[huong] = (thoi_gian, md_tb)

    # --- Sheet 1: tong hop moi huong bang SQL GROUP BY ---
    tong = (db.query(Cam.direction, func.count(TC.id), func.avg(TC.vehicle_count),
                     func.avg(TC.density_score), func.max(TC.density_score))
            .join(Cam, Cam.id == TC.camera_id).filter(TC.timestamp >= since)
            .group_by(Cam.direction).all())
    tong_hop = [[HUONG.get(h, h), n, round(xe or 0, 1), round(md or 0, 1), round(md_max or 0, 1),
                 *cao_diem.get(h, ("-", None))] for h, n, xe, md, md_max in sorted(tong, key=lambda t: THU_TU.get(t[0], 9))]

    # --- Sheet 3: nhat ky ---
    ten = {u.id: u.username for u in db.query(models.User).all()}
    logs = (db.query(models.SystemLog).filter(models.SystemLog.created_at >= since)
            .order_by(models.SystemLog.id.desc()).limit(5000).all())
    nhat_ky = [[gio_vn(r.created_at), ten.get(r.user_id, "hệ thống"), r.action_type, r.details] for r in logs]

    # --- Ghi file Excel ---
    wb = Workbook()
    ws = wb.active
    ws.title = "Tổng hợp"
    ws["A1"] = "BÁO CÁO LƯU LƯỢNG GIAO THÔNG"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = (f"Từ {gio_vn(since)} đến {gio_vn(models.now())} ({hours} giờ) · "
                f"Người xuất: {user.full_name or user.username}")
    ke_bang(ws, ["Hướng", "Số lần đếm", "Số xe TB", "Mật độ TB (PCU)", "Mật độ cao nhất",
                 f"Cao điểm (mốc {bucket} phút)", "Mật độ lúc cao điểm"], tong_hop, hang_dau=4)
    ke_bang(wb.create_sheet("Lưu lượng"),
            ["Thời gian", "Hướng", "Số lần đếm", "Số xe TB", "Ô tô TB", "Xe máy TB", "Buýt TB", "Tải TB",
             "Mật độ TB (PCU)", "Mật độ cao nhất"], luu_luong)
    ke_bang(wb.create_sheet("Nhật ký"), ["Thời gian", "Người thực hiện", "Thao tác", "Chi tiết"], nhat_ky)

    buf = BytesIO()
    wb.save(buf)
    ten_file = f"bao_cao_giao_thong_{datetime.now(GIO_VN):%Y%m%d_%H%M}.xlsx"
    return Response(buf.getvalue(), media_type=MIME,
                    headers={"Content-Disposition": f'attachment; filename="{ten_file}"'})
