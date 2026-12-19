# WedWise AI – Smart Wedding Seating Planner

A full-stack, luxury wedding management and AI-powered seating planner built with **React 19, TypeScript, Tailwind CSS, Framer Motion, Recharts, FastAPI, SQLAlchemy (SQLite WAL), Google OR-Tools CP-SAT, and QR code scanning**.

## Quick Start

### One-Command Launch (Recommended)
```bash
python3 run.py
```
*(On Windows, use `python run.py` if `python3` isn't aliased.)*

`run.py` automatically uses `backend/.venv` (or creates it and installs `requirements.txt` if missing), builds `frontend/dist` only if needed, and serves both the React frontend and FastAPI backend at **http://127.0.0.1:8000** (API docs at **http://127.0.0.1:8000/docs**).

### Manual Setup (Development Mode)

#### 1. Backend Setup (Python 3.12+)
```powershell
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
On first startup, the backend automatically creates the SQLite database (`wedwise.db`), seeds realistic sample wedding data, and runs the **Google OR-Tools** seating optimizer.

### 2. Frontend Setup (Node.js 20+)
```powershell
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173** in your browser (API docs at **http://127.0.0.1:8000/docs**).

After installing dependencies once, you can launch both servers together using `start-wedwise.bat`.

---

## Pre-Seeded Demo Credentials

These credentials and the sample wedding data are for local demonstration only. Do not use them in a public or production deployment.

- **Unique Wedding Organiser Code:** `WED-2026-A82K9` (*Aarav & Meera's Royal Celebration*)
- **Organiser Portal Login:** `elena@wedwise.ai` / `Wedding2026!`
- **Guest Portal Login:** Code `WED-2026-A82K9` · Invitation ID `INV-101` · Mobile `9876543210`

## Configuration for Deployment

The app generates a temporary JWT signing key when `WEDWISE_JWT_SECRET` is not set. This is suitable for local development, but active sessions will be invalidated when the server restarts. Set a persistent, randomly generated secret in your deployment environment:

```powershell
$env:WEDWISE_JWT_SECRET = (python -c "import secrets; print(secrets.token_urlsafe(32))")
```

Never commit `.env` files, production credentials, or real guest data.

---

## Key Features

- **Luxury Editorial Theme:** Ivory, champagne gold, beige, white, and soft blush pink with `Cormorant Garamond` serif headings, `Plus Jakarta Sans` body typography, smooth Framer Motion transitions, and custom wedding photography.
- **Separate Organiser & Guest Portals:** Role-based JWT authentication, strict wedding data isolation, automatic unique organiser code generation (`WED-YYYY-XXXXX`), duplicate guest prevention by invitation ID and mobile number.
- **Google OR-Tools AI Seating Engine:** Constraint optimization respecting physical table capacities, unique seat assignments, reserved wheelchair spaces (never assigned to standard guests), priority seating rows, family grouping, damaged-table exclusion, locked manual overrides, and approval-gated emergency overflow tables.
- **Permanent 3-Section Sidebar:**
  1. **Reception:** Overview dashboard & charts, editable Guest Registrations table, live QR Check-In (camera + image upload + manual search + duplicate prevention), AI Seating Engine + audit trail, Interactive Floor Plan with drag-and-drop conflict validation, Table Availability, Wheelchair Seating, Priority Seating (`Yes/No`), Overflow & Emergency Seating, and Table Damage Alerts (no auto-move without validated approval).
  2. **Marriage:** Separately configurable Marriage venue/date/time, Marriage guest attendance, Marriage-day interactive seating chart, and Event Announcements.
  3. **Gift Ideas:** Organiser CRUD with image uploads, categories, descriptions, optional links, and a read-only Guest Preview clearly labeled as optional suggestions.
