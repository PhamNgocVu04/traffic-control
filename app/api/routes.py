import time

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app import models, schemas
from app.controller.traffic_controller import controller
from app.auth import dang_nhap, chi_admin

router = APIRouter(prefix="/api")


def ghi_log(db: Session, action: str, details: str, user_id: int | None = None):
    db.add(models.SystemLog(user_id=user_id, action_type=action, details=details))
    db.commit()


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/cameras", response_model=list[schemas.CameraOut])
def list_cameras(db: Session = Depends(get_db)):
    return db.query(models.Camera).all()


@router.post("/cameras", response_model=schemas.CameraOut, status_code=201)
def create_camera(data: schemas.CameraIn, db: Session = Depends(get_db),
                  user: models.User = Depends(chi_admin)):
    cam = models.Camera(**data.model_dump())
    db.add(cam); db.commit(); db.refresh(cam)
    ghi_log(db, "ADD_CAMERA", f"Them camera {cam.name} huong {cam.direction}", user.id)
    return cam


@router.get("/status")
def get_status():
    return controller.trang_thai(time.monotonic())


@router.post("/control/mode")
def set_mode(data: schemas.ModeIn, db: Session = Depends(get_db),
             user: models.User = Depends(dang_nhap)):
    controller.chuyen_che_do(data.mode)
    ghi_log(db, f"SWITCH_{data.mode}", f"Chuyen che do sang {data.mode}", user.id)
    return controller.trang_thai(time.monotonic())


@router.post("/control/force-phase")
def force_phase(data: schemas.ForcePhaseIn, db: Session = Depends(get_db),
                user: models.User = Depends(dang_nhap)):
    try:
        steps = controller.ep_pha(data.direction_pair, time.monotonic())
    except PermissionError as e:
        raise HTTPException(status_code=409, detail=str(e))
    ghi_log(db, "OVERRIDE_GREEN", f"Ep xanh {data.direction_pair}: {steps}", user.id)
    return {"steps": steps, **controller.trang_thai(time.monotonic())}


def lay_logs(db: Session, limit: int = 20) -> list[dict]:
    rows = db.query(models.SystemLog).order_by(models.SystemLog.id.desc()).limit(limit).all()
    ten = {u.id: u.username for u in db.query(models.User).all()}   # user_id -> ten dang nhap
    return [{"id": r.id, "action": r.action_type, "details": r.details, "user": ten.get(r.user_id),
             "created_at": models.iso_utc(r.created_at)} for r in rows]


@router.get("/logs")
def list_logs(limit: int = 20, db: Session = Depends(get_db)):
    return lay_logs(db, limit)