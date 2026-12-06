import os

# Cho test dung CSDL rieng, khong ghi lan vao traffic.db that
os.environ["DATABASE_URL"] = "sqlite:///./test_traffic.db"
# Test khong chay 4 CameraWorker (khong can video that, chay nhanh)
os.environ["DISABLE_WORKERS"] = "1"

# Xoa CSDL test cu de moi lan chay test deu bat dau tu du lieu sach
if os.path.exists("test_traffic.db"):
    os.remove("test_traffic.db")

# Sprint 5: cac API dieu khien can dang nhap. Test cu khong lo phan nay -> gia lap san 1 admin.
# tests/test_auth.py tat gia lap nay de kiem tra dang nhap that.
from app.main import app  # noqa: E402
from app import models  # noqa: E402
from app.auth import dang_nhap, chi_admin  # noqa: E402

_admin = models.User(id=1, username="admin", full_name="Quan tri vien", role="admin")
app.dependency_overrides[dang_nhap] = lambda: _admin
app.dependency_overrides[chi_admin] = lambda: _admin