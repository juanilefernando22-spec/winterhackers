# WedWise AI — AWS Cloud Deployment & Verification Guide

This repository contains the upgraded **AWS-powered full-stack WedWise AI** alongside the preserved original app:

- **`aws-backend/`**: Python FastAPI + SQLAlchemy 2.0 + Alembic migrations + Amazon RDS PostgreSQL + Amazon Cognito + Amazon S3 (private presigned URLs) + Amazon Bedrock (advisory recommendations) + Amazon CloudWatch structured JSON logging (PII-scrubbed) + deterministic transactional seating constraint solver.
- **`aws-frontend/`**: React 18 + TypeScript + Vite SPA preserving the luxury ivory / champagne-gold / blush wedding theme, connected via `VITE_API_BASE_URL` in `src/services/api.ts`.
- **Preserved originals**: `frontend/`, `backend/`, `run.py`, `backend/data/wedwise.db` were left intact and untouched.

## 1. Local Development

### Backend (FastAPI)
```bash
cd aws-backend
cp .env.example .env
# Edit .env: set DEV_LOCAL_AUTH=true and a local DEV_JWT_SECRET ONLY for local testing
# (DEV_LOCAL_AUTH is strictly disabled when ENVIRONMENT=production)
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload --port 8080
```
Health check: `http://127.0.0.1:8080/health`  
API docs: `http://127.0.0.1:8080/docs`

### Frontend (React + TypeScript + Vite)
Requires Node.js 18+:
```bash
cd aws-frontend
cp .env.example .env
npm install
npm run dev
```
Open `http://localhost:5173`.

## 2. Production AWS Setup Checklist

### A. Amazon RDS (PostgreSQL 15+)
1. Create a private PostgreSQL instance (e.g. `db.t4g.micro` for hackathon).
2. Enable encryption at rest and **do not** make it publicly accessible.
3. Configure its security group to allow TCP `5432` **only** from the AWS App Runner VPC Connector security group.
4. Store the connection string in **AWS Secrets Manager** (`DATABASE_URL`):
   `postgresql+psycopg://<USER>:<PASS>@<RDS_ENDPOINT>:5432/wedwise?sslmode=require`

### B. Amazon Cognito
1. Create a User Pool with email sign-in.
2. Add custom attributes: `custom:role` (String) and `custom:wedding_id` (String).
3. Create two groups: `organiser` and `guest`.
4. Create an App Client with `ALLOW_USER_PASSWORD_AUTH` enabled (no secret required, or set `COGNITO_APP_CLIENT_SECRET`).
5. Record `COGNITO_USER_POOL_ID`, `COGNITO_APP_CLIENT_ID`, and `COGNITO_REGION`.

### C. Amazon S3 (Private Bucket)
1. Create a bucket with **Block all public access = ON** and **SSE-S3 (AES256)** encryption.
2. Configure CORS to allow `PUT` and `GET` from your Amplify domain (`https://<app>.amplifyapp.com`) and `http://localhost:5173` for dev.

### D. Amazon Bedrock (Optional AI Advisor)
1. Enable model access (e.g., `amazon.nova-lite-v1:0`) in your chosen `BEDROCK_REGION` (e.g. `us-east-1`).
2. Set `BEDROCK_MODEL_ID` in App Runner. Bedrock is strictly advisory; physical seat constraints are always enforced by the deterministic SQL solver.

### E. AWS App Runner (Backend Hosting)
1. Attach an IAM **Instance Role** with least-privilege permissions for:
   - `cognito-idp:AdminCreateUser`, `AdminSetUserPassword`, `AdminAddUserToGroup`, `AdminUpdateUserAttributes` (scoped to your User Pool ARN)
   - `s3:PutObject`, `s3:GetObject` (scoped to `arn:aws:s3:::<BUCKET>/weddings/*`)
   - `bedrock:InvokeModel` (scoped to your chosen model ARN)
   - `secretsmanager:GetSecretValue` (scoped to your secret ARN)
   - `logs:CreateLogGroup`, `CreateLogStream`, `PutLogEvents` (optional; App Runner captures stdout automatically into CloudWatch)
2. Deploy from GitHub using `aws-backend/apprunner.yaml` or container image built from `aws-backend/Dockerfile`.
3. Configure a **VPC Connector** pointing to your RDS VPC so App Runner reaches private RDS.
4. Set environment variables: `ENVIRONMENT=production`, `CORS_ALLOWED_ORIGINS=https://<your-amplify-domain>`, `DATABASE_URL` (from Secrets Manager), `COGNITO_USER_POOL_ID`, `COGNITO_APP_CLIENT_ID`, `S3_BUCKET_NAME`, `BEDROCK_MODEL_ID`.
5. Set health check path to `/health`.

### F. AWS Amplify (Frontend Hosting)
1. Push repository to GitHub (confirm `.env` is ignored).
2. Connect repo in AWS Amplify Hosting — it detects `amplify.yml` (`appRoot: aws-frontend`).
3. Set environment variable `VITE_API_BASE_URL` to your App Runner HTTPS URL (no trailing slash).
4. Add SPA rewrite rule in Amplify Console (also included in `aws-frontend/public/_redirects`):
   `</^[^.]+$|\.(?!(css|gif|ico|jpg|js|png|txt|svg|woff|woff2|ttf|map|json)$)([^.]+$)/>` → `/index.html` (`200`).

## 3. End-to-End Verification Checklist (After Deploying to AWS)
- [ ] `POST /auth/organiser/register` creates user in Cognito + wedding in RDS
- [ ] `POST /auth/guest/register` validates wedding code + stores guest in RDS
- [ ] `GET /api/guests/{id}/qr` returns valid SVG pass (and blocks other guests with `403`)
- [ ] `POST /api/weddings/{id}/allocate-seating` persists seats in RDS with zero duplicates
- [ ] `POST /api/weddings/{id}/move-guest` rejects over-capacity and unapproved emergency tables (`409`)
- [ ] `POST /api/weddings/{id}/gifts/presign-upload` + S3 PUT stores image privately (direct URL returns `403`)
- [ ] Amplify frontend talks to App Runner HTTPS URL with valid CORS
- [ ] Unauthenticated & cross-wedding requests return `401` / `403` / `404`
- [ ] Structured JSON logs (with PII redacted) appear in CloudWatch Logs
