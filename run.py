"""Single-command launcher for WedWise AI (FastAPI + built React frontend)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND_DIR = ROOT / "backend"
FRONTEND_DIR = ROOT / "frontend"
DIST_INDEX = FRONTEND_DIR / "dist" / "index.html"
VENV_DIR = BACKEND_DIR / ".venv"


def get_venv_python() -> Path:
    if os.name == "nt":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def has_required_packages(python_exe: Path) -> bool:
    check = subprocess.run(
        [str(python_exe), "-c", "import fastapi, uvicorn, sqlalchemy, ortools"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return check.returncode == 0


def ensure_backend_env() -> Path:
    venv_python = get_venv_python()
    if venv_python.exists() and has_required_packages(venv_python):
        return venv_python

    if has_required_packages(Path(sys.executable)):
        return Path(sys.executable)

    if not venv_python.exists():
        print("Creating Python virtual environment in backend/.venv ...")
        subprocess.run([sys.executable, "-m", "venv", str(VENV_DIR)], check=True)

    print("Installing backend dependencies from requirements.txt ...")
    subprocess.run(
        [str(venv_python), "-m", "pip", "install", "-r", str(BACKEND_DIR / "requirements.txt")],
        check=True,
    )
    return venv_python


def ensure_frontend_build() -> None:
    if DIST_INDEX.exists():
        return
    npm = shutil.which("npm")
    if not npm:
        raise RuntimeError(
            "frontend/dist is missing and npm was not found on PATH. "
            "Install Node.js 20+ or extract the pre-built archive."
        )
    print("Building frontend (frontend/dist not found) ...")
    if not (FRONTEND_DIR / "node_modules").exists():
        subprocess.run([npm, "install"], cwd=str(FRONTEND_DIR), check=True)
    subprocess.run([npm, "run", "build"], cwd=str(FRONTEND_DIR), check=True)


def main() -> None:
    host = os.environ.get("HOST", "127.0.0.1")
    port = os.environ.get("PORT", "8000")

    python_exe = ensure_backend_env()
    ensure_frontend_build()

    print(f"\nWedWise AI is running at http://{host}:{port}")
    print(f"API Docs: http://{host}:{port}/docs\n")

    cmd = [
        str(python_exe),
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        host,
        "--port",
        port,
    ]
    try:
        subprocess.run(cmd, cwd=str(BACKEND_DIR), check=True)
    except KeyboardInterrupt:
        print("\nWedWise AI stopped.")


if __name__ == "__main__":
    main()
