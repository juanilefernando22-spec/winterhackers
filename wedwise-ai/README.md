# WedWise AI — Smart Wedding Seating Planner (Firebase Edition)

A responsive, full-stack wedding seating management platform wired to **Firebase Authentication** and **Cloud Firestore** with real-time `onSnapshot` synchronization, separate Organiser & Guest portals, an AI constraint-solving seating engine, standards-compliant QR code generation & check-in, overflow/emergency seating approval workflows, table damage alerts, and a permanent 3-section sidebar (**1. Reception · 2. Marriage · 3. Gift Ideas**).

## Setup & Environment Variables

1. Install Python dependencies (already installed in `.venv` if created during setup):
   ```bash
   cd /Users/nethrashrees/.gemini/antigravity/scratch/wedwise-ai
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and fill in your Firebase project values:
   ```bash
   cp .env.example .env
   ```
   - `FIREBASE_PROJECT_ID`
   - `GOOGLE_APPLICATION_CREDENTIALS` (path to your downloaded service-account JSON key — keep it outside the repo or gitignored)
   - `FIREBASE_API_KEY`, `FIREBASE_AUTH_DOMAIN`, `FIREBASE_STORAGE_BUCKET`, `FIREBASE_MESSAGING_SENDER_ID`, `FIREBASE_APP_ID`
   - Never commit `.env` or service-account JSON files to GitHub (covered by `.gitignore`).
3. Deploy Firestore Security Rules & Indexes (requires Node.js / Firebase CLI):
   ```bash
   npx -y firebase-tools@latest login
   npx -y firebase-tools@latest use <YOUR_PROJECT_ID>
   npx -y firebase-tools@latest deploy --only firestore:rules,firestore:indexes
   ```
4. Enable **Email/Password** in Firebase Console → Authentication → Sign-in method (or deploy `auth` config via Firebase CLI).
5. Start the server:
   ```bash
   .venv/bin/python3 run.py
   ```
   Open **http://127.0.0.1:8080** (or your configured `PORT`).

## Architecture & Security

- **Backend (`backend/firebase_app.py`, `backend/firestore_repo.py`, `backend/server.py`)**:
  - Uses Firebase Admin SDK to create Auth users, assign role/wedding custom claims (`role`, `wedding_id`, `wedding_code`), verify ID tokens, validate wedding codes server-side via `wedding_codes/{code}`, run the AI seating engine, and write atomic Firestore updates.
  - Zero passwords or password hashes are stored in Firestore.
  - Every wedding's data is isolated under `weddings/{wedding_id}/...`.
  - Guest lookup keys are SHA-256 hashed in `guest_lookups` (Admin SDK only).
  - Deterministic `seat_assignments` document IDs (`{event_type}__{table_id}__{seat_number}`) prevent double-booking.
- **Frontend (`frontend/js/firebase.js`, `frontend/js/api.js`, `frontend/js/pages/*.js`)**:
  - Dynamically loads safe public Firebase config from `/api/firebase-config`.
  - Uses Firebase Modular Web SDK v10.14.1 with `browserLocalPersistence` so sessions persist across page refreshes.
  - Attaches `Authorization: Bearer <ID Token>` on all protected API calls (including QR pass SVG and CSV export downloads).
  - Subscribes to Firestore `onSnapshot` listeners for live real-time updates across Overview, Guest Management, Seating Maps, QR Check-In, Emergency Tables, Damage Alerts, Marriage Details, Announcements, Gift Ideas, and Guest Dashboard.
  - Shows accurate live sync state (`Live`, `Connected`, `Sync Error`, `Offline`) in the navbar and cleans up listeners and camera streams on navigation or sign-out.
- **Security Rules (`firestore.rules`)**:
  - Default-deny catch-all, strict custom-claim isolation per wedding, zero cross-guest PII exposure, Admin SDK-only writes for sensitive/atomic collections, and schema/type/range/URL/password-field validation.
