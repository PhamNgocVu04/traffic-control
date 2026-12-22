# Phần mềm điều khiển giao thông tích hợp camera — Nhóm 1

Sprint 0: bộ khung dự án (FastAPI + SQLAlchemy + Dashboard).

## Cài đặt và chạy

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Mở trình duyệt: http://127.0.0.1:8000 (Dashboard) — http://127.0.0.1:8000/docs (API).
Chạy test: `pytest -q`

Mặc định dùng SQLite (`traffic.db`). Dùng PostgreSQL: đặt biến môi trường
`DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/traffic`.

## Sprint 6: đo vận tốc, đếm ngược đèn, bản online

**Đo vận tốc** ([app/vision/speed.py](app/vision/speed.py)):
1. *Hiệu chỉnh*: 4 điểm trên ảnh là 4 góc một hình chữ nhật thật trên mặt đường (ví dụ 1 làn xe × vài vạch sơn đứt đoạn).
   Ma trận homography đổi pixel → mét trên mặt đường (khử phối cảnh).
2. *Theo vết*: mỗi lần nhận diện, nối xe với vết cũ gần nhất (đo bằng mét, có dự đoán vị trí theo vận tốc).
3. *Vận tốc* = độ dốc đường thẳng khớp vị trí theo thời gian trong 1,5 giây gần nhất × 3,6 (km/h),
   lấy trung vị 5 lần gần nhất. Thời gian là thời gian của video (số khung / FPS gốc), không phụ thuộc máy nhanh hay chậm.

Hiệu chỉnh sẵn cho 4 video mẫu ([app/seed.py](app/seed.py)): Nam (cao tốc Mỹ: làn 3,66 m, chu kỳ vạch 12,19 m)
và Đông (Autobahn: làn 3,75 m, chu kỳ vạch 18 m) dựa trên vạch sơn chuẩn; Bắc và Tây không có vạch chuẩn nên
ước lượng từ mô hình camera, sai số lớn hơn. Hiệu chỉnh lại (server đang chạy):

```bash
python tools/hieu_chinh_toc_do.py East            # xem lưới 5 m của hiệu chỉnh hiện tại
python tools/hieu_chinh_toc_do.py East 3.75 54    # click 4 góc: xa-trái, xa-phải, gần-phải, gần-trái
```

**Đếm ngược đèn**: dưới cột đèn trên video mỗi hướng và cạnh đèn trên Dashboard. Đèn đỏ = thời gian xanh còn lại
của hướng kia + 3 giây vàng. Chế độ Manual không đếm ngược (điều phối viên tự đổi pha).

**Đưa lên mạng miễn phí** (Hugging Face Spaces, CPU 2 nhân, 16 GB RAM): xem hướng dẫn đầu file
[tools/trien_khai_hf.py](tools/trien_khai_hf.py), sau đó chỉ cần
`python tools/trien_khai_hf.py <tai-khoan>/<ten-space>` → link `https://<tai-khoan>-<ten-space>.hf.space`.

## Cấu trúc

| Thư mục | Phân hệ | Người phụ trách | Sprint |
|---|---|---|---|
| app/vision | Vision Engine (OpenCV, YOLOv8, ROI) | Dev AI | 1–2 |
| app/controller | Traffic Controller (State Machine, Auto/Manual) | Dev Backend | 3 |
| app/api, app/models.py | REST API, CSDL 5 bảng | Dev Backend | 0–4 |
| dashboard | Web Dashboard | Dev Frontend | 1, 4 |
| tests | pytest | Tester | mọi Sprint |
| data/videos | 4 video mô phỏng (không đẩy lên Git) | Cả nhóm | 0 |

## Quy ước Git
- `main`: bản ổn định để demo · `dev`: tích hợp · `feature/<ten>`: mỗi người một nhánh.
- Mỗi task: tạo nhánh từ `dev` → code + test → Pull Request vào `dev`.
