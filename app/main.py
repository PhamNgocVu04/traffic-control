import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.database import Base, engine
from app.api.routes import router
from app.api.stream import router as stream_router
from app.api.monitor import router as monitor_router
from app.seed import seed_cameras, seed_users
from app.auth import router as auth_router
from app.api.report import router as report_router
from app.vision.worker import manager
from app.controller import loop as control_loop

Base.metadata.create_all(bind=engine)  # tao 5 bang neu chua co
seed_cameras()                          # tao san 4 camera neu CSDL trong
seed_users()                            # tao san tai khoan admin + dieu phoi vien


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Khi server bat: chay 4 CameraWorker (doc video + dem xe). Test thi tat de chay nhanh.
    loop = None
    if os.getenv("DISABLE_WORKERS") != "1":
        manager.start_all()
        loop = control_loop.khoi_dong()  # vong dieu khien den Auto (Sprint 3)
    yield
    if loop:
        loop.stop()
    manager.stop_all()                  # khi server tat: dung cac worker


app = FastAPI(title="Phan mem dieu khien giao thong tich hop camera", version="0.4.0", lifespan=lifespan)
app.include_router(router)
app.include_router(stream_router)
app.include_router(monitor_router)
app.include_router(auth_router)
app.include_router(report_router)

DASHBOARD_DIR = Path(__file__).resolve().parent.parent / "dashboard"
app.mount("/dashboard", StaticFiles(directory=DASHBOARD_DIR, html=True), name="dashboard")


@app.get("/")
def root():
    return RedirectResponse("/dashboard/")