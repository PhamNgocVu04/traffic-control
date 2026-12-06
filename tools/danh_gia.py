"""Sprint 5: danh gia do chinh xac dem xe (so sanh may dem voi nguoi dem tay).
Chay tu thu muc du an, KHONG can bat server:
  Buoc 1:  python tools/danh_gia.py tao
           -> lay 5 khung hinh moi huong, luu vao thu muc danh_gia/:
              <Huong>_<so>_goc.jpg : anh goc + vien ROI (de nguoi dem tay)
              <Huong>_<so>_may.jpg : anh may da ve khung xe
              ket_qua.csv          : cot may_dem da co, cot nguoi_dem de trong
  Buoc 2:  mo tung anh *_goc.jpg, dem tay so xe (o to, xe may, buyt, tai) co banh xe nam trong
           vien ROI, ghi so do vao cot nguoi_dem trong ket_qua.csv (mo bang Notepad)
  Buoc 3:  python tools/danh_gia.py tinh  -> in bang do chinh xac, luu danh_gia/bao_cao.txt"""
import csv
import os
import sys

import cv2

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import models  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.vision.engine import VisionEngine, roi_sang_pixel, tao_detector  # noqa: E402

SO_ANH = 5
THU_MUC = "danh_gia"
FILE_CSV = os.path.join(THU_MUC, "ket_qua.csv")
COT = ["anh", "huong", "may_dem", "nguoi_dem"]


def tao():
    if os.path.exists(FILE_CSV):
        raise SystemExit(f"Da co {FILE_CSV}. Muon tao lai thi xoa thu muc {THU_MUC} truoc.")
    engine = VisionEngine(tao_detector())
    if engine.detector is None:
        raise SystemExit("Chua cai ultralytics (YOLO)")
    db = SessionLocal()
    cams = {}
    for c in db.query(models.Camera).order_by(models.Camera.id).all():
        cams.setdefault(c.direction, c)          # moi huong lay camera dau tien
    db.close()
    os.makedirs(THU_MUC, exist_ok=True)
    rows = []
    for huong, cam in cams.items():
        cap = cv2.VideoCapture(cam.stream_url)
        tong = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if tong <= 0:
            print(f"[{huong}] khong doc duoc video {cam.stream_url} -> bo qua")
            continue
        roi = (cam.roi_config or {}).get("polygon")
        for k in range(SO_ANH):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(tong * (k + 0.5) / SO_ANH))   # rai deu theo video
            ok, frame = cap.read()
            if not ok:
                continue
            frame = engine.thu_nho(frame)
            h, w = frame.shape[:2]
            roi_px = roi_sang_pixel(roi, w, h)
            det = engine.phat_hien_xe(frame)
            dem = engine.dem_xe(det, roi_px)
            ten = f"{huong}_{k + 1}"
            goc = frame.copy()
            if roi_px is not None:
                cv2.polylines(goc, [roi_px], True, (255, 255, 0), 2)
            goc = cv2.resize(goc, None, fx=2, fy=2)                           # phong to de dem tay de hon
            cv2.imwrite(os.path.join(THU_MUC, ten + "_goc.jpg"), goc)
            cv2.imwrite(os.path.join(THU_MUC, ten + "_may.jpg"), engine.ve_ket_qua(frame, det, roi_px, dem))
            rows.append({"anh": ten, "huong": huong, "may_dem": dem["total"], "nguoi_dem": ""})
            print(f"{ten}: may dem {dem['total']} xe")
        cap.release()
    with open(FILE_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COT)
        w.writeheader()
        w.writerows(rows)
    print(f"\nDa tao {len(rows)} anh trong thu muc {THU_MUC}. Gio dem tay va dien cot nguoi_dem trong {FILE_CSV}")


def doc_csv():
    with open(FILE_CSV, encoding="utf-8-sig") as f:
        text = f.read()
    dau_phan_cach = ";" if ";" in text.splitlines()[0] else ","     # Excel tieng Viet hay luu bang dau ;
    return list(csv.DictReader(text.splitlines(), delimiter=dau_phan_cach))


def tinh():
    rows = [r for r in doc_csv() if r["nguoi_dem"].strip()]
    if not rows:
        raise SystemExit(f"Chua dien cot nguoi_dem trong {FILE_CSV}")
    nhom = {}
    for r in rows:
        nhom.setdefault(r["huong"], []).append((int(r["may_dem"]), int(r["nguoi_dem"])))
    nhom["TONG"] = [x for v in list(nhom.values()) for x in v]
    dong = [f"{'Huong':<8}{'So anh':>8}{'May dem':>10}{'Nguoi dem':>11}{'Sai so TB':>11}{'Do chinh xac':>14}"]
    for huong, ds in nhom.items():
        may = sum(m for m, _ in ds)
        nguoi = sum(n for _, n in ds)
        sai = sum(abs(m - n) for m, n in ds)
        chinh_xac = max(0.0, 1 - sai / nguoi) if nguoi else 0.0
        dong.append(f"{huong:<8}{len(ds):>8}{may:>10}{nguoi:>11}{sai / len(ds):>11.1f}{chinh_xac:>13.0%}")
    dong.append("Do chinh xac = 1 - tong |may dem - nguoi dem| / tong nguoi dem")
    bao_cao = "\n".join(dong)
    print(bao_cao)
    with open(os.path.join(THU_MUC, "bao_cao.txt"), "w", encoding="utf-8") as f:
        f.write(bao_cao + "\n")
    print(f"\nDa luu {os.path.join(THU_MUC, 'bao_cao.txt')}")


if __name__ == "__main__":
    lenh = sys.argv[1] if len(sys.argv) > 1 else ""
    if lenh == "tao":
        tao()
    elif lenh == "tinh":
        tinh()
    else:
        raise SystemExit("Cach dung: python tools/danh_gia.py tao | tinh")
