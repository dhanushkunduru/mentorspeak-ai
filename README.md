# MentorSpeak AI

MentorSpeak AI is a React/Vite frontend and FastAPI backend for communication practice. The frontend keeps its existing name-and-email-only flow, dashboard, assessments, lessons, roleplay, tasks, reports, themes, and motion. API routes below reuse the existing user-owned SQLAlchemy records.

## Existing frontend behavior

- The login screen collects only a name and email. It does not ask for a password, OTP, or email verification.
- Local development can start a backend guest session and save its bearer token in this browser. When configured, Supabase Auth creates an anonymous user; the entered email remains profile information.
- Existing React handlers still manage recording, assessment responses, lesson completion, roleplay, task completion, and reports. They now call the `/api/...` routes for session setup, daily assessment generation, evaluation, transcription, daily task generation, roleplay turns, and weekly report data.
- A name and unverified email are not proof of identity. For privacy, entering an email alone does not recover or merge another existing account. A local guest account is tied to its browser token; clearing browser storage loses that account.

Supabase anonymous sign-in creates a separate account for each browser/device. Safely recovering the same account across devices requires a verified identity flow, which is intentionally not part of the current name/email-only login.

## Backend capabilities

- `GET /health` and `GET /api/health` check database connectivity.
- `POST /api/auth/session` creates a local guest session when no bearer is supplied in local development, or updates a profile associated with the bearer session. It uses no OTP/password.
- `POST /api/evaluate` evaluates language, stores the attempt and progress, and returns an overall score out of 100, six weighted skill scores, mistakes, corrections, professional alternatives, strengths, weak areas, and suggestions.
- `GET` and `POST /api/assessments/daily` retrieve or generate a personalized daily assessment. Generation uses recent performance and saved mentor focus areas.
- `POST /api/roleplay/turn` continues an owned roleplay session and returns the partner's next turn plus coaching feedback. Start sessions with existing `POST /roleplay/start`.
- `POST /api/voice/transcribe` accepts recorded audio as multipart form field `file`; its returned transcript can then be evaluated.
- `GET` and `POST /api/tasks/daily` retrieve or generate tasks based on the latest evaluation. Complete a task through existing `POST /tasks/{task_id}/complete`.
- `GET /api/progress/{email}` returns the weekly report for the authenticated user's own profile email. `GET /api/progress/me` is the frontend's session-bound equivalent.
- Legacy routes remain available for existing clients.

Gemini calls use the asynchronous `google-genai` Python SDK. The backend default is `gemini-3.5-flash-lite`. A live call with the provided development key returned 404 for `gemini-2.5-flash` and Google's response said that model is unavailable to new users and recommended `gemini-3.5-flash-lite`. The live call with the updated model is tested separately below; set `GEMINI_MODEL` to any other model enabled for your Google AI project if needed.

## Database and identity

SQLAlchemy uses SQLite by default for local development (`sqlite:///./mentorspeak.db`). If `DATABASE_URL` is unset, this fallback works without a database server. PostgreSQL is supported using the installed Psycopg 3 driver, for example:

```dotenv
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:5432/DATABASE?sslmode=require
```

URL-encode special characters in the password. For a hosted Supabase PostgreSQL database, apply `supabase/schema.sql` in the Supabase SQL Editor before deploying. The schema includes mentors/profiles, assessment attempts and reports, roleplay sessions and turns, daily tasks, and weekly progress. SQLite has an additive compatibility step for older local databases. Do not expose a PostgreSQL password or Gemini key in frontend variables.

## Environment variables

Copy `backend/.env.example` to `backend/.env`:

```dotenv
APP_ENV=development
SUPABASE_URL=
SUPABASE_ANON_KEY=
GEMINI_API_KEY=your-gemini-api-key
GEMINI_MODEL=gemini-3.5-flash-lite
DATABASE_URL=sqlite:///./mentorspeak.db
CORS_ORIGINS=http://localhost:5173,http://localhost:5174
```

- Leave both Supabase values empty for local guest sessions. Production requires Supabase anonymous sign-in; configure Anonymous Sign-Ins in your existing Supabase Auth settings and set the same project URL and public anon/publishable key in both backend and frontend. No email provider is needed for the name/email flow.
- `GEMINI_API_KEY` is needed for AI generation, evaluation, and audio transcription. Keep it in the backend environment only.
- `GEMINI_MODEL` is optional; the tested backend default is `gemini-3.5-flash-lite`.
- `DATABASE_URL` can stay on SQLite locally. Use a hosted PostgreSQL URL for persistent hosted records; container-local SQLite is not a durable production database.
- Set `CORS_ORIGINS` to the exact browser origin(s), comma-separated, such as `http://localhost:5174` locally or your Vercel URL after deployment.

Copy `frontend/.env.example` to `frontend/.env.local`:

```dotenv
VITE_API_URL=http://127.0.0.1:8001
VITE_SUPABASE_URL=
VITE_SUPABASE_ANON_KEY=
```

The Supabase values can stay empty for local guest mode. `VITE_API_URL` is public configuration; never put private keys there.

In production, set `VITE_API_URL` to the deployed backend's HTTPS origin. Development defaults to `http://127.0.0.1:8001`; production builds report an explicit configuration error if the API URL is missing instead of silently querying the frontend host.

## Local run commands (PowerShell)

Terminal 1, install and start the backend:

```powershell
cd "C:\Users\Asus\Desktop\mentor-ai speach\backend"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Edit backend\.env and set GEMINI_API_KEY before using AI endpoints.
uvicorn app.main:app --reload --port 8001
```

If `.venv` already exists and is active, do not recreate it; run the `python -m pip install -r requirements.txt` line. This uses the Python module entry point instead of launching `pip.exe` directly.

Terminal 2, install and start the frontend:

```powershell
cd "C:\Users\Asus\Desktop\mentor-ai speach\frontend"
npm.cmd install
Copy-Item .env.example .env.local
# Keep VITE_API_URL=http://127.0.0.1:8001 for local use.
npm.cmd run dev
```

Open **http://localhost:5174/**. In this workspace the backend docs are at **http://127.0.0.1:8001/docs** and health is at **http://127.0.0.1:8001/health**. Port 8000 is occupied by a pre-existing process that this workspace cannot stop; after it is released, you can use 8000 and update `VITE_API_URL` accordingly.

## Verification steps

### Verification completed in this workspace (15 December 2026)

- `python -m pip install -r requirements.txt` completed in `backend/.venv`, including `google-genai 2.34.0` and Psycopg 3.
- `python -m pytest -q`: 11 passed. Python compile check and `npm.cmd run build` passed.
- A live Gemini SDK prompt initially failed with `gemini-2.5-flash` (HTTP 404; the API said this project must use `gemini-3.5-flash-lite`). The same live JSON prompt succeeded with `gemini-3.5-flash-lite`.
- A live HTTP smoke flow on port 8001 succeeded for health, profile/focus-area persistence, personalized daily assessment, weighted evaluation (scores summed to 55/100), daily tasks, roleplay turn plus feedback, and the email-scoped weekly report. The synthetic SQLite test account and its records were removed afterward.
- A synthetic spoken WAV generated for testing was uploaded through `/api/voice/transcribe`; it returned a non-empty transcript. This does not test browser microphone permissions or your voice.

Supabase hosted authentication/database, a separate hosted PostgreSQL server, browser microphone recording, and Vercel/Render deployment are **not verified** because no Supabase or hosting credentials were configured. Verify those manually as follows.

### 1. Backend/API and local session

```powershell
Invoke-RestMethod http://127.0.0.1:8001/health
$body = @{ name = 'Alex Mentor'; email = 'alex@example.com' } | ConvertTo-Json
$session = Invoke-RestMethod http://127.0.0.1:8001/api/auth/session -Method Post -ContentType 'application/json' -Body $body
$headers = @{ Authorization = "Bearer $($session.access_token)" }
```

In local guest mode, confirm the response contains `profile.id` and `access_token`. In Supabase mode, sign in through the frontend, then confirm `/api/auth/session` writes the profile for that anonymous bearer session.

### 2. Daily assessment, evaluation, and task persistence

```powershell
$assessment = Invoke-RestMethod http://127.0.0.1:8001/api/assessments/daily -Method Post -Headers $headers -ContentType 'application/json' -Body '{}'
$evalBody = @{ assessment_id = $assessment.id; answer = 'I would explain the idea with a short example and ask what part needs more detail.' } | ConvertTo-Json
$evaluation = Invoke-RestMethod http://127.0.0.1:8001/api/evaluate -Method Post -Headers $headers -ContentType 'application/json' -Body $evalBody
$evaluation.overall_score
$evaluation.skill_scores
$tasks = Invoke-RestMethod http://127.0.0.1:8001/api/tasks/daily -Method Post -Headers $headers
```

Check that the six skill maximums are 20, 15, 20, 20, 15, and 10, and that their returned scores sum to `overall_score`. With local SQLite, confirm rows in `assessment_responses`, `evaluation_reports`, `skill_progress`, and `daily_tasks`. Repeat the calls after restarting the backend; SQLite rows should remain.

### 3. Roleplay and weekly report

In the app, open **Roleplay**, start a scenario, and send two replies. Confirm the partner responds each turn and feedback appears. Then open **Progress**, request the weekly report, and confirm it reflects the saved assessment. Direct API weekly report check:

```powershell
$email = [Uri]::EscapeDataString($session.profile.email)
Invoke-RestMethod "http://127.0.0.1:8001/api/progress/$email" -Headers $headers
```

The route only returns data when the requested email matches the current session's own profile.

### 4. Actual speech transcription

On `http://localhost:5174/`, open an assessment, grant microphone access, record a short response, stop, and submit. The UI sends the recording to `/api/voice/transcribe`; confirm a transcript appears and then check that evaluation completes. This needs a working `GEMINI_API_KEY`, browser microphone permission, and an audio format accepted by the backend. The backend accepts audio up to 10 MB.

### 5. Build and automated backend checks

```powershell
cd "C:\Users\Asus\Desktop\mentor-ai speach\backend"
python -m pytest -q
python -m compileall -q app tests
cd ..\frontend
npm.cmd run build
```

A passing local test/build does not prove Gemini, microphone, Supabase, hosted PostgreSQL, CORS on the deployed domains, or Vercel/Render deployment. Run the manual checks above against the configured services before deploying.

## Deployment checklist

1. Apply `supabase/schema.sql` to the existing Supabase database and enable Anonymous Sign-Ins if using Supabase Auth.
2. Deploy the backend from repository root with `render.yaml`. Set `APP_ENV=production`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `GEMINI_API_KEY`, `GEMINI_MODEL`, a persistent PostgreSQL `DATABASE_URL`, and `CORS_ORIGINS` to your Vercel origin.
3. Deploy the frontend with Vercel root directory `frontend`. Set `VITE_API_URL` to the hosted FastAPI HTTPS origin and set matching public `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` if using Supabase.
4. Verify deployed `/health`, browser login and API requests, a saved AI evaluation, speech transcription, and a database record before treating deployment as production-ready.

### Vercel CLI commands

After signing in and linking the `frontend` folder to your Vercel project, add each production environment value when prompted (do not pass secret values on the command line):

```powershell
cd "C:\Users\Asus\Desktop\mentor-ai speach\frontend"
npx vercel link
npx vercel env add VITE_API_URL production
npx vercel env add VITE_SUPABASE_URL production
npx vercel env add VITE_SUPABASE_ANON_KEY production
npx vercel deploy --prod
```

Set `VITE_API_URL` to your deployed FastAPI HTTPS origin. Vercel's CLI uses `vercel deploy --prod` for production; env changes apply to a subsequent deployment. [Vercel deployment CLI](https://vercel.com/docs/cli/deploy), [Vercel environment CLI](https://vercel.com/docs/cli/env).

Render uses the repository-root `render.yaml` Blueprint: commit and push the project to a Git provider, then in Render choose **New > Blueprint**, connect the repository, enter the `sync: false` backend values, and deploy. [Render Blueprint setup](https://render.com/docs/infrastructure-as-code). This workspace snapshot has no `.git` directory or hosting account connection, so it cannot push or deploy the project for you.
