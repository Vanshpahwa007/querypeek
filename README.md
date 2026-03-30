# querypeek
<img width="1366" height="768" alt="image" src="https://github.com/user-attachments/assets/1f40b9d3-cf54-48b2-b50a-ff349c7f7816" />


> AI-powered PostgreSQL dashboard for data engineers and analysts.

![Python](https://img.shields.io/badge/Python-3.11+-blue?style=flat-square&logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688?style=flat-square&logo=fastapi)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15+-336791?style=flat-square&logo=postgresql)
![Gemini](https://img.shields.io/badge/Gemini_2.0_Flash-AI-purple?style=flat-square&logo=google)

---

## Features

| Feature | Details |
|---|---|
| **Live DB metrics** | Table count, row estimates, DB size, buffer cache hit ratio via `pg_stat` |
| **Table explorer** | Schema view, 50-row data preview, column statistics |
| **Column stats** | Null %, unique %, min/max/avg/median for numerics, top-5 values for categoricals |
| **ER diagram** | Auto-generated from FK constraints using Mermaid.js |
| **Query runner** | Safe SELECT-only runner, results capped at 500 rows |
| **CSV / JSON export** | Export any table or query result |
| **AI copilot** | Gemini 2.0 Flash with full schema context — writes queries, explains tables, suggests indexes |
| **AI recommendations** | Auto-fires on load — surfaces index suggestions, data quality warnings, optimisation tips |
| **REST API** | 9 fully documented async endpoints, auto-docs at `/docs` |

---

## Tech stack

```
Backend  : FastAPI (async) + uvicorn + psycopg (async, connection pool)
AI       : Google Gemini 2.0 Flash via google-generativeai
Frontend : Vanilla JS + Chart.js + Mermaid.js (zero JS framework)
DB       : PostgreSQL 14+ (pg_class, pg_stat, information_schema)
Deploy   : Railway / Render (Procfile included)
```

---

## Getting started

### 1. Clone
```bash
git clone https://github.com/YOUR_USERNAME/querypeek.git
cd querypeek
```

### 2. Create virtual environment
```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure environment
```bash
cp .env.example .env
```

Edit `.env`:
```env
DB_HOST=localhost
DB_PORT=5432
DB_USER=postgres
DB_PASSWORD=your_password
DB_NAME=your_database

GEMINI_API_KEY=your_key_from_aistudio.google.com
```

Get a free Gemini API key at [aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey).

### 5. Run
```bash
python run.py
```

Open `http://localhost:8000` in your browser.  
Auto-generated API docs at `http://localhost:8000/docs`.

---

## Project structure

```
querypeek/
├── app/
│   ├── __init__.py          # FastAPI app factory + lifespan
│   ├── db.py                # Async psycopg3 connection pool
│   ├── ai.py                # Gemini client
│   ├── routes/
│   │   ├── overview.py      # GET /api/overview
│   │   ├── schema.py        # schema, preview, column_stats, er_diagram
│   │   ├── query.py         # run_query, export (CSV/JSON)
│   │   └── ai.py            # /api/ai/ask, /api/ai/recommend
│   └── templates/
│       └── index.html       # Full dashboard UI
├── run.py                   # Dev entry point
├── Procfile                 # Railway / Render
├── requirements.txt
├── .env.example
└── .gitignore
```

---

## API reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/overview` | Table count, row totals, DB size, cache hit ratio |
| `GET` | `/api/schema/{table}` | Column definitions, types, keys |
| `GET` | `/api/preview/{table}` | First 50 rows |
| `GET` | `/api/column_stats/{table}` | Null %, unique %, min/max/avg/median, top values |
| `GET` | `/api/er_diagram` | Tables + FK relationships for ER rendering |
| `POST` | `/api/run_query` | Execute SELECT (capped at 500 rows) |
| `POST` | `/api/export` | Export query result as CSV or JSON |
| `POST` | `/api/ai/ask` | Ask Gemini with full schema context |
| `GET` | `/api/ai/recommend` | Auto-generated index + data quality recommendations |

Full interactive docs at `/docs` (FastAPI Swagger UI).

---

## Deploying to Railway

1. Push repo to GitHub
2. Go to [railway.app](https://railway.app) → New Project → Deploy from GitHub
3. Add a PostgreSQL plugin (Railway provisions it automatically)
4. Set environment variables in Railway dashboard:
   - `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` → from Railway's Postgres plugin
   - `GEMINI_API_KEY` → your Google AI Studio key
5. Railway auto-detects the `Procfile` and deploys

## Deploying to Render

1. Push repo to GitHub
2. Go to [render.com](https://render.com) → New Web Service → Connect GitHub repo
3. Set **Build command**: `pip install -r requirements.txt`
4. Set **Start command**: `uvicorn app:create_app --factory --host 0.0.0.0 --port $PORT`
5. Add environment variables (same as above)
6. Create a Render PostgreSQL database and link the connection string

---

## Requirements

- Python 3.11+
- PostgreSQL 14+
- Google AI Studio API key (free tier works)
