"""Sprint 6: hieu chinh do van toc cho 1 camera (server phai dang chay, dang nhap admin nhu chon_roi.py).
Can 1 hinh chu nhat THAT tren mat duong biet kich thuoc, vi du: 1 lan xe (rong ~3.5 m) x vai vach son dut doan.
  Xem hieu chinh hien tai:   python tools/hieu_chinh_toc_do.py East
  Hieu chinh lai:            python tools/hieu_chinh_toc_do.py East 3.75 54
                             (rong 3.75 m, dai 54 m = 3 chu ky vach dut 6 m + khoang 12 m)
Click 4 goc theo thu tu: XA-TRAI -> XA-PHAI -> GAN-PHAI -> GAN-TRAI.
Luoi vang (moi o 5 m) hien ngay de kiem tra: cac duong ngang phai cach deu tren mat duong that,
2 canh doc phai trung vach lan.
  - Chuot phai: xoa diem vua them   - C: lam lai   - Enter: luu len server   - Esc: thoat"""
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.vision.speed import HieuChinh  # noqa: E402
from chon_roi import chuan_hoa, goi_api, lay_khung_hinh_dau  # noqa: E402

THU_TU = ["xa-trai", "xa-phai", "gan-phai", "gan-trai"]


def ve_luoi(img, calib: HieuChinh | None):
    if calib is None:
        return
    h, w = img.shape[:2]
    for line in calib.luoi(w, h, 5.0):
        cv2.polylines(img, [line.reshape(-1, 1, 2)], False, (0, 255, 255), 1, cv2.LINE_AA)
    cv2.polylines(img, [np.int32([[x * w, y * h] for x, y in calib.points])], True, (0, 0, 255), 2)


def main():
    if len(sys.argv) not in (2, 4):
        raise SystemExit(__doc__)
    direction = sys.argv[1]
    cams = {c["direction"]: c for c in goi_api("GET", "/api/cameras")}
    if direction not in cams:
        raise SystemExit(f"Khong co camera huong {direction}")
    frame = lay_khung_hinh_dau(cams[direction]["stream_url"])
    h, w = frame.shape[:2]
    hien_tai = HieuChinh.tu_cau_hinh((cams[direction].get("roi_config") or {}).get("speed"))

    if len(sys.argv) == 2:                     # chi xem
        if hien_tai is None:
            raise SystemExit(f"Camera {direction} chua hieu chinh van toc")
        img = frame.copy()
        ve_luoi(img, hien_tai)
        cv2.putText(img, f"{hien_tai.width_m} m x {hien_tai.length_m} m - bam phim bat ky de thoat",
                    (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        cv2.imshow(f"Hieu chinh van toc - {direction}", img)
        cv2.waitKey(0)
        cv2.destroyAllWindows()
        return

    rong, dai = float(sys.argv[2]), float(sys.argv[3])
    points, win = [], f"Hieu chinh van toc - {direction} ({rong} m x {dai} m)"

    def on_mouse(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN and len(points) < 4:
            points.append((x, y))
        elif event == cv2.EVENT_RBUTTONDOWN and points:
            points.pop()

    cv2.namedWindow(win)
    cv2.setMouseCallback(win, on_mouse)
    while True:
        img = frame.copy()
        calib = HieuChinh(chuan_hoa(points, w, h), rong, dai) if len(points) == 4 else None
        ve_luoi(img, calib)
        for i, p in enumerate(points):
            cv2.circle(img, p, 5, (0, 0, 255), -1)
            cv2.putText(img, THU_TU[i], (p[0] + 6, p[1] - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)
        goi_y = f"Click diem {THU_TU[len(points)]}" if len(points) < 4 else "Kiem tra luoi vang roi bam Enter de luu"
        cv2.putText(img, goi_y + " | Phai: xoa | C: lam lai | Esc: thoat", (8, 22),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 2)
        cv2.imshow(win, img)
        key = cv2.waitKey(20) & 0xFF
        if key == 27:
            print("Da thoat, khong luu.")
            break
        if key in (ord("c"), ord("C")):
            points.clear()
        if key == 13 and calib is not None:
            body = {"points": chuan_hoa(points, w, h), "width_m": rong, "length_m": dai}
            print(goi_api("PUT", f"/api/cameras/{direction}/speed-calibration", body))
            break
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
