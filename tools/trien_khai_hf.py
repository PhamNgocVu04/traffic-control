"""Dua web len Hugging Face Spaces (mien phi) -> link https://<tai-khoan>-<ten-space>.hf.space
Lam 1 lan:
  1. Tao tai khoan https://huggingface.co (mien phi, khong can the ngan hang)
  2. Settings > Access Tokens > Create new token, loai "Write" -> copy token
  3. .venv\\Scripts\\pip install huggingface_hub
  4. .venv\\Scripts\\hf auth login        (dan token vao)
Moi lan cap nhat code:
  .venv\\Scripts\\python tools/trien_khai_hf.py <tai-khoan>/<ten-space>
  vd: .venv\\Scripts\\python tools/trien_khai_hf.py nhom1/giao-thong
Doi mat khau ban online (khuyen dung, vi link cong khai): dat bien moi truong truoc khi chay
  set ADMIN_PASSWORD=...   set OPERATOR_PASSWORD=...
Space tu build Docker (~5-10 phut lan dau), xem tien do o tab "Logs" tren trang Space."""
import os
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VIDEOS = ["north", "south", "east", "west"]


def danh_sach_file() -> list[tuple[str, Path]]:
    """(duong dan tren Space, file tren may). Chi gui nhung gi can de chay web."""
    files = [(n, ROOT / n) for n in ("Dockerfile", ".dockerignore", "requirements.txt")]
    for thu_muc in ("app", "dashboard"):
        for p in sorted((ROOT / thu_muc).rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
                files.append((p.relative_to(ROOT).as_posix(), p))
    for v in VIDEOS:
        files.append((f"data/videos/{v}.mp4", ROOT / "data" / "videos" / f"{v}.mp4"))
    if (ROOT / "yolov8n.pt").exists():           # co san thi gui luon, khoi tai lai tren server
        files.append(("yolov8n.pt", ROOT / "yolov8n.pt"))
    files.append(("README.md", ROOT / "deploy" / "huggingface" / "README.md"))  # trang gioi thieu Space
    thieu = [str(p) for _, p in files if not p.exists()]
    if thieu:
        raise SystemExit("Thieu file:\n  " + "\n  ".join(thieu))
    return files


def main():
    if len(sys.argv) != 2 or "/" not in sys.argv[1]:
        raise SystemExit(__doc__)
    repo_id = sys.argv[1]
    try:
        from huggingface_hub import CommitOperationAdd, HfApi
    except ImportError:
        raise SystemExit("Chua cai: .venv\\Scripts\\pip install huggingface_hub")
    api = HfApi()
    try:
        print("Dang nhap voi tai khoan:", api.whoami()["name"])
    except Exception:
        raise SystemExit("Chua dang nhap: chay  .venv\\Scripts\\hf auth login  roi dan token (quyen Write)")

    files = danh_sach_file()
    tong_mb = sum(p.stat().st_size for _, p in files) / 1e6
    print(f"Se tai len {len(files)} file ({tong_mb:.0f} MB) vao Space {repo_id}")

    api.create_repo(repo_id, repo_type="space", space_sdk="docker", exist_ok=True)
    # Khoa ky token dang nhap: ngau nhien, khong dung khoa mac dinh trong code
    api.add_space_secret(repo_id, "SECRET_KEY", secrets.token_hex(32))
    for ten in ("ADMIN_PASSWORD", "OPERATOR_PASSWORD"):
        if os.getenv(ten):
            api.add_space_secret(repo_id, ten, os.environ[ten])
            print("Da dat", ten)
    api.create_commit(repo_id=repo_id, repo_type="space", commit_message="Cap nhat ban demo",
                      operations=[CommitOperationAdd(path_in_repo=n, path_or_fileobj=str(p)) for n, p in files])
    tai_khoan, ten_space = repo_id.split("/")
    print("\nXong. Space dang build (5-10 phut lan dau):")
    print(f"  Trang Space : https://huggingface.co/spaces/{repo_id}")
    sub = f"{tai_khoan}-{ten_space}".lower().replace("_", "-").replace(".", "-")
    print(f"  Link web    : https://{sub}.hf.space")


if __name__ == "__main__":
    main()
