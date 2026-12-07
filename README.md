# CareGuide Rural AI

CareGuide Rural AI helps people in rural Bangladesh access healthcare information, find facilities, and understand prescriptions in Bangla. It supports, but does not replace, professional medical care.

## Key Features

- **AI Healthcare Assistant:** Answers health questions using approved sources and searches facility records.
- **RAG knowledge base:** Admins manage PDF sources, which are indexed for retrieval and cited in responses when relevant.
- **Healthcare facility and service search:** Find facilities by location or service and view facility details.
- **Emergency contacts:** View verified facility-associated emergency contacts.
- **Prescription explanation:** Upload JPG, JPEG, or PNG images for OCR and Bangla explanations. Saving to history requires consent; images are processed in memory.
- **Voice interaction:** Transcribe spoken questions and play assistant responses aloud.
- **Conversation history:** Authenticated users can view, continue, and delete saved conversations.
- **Reports:** Users report incorrect health information or outdated facility details. Admins review reports and update their status.
- **Admin panel:** Manage knowledge sources, facilities, emergency contacts, and reports.
- **Authentication:** Bearer-token login protects user and admin routes with role checks.

## Technology Stack

| Area | Technologies used |
| --- | --- |
| Frontend | React 19, Vite 8, React Router 7, Tailwind CSS 4, Axios, Lucide React |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy, Alembic, Psycopg 3 |
| Database | PostgreSQL (configured for Neon with TLS), pgvector |
| Authentication | PyJWT bearer tokens, `pwdlib` with Argon2 password hashing |
| Generative AI | Google Gemini API: `gemini-3.5-flash-lite` for chat, prescription image classification/OCR, and prescription explanations |
| Voice | Google GenAI SDK with `gemini-3.5-transcribe` and `gemini-3.8-flash-tts`; `imageio-ffmpeg` converts browser audio to WAV |
| Embeddings and retrieval | Sentence Transformers / Hugging Face `BAAI/bge-m3` embeddings (1024 dimensions), SQLAlchemy pgvector cosine-distance search |
| Document and image processing | `pypdf`, LangChain text splitters, Pillow, Python `requests`, `python-multipart` |

Model names match the backend configuration. Gemini features require a Google Gemini API key.

## System Architecture

1. The React app calls FastAPI through Axios and sends the signed-in user's access token.
2. FastAPI validates requests, checks access, and uses SQLAlchemy to manage data.
3. PostgreSQL stores app data; Neon connections use SSL, and pgvector stores and searches document embeddings.
4. For knowledge questions, BGE-M3 retrieves relevant approved text for Gemini. Responses can include source references; facility answers use facility records.
5. The backend processes PDF text into embedded chunks, sends validated prescription images to Gemini for OCR and explanation, and uses Gemini for voice transcription and speech output.

## Project Structure

```text
.
├── backend/
│   ├── main.py                     # FastAPI application and router registration
│   ├── routes/                     # Authentication, assistant, facility, report, prescription, and admin APIs
│   ├── models.py                   # SQLAlchemy database models
│   ├── schemas.py                  # Pydantic request and response schemas
│   ├── database.py                 # PostgreSQL engine and SQLAlchemy sessions
│   ├── migrations/                 # Alembic environment and versioned schema changes
│   ├── ai_service.py               # Gemini healthcare response generation
│   ├── retrieval_service.py        # Approved-source retrieval and query expansion
│   ├── embedding_service.py        # BGE-M3 embedding generation
│   ├── document_service.py         # PDF extraction, chunking, and knowledge ingestion
│   ├── prescription_service.py     # Prescription image validation, OCR, and explanation
│   ├── voice_service.py            # Voice transcription and speech generation
│   ├── facility_search_service.py  # Facility and service search
│   ├── import_dghs.py              # Optional importer for the included DGHS facility CSV
│   ├── dghs_facilities_utf8.csv    # Facility registry data used by the importer
│   ├── requirements.txt            # Python dependencies
│   └── .env.example                # Backend environment template
├── frontend/
│   ├── src/App.jsx                 # React routes
│   ├── src/pages/                  # Public, user, and admin pages
│   ├── src/components/             # Shared layout and route-guard components
│   ├── src/context/AuthContext.jsx # Authentication state and actions
│   ├── src/services/api.js         # Shared Axios instance and token handling
│   ├── package.json                # Frontend scripts and dependencies
│   └── vite.config.js              # Vite, React, and Tailwind configuration
├── docs/                           # Project specification documents
└── README.md
```

## Prerequisites

- Python 3.10 or later
- Node.js and npm compatible with the Vite version in `frontend/package.json`
- A PostgreSQL database; the configured deployment uses Neon PostgreSQL
- The PostgreSQL `vector` extension available and enabled in the database
- A Google Gemini API key

## Installation and Setup

### 1. Configure the database

Create a PostgreSQL database or Neon project and enable the `vector` extension if needed:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

### 2. Install backend dependencies and configure the environment

Run backend commands from the `backend/` directory:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set your database connection and Gemini API key in `backend/.env`. `GEMINI_API_KEY` is required but missing from `.env.example`; add it locally. Do not commit `.env` or share its contents.

### 3. Initialize database tables and apply migrations

On a new database, `backend/main.py` creates base tables when imported. Alembic manages conversation history, prescription history, and report context. Start the backend once, then stop it with `Ctrl+C`:

```powershell
uvicorn main:app --reload
```

From the same `backend/` directory, apply the versioned migrations:

```powershell
alembic upgrade head
```

For an existing database, run `alembic upgrade head` before starting the app. Migrations are in `backend/migrations/versions/`.

### 4. Install frontend dependencies

In another terminal:

```powershell
cd frontend
npm ci
```

The API client defaults to `http://127.0.0.1:8000`. Set `VITE_API_BASE_URL` in `frontend/.env.local` to use another backend URL.

## Environment Variables

`python-dotenv` loads backend variables from `backend/.env`.

| Variable | Required | Description |
| --- | --- | --- |
| `DATABASE_URL` | Yes | PostgreSQL connection URL. The backend uses the Psycopg driver and requires SSL (`sslmode=require`). |
| `GEMINI_API_KEY` | Yes | Google Gemini API key used by chat, prescription processing, and voice services. Required by source code but absent from the current `.env.example`. |
| `SECRET_KEY` | Yes | Secret used to sign access tokens. Use a private, high-entropy value. |
| `ALGORITHM` | No | JWT signing algorithm; defaults to `HS256`. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | Access token lifetime in minutes; defaults to `60`. |

Replace the placeholders with your local values; they are not credentials:

```dotenv
DATABASE_URL=postgresql://<user>:<password>@<host>/<database>?sslmode=require
GEMINI_API_KEY=<your-gemini-api-key>
SECRET_KEY=<your-private-random-secret>
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
```

Optional frontend setting:

| Variable | Description |
| --- | --- |
| `VITE_API_BASE_URL` | Backend base URL for the shared Axios client. Defaults to `http://127.0.0.1:8000`. |

## Database Setup

- `backend/database.py` reads `DATABASE_URL`, uses the Psycopg 3 SQLAlchemy driver, and requires SSL.
- `backend/main.py` creates the base schema, excluding migration-managed `conversations`, `conversation_messages`, and `prescription_explanation_history` tables.
- `backend/migrations/env.py` reads `DATABASE_URL`; Alembic manages conversation history, prescription history, and optional report context fields.
- Apply all current migrations from `backend/` with:

  ```powershell
  alembic upgrade head
  ```

Enable the `vector` extension before schema initialization; knowledge documents use pgvector.

## Running the Application

From `backend/`, start the backend:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn main:app --reload
```

In another terminal, start the frontend:

```powershell
cd frontend
npm run dev
```

Defaults: frontend `http://localhost:5173`; backend `http://127.0.0.1:8000`. Backend CORS allows localhost and `127.0.0.1` on ports 5173 and 5174.

To import facilities from the included DGHS CSV, run this from `backend/` after database initialization:

```powershell
python import_dghs.py
```

This imports facility records only, not services or emergency contacts.

## API Documentation

With the backend running, open Swagger UI:

- `http://127.0.0.1:8000/docs`

ReDoc: `http://127.0.0.1:8000/redoc`. OpenAPI schema: `http://127.0.0.1:8000/openapi.json`.

## Team Contributions

CareGuide Rural AI was developed collaboratively. Individual feature responsibilities are not assigned in this repository.
