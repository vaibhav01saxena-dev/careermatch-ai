# CareerMatch AI — Testing & Verification Guide

## 1. Backend Automated Tests (`pytest`)

From `CareerMatch-AI/`:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

> **Windows Application Control note:** If `sqlalchemy.util._collections_cy` is blocked by Windows Application Control, install SQLAlchemy in pure-Python mode using its official build flag:
> ```powershell
> $env:DISABLE_SQLALCHEMY_CEXT = "1"
> .\.venv\Scripts\python.exe -m pip install --no-binary sqlalchemy --force-reinstall sqlalchemy
> ```

- Uses isolated temporary SQLite databases under `pytest`'s `tmp_path` (`CAREERMATCH_DATABASE_URL` is never mutated on the user database).
- Covers PDF ingestion, NLP skill extraction, TF-IDF & ONNX `all-MiniLM-L6-v2` semantic matching, TF-IDF lexical fallback, skill gap analysis, resume improvement scoring, bullet rewrites, Alembic migrations, and cascading deletes.

## 2. Database Migrations (`Alembic`)

From `CareerMatch-AI/`:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

## 3. Frontend TypeScript & Production Build

From `CareerMatch-AI/frontend/`:

```powershell
npm.cmd run build
```

## 4. Playwright End-to-End Tests

Start the FastAPI backend (`127.0.0.1:8000`) and Vite frontend (`localhost:5173`), ideally pointing `CAREERMATCH_DATABASE_URL` to an isolated test SQLite file:

```powershell
# Terminal 1 (Backend with isolated E2E DB)
$env:CAREERMATCH_DATABASE_URL = "sqlite:///D:/NEW PROJECT 101/CareerMatch-AI/data/db/e2e_test.db"
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000

# Terminal 2 (Frontend)
cd frontend
npm.cmd run dev

# Terminal 3 (Playwright E2E)
cd frontend
npm.cmd run test:e2e
```
