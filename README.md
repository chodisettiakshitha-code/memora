# MEMORA AI — Intelligent Knowledge Decay Prediction & Adaptive Learning System

> **"Don't just measure what students learn. Measure what they remember and predict what they may forget."**

MEMORA AI is a full-stack AI/ML-powered educational platform that extracts structured topics from student study materials, confirms only what the student actually studied, runs material-grounded baseline and adaptive assessments, predicts knowledge decay using cognitive forgetting curves + Bayesian Knowledge Tracing + Scikit-learn regression models, and builds personalized adaptive revision schedules.

---

## Architecture Overview

```text
c:\memora ai\
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI entry point, CORS, lifespan DB init
│   │   ├── config.py                # Pydantic settings & environment variables
│   │   ├── database.py              # SQLAlchemy 2.x engine (PostgreSQL / SQLite)
│   │   ├── models.py                # 14 relational tables
│   │   ├── schemas.py               # Request/response validation schemas
│   │   ├── auth.py                  # PBKDF2-SHA256 hashing & JWT session management
│   │   ├── routers/                 # REST endpoints for all 12 platform modules
│   │   │   ├── auth_router.py
│   │   │   ├── onboarding_router.py
│   │   │   ├── materials_router.py
│   │   │   ├── topics_router.py
│   │   │   ├── assessments_router.py
│   │   │   ├── analytics_router.py
│   │   │   ├── revisions_router.py
│   │   │   ├── assistant_router.py
│   │   │   └── dashboard_router.py
│   │   └── services/
│   │       ├── document_processor.py # PyMuPDF, python-pptx, python-docx, TXT extraction
│   │       ├── question_generator.py # Grounded MCQ, T/F, Short Answer, Conceptual, Coding
│   │       ├── prediction_engine.py  # Ebbinghaus + BKT + Scikit-learn GBR/RF ensemble
│   │       ├── revision_planner.py   # Dynamic priority & spaced interval scheduler
│   │       ├── ai_assistant.py       # Document-grounded RAG assistant (TF-IDF + optional LLM)
│   │       └── demo_seed.py          # Isolated Demo Mode account (never mixed into real accounts)
│   ├── tests/
│   │   └── test_memora_e2e.py       # End-to-end API, ML, and document-extraction tests
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/client.ts            # Authenticated fetch wrapper
│   │   ├── context/AuthContext.tsx  # Session & Light/Dark theme state
│   │   ├── components/              # Layout (Sidebar, Topbar, Notifications), UI badges
│   │   └── pages/                   # All 12 application views
│   └── package.json
└── docker-compose.yml               # Optional PostgreSQL 16 service
```

---

## Core Intelligence & Scientific Transparency

1. **Document Processing Pipeline (`document_processor.py`)**
   - Parses **PDF** (`PyMuPDF`), **PPT/PPTX** (`python-pptx`), **DOCX** (`python-docx`), **TXT**, and raw **Study Notes**.
   - Extracts chapters, headings, topics, subtopics, and verbatim excerpts.
   - **Never assumes full-document completion**: only topics explicitly checked and date-confirmed by the student enter their learning history.

2. **Knowledge Decay Prediction Engine (`prediction_engine.py`)**
   - **Forgetting-Curve Baseline**: $R(t) = \text{anchor} \cdot \exp(-t / S)$ where memory stability $S$ grows with spaced revisions and recall quality.
   - **Bayesian Knowledge Tracing (BKT)**: Updates concept mastery probability $P(L_n)$ across sequential assessment observations.
   - **Scikit-learn Adaptive Ensemble**: Combines `GradientBoostingRegressor` and `RandomForestRegressor` (with `StandardScaler`) trained on the student's historical retention and assessment features (initial score, latest score, days since learning, days since last revision, revision frequency, difficulty, response time, BKT mastery).
   - **Honest Cold-Start & Uncertainty**: New unassessed topics explicitly display `"Collecting learning data"` instead of simulated percentages. Calibrated topics report both `estimated_retention` and `predicted_future_score` separately alongside `confidence` and `±uncertainty`.

3. **Material-Grounded Assessment & AI Assistant**
   - Generates MCQ, True/False, Short Answer, Conceptual, and Coding questions strictly from the topic's study material, rotating sentence anchors and stems to avoid repeating identical questions.
   - If `OPENAI_API_KEY` or `GEMINI_API_KEY` is provided, uses the external LLM for richer synthesis; otherwise uses a transparent local NLP grounded retrieval engine without pretending an external LLM ran.

---

## Database Schema

All models are defined in `backend/app/models.py` and auto-created via SQLAlchemy on startup:

- `users` — Account credentials, onboarding profile, theme preference, `is_demo` flag
- `password_reset_tokens` — Time-limited password reset tokens
- `subjects` — Student-configured subjects and color tags
- `study_materials` — Uploaded documents, raw extracted text, processing status, extracted structure JSON
- `topics` — Confirmed studied topics, learning date, initial/latest score, retention estimate, uncertainty, BKT mastery, forgetting rate
- `subtopics` — Topic breakdown items with completion status
- `learning_sessions` — Logged initial study, revision, and practice sessions
- `assessments` — Baseline, adaptive follow-up, revision check, and practice quiz sessions
- `questions` — Grounded question bank per assessment with `source_reference` and `variation_seed`
- `student_answers` — Per-question responses, correctness, partial credit, feedback, and `response_time_sec`
- `retention_records` — Time-series retention snapshots and model metadata
- `revision_schedules` — Adaptive recommendations (`due`, `upcoming`, `completed`), priority score, reason, warm-up questions
- `ai_recommendations` — Decay alerts and revision notifications
- `chat_messages` — AI Learning Assistant history with source citations

---

## Environment Variables

Copy `backend/.env.example` to `backend/.env` and customize as needed:

| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | dev secret | JWT signing key (set a strong random string in production) |
| `DATABASE_URL` | `sqlite:///./memora_ai.db` | Set `postgresql+psycopg2://memora:memora_password@localhost:5432/memora_ai` for PostgreSQL |
| `OPENAI_API_KEY` | *(empty)* | Optional OpenAI key for LLM question generation & chat |
| `OPENAI_MODEL` | `gpt-4o-mini` | OpenAI model ID |
| `GEMINI_API_KEY` | *(empty)* | Optional Gemini API key |
| `GEMINI_MODEL` | `gemini-2.0-flash` | Gemini model ID |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Allowed frontend origins |

---

## Running the Complete Application

### 1. Optional PostgreSQL Database
If you want to run with PostgreSQL instead of local SQLite:
```powershell
docker compose up -d
# Also install psycopg2-binary inside backend\.venv:
# backend\.venv\Scripts\pip.exe install psycopg2-binary
```

### 2. Backend (FastAPI + ML Engine)
```powershell
cd "c:\memora ai\backend"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
API docs available at `http://127.0.0.1:8000/docs`.

### 3. Frontend (React + TypeScript + Vite)
In a second terminal:
```powershell
cd "c:\memora ai\frontend"
npm run dev
```
Open `http://127.0.0.1:5173` in your browser.

### 4. Run Automated End-to-End Tests
```powershell
cd "c:\memora ai\backend"
.\.venv\Scripts\pytest.exe -v tests/test_memora_e2e.py
```
