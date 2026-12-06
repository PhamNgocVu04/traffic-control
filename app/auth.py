"""Sprint 5: dang nhap va phan quyen (admin | operator).
Mat khau bam PBKDF2-SHA256, token ky bang HMAC, het han sau 8 gio (chi dung thu vien chuan Python)."""
import base64
import hashlib
import hmac
import json
import os
import time

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import models
from app.database import get_db

SECRET_KEY = os.getenv("SECRET_KEY", "doi-khoa-nay-khi-trien-khai-that")
TOKEN_HOURS = 8
bearer = HTTPBearer(auto_error=False)
router = APIRouter(prefix="/api/auth")


# ---------- Mat khau: chi luu ban bam, khong luu chu tro ----------
def bam_mat_khau(mat_khau: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    h = hashlib.pbkdf2_hmac("sha256", mat_khau.encode(), salt, 100_000)
    return salt.hex() + "$" + h.hex()


def kiem_tra_mat_khau(mat_khau: str, da_bam: str) -> bool:
    salt = bytes.fromhex(da_bam.split("$")[0])
    return hmac.compare_digest(bam_mat_khau(mat_khau, salt), da_bam)


# ---------- Token: <du lieu>.<chu ky>, sua 1 ky tu la chu ky sai ----------
def _ky(body: str) -> str:
    return hmac.new(SECRET_KEY.encode(), body.encode(), hashlib.sha256).hexdigest()


def tao_token(user: models.User) -> str:
    data = {"uid": user.id, "role": user.role, "exp": int(time.time()) + TOKEN_HOURS * 3600}
    body = base64.urlsafe_b64encode(json.dumps(data).encode()).decode()
    return body + "." + _ky(body)


def doc_token(token: str) -> dict | None:
    try:
        body, sig = token.split(".")
        if not hmac.compare_digest(sig, _ky(body)):
            return None
        data = json.loads(base64.urlsafe_b64decode(body))
        return data if data["exp"] > time.time() else None
    except (ValueError, KeyError):
        return None


# ---------- Kiem tra quyen cho tung API ----------
def nguoi_dung_hien_tai(cred: HTTPAuthorizationCredentials | None = Depends(bearer),
                        db: Session = Depends(get_db)) -> models.User:
    data = doc_token(cred.credentials) if cred else None
    user = db.get(models.User, data["uid"]) if data else None
    if user is None:
        raise HTTPException(status_code=401, detail="Chua dang nhap hoac phien da het han")
    return user


def can_quyen(*roles: str):
    def kiem_tra(user: models.User = Depends(nguoi_dung_hien_tai)) -> models.User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Tai khoan khong du quyen")
        return user
    return kiem_tra


dang_nhap = can_quyen("admin", "operator")   # dieu phoi vien tro len: doi che do, ep pha
chi_admin = can_quyen("admin")               # chi quan tri vien: cau hinh camera, ROI


# ---------- API dang nhap ----------
class LoginIn(BaseModel):
    username: str
    password: str


def thong_tin(user: models.User) -> dict:
    return {"id": user.id, "username": user.username, "full_name": user.full_name, "role": user.role}


@router.post("/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.username == data.username).first()
    if user is None or not kiem_tra_mat_khau(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Sai ten dang nhap hoac mat khau")
    db.add(models.SystemLog(user_id=user.id, action_type="LOGIN", details=f"{user.username} dang nhap"))
    db.commit()
    return {"token": tao_token(user), **thong_tin(user)}


@router.get("/me")
def me(user: models.User = Depends(nguoi_dung_hien_tai)):
    return thong_tin(user)