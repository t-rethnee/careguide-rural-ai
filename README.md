# CareGuide Rural AI

CareGuide Rural AI provides healthcare information and facility search for rural Bangladesh, with Bangla prescription explanations. It supports, but does not replace, professional care.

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

- React calls FastAPI through Axios and sends the signed-in user's access token.
- FastAPI handles authentication and application logic; SQLAlchemy connects to PostgreSQL.
- BGE-M3 and pgvector retrieve knowledge-base content for Gemini responses.
- Gemini also processes prescription images and voice input/output.

## Project Structure

```text
.
|-- backend/
|   |-- main.py                 # FastAPI app and router registration
|   |-- routes/                 # API routes
|   |-- models.py, schemas.py   # Database models and API schemas
|   |-- database.py             # Database connection
|   |-- migrations/             # Alembic migrations
|   |-- *_service.py            # AI, retrieval, document, prescription, voice, and facility services
|   |-- requirements.txt
|   `-- .env.example
|-- frontend/
|   |-- src/                    # React app, pages, components, and services
|   |-- package.json
|   `-- vite.config.js
|-- docs/
`-- README.md
```

## Prerequisites

- Python 3.10 or later
- Node.js and npm compatible with the Vite version in `frontend/package.json`
- A PostgreSQL database; the configured deployment uses Neon PostgreSQL
- The PostgreSQL `vector` extension available and enabled in the database
- A Google Gemini API key

## Environment Variables

Set these required variables in `backend/.env`:

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | PostgreSQL connection URL with `sslmode=require`. |
| `GEMINI_API_KEY` | Google Gemini API access. |
| `SECRET_KEY` | Signs authentication tokens. |

```

## Running the Application

Start the backend in one terminal:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn main:app --reload
```

Start the frontend in another terminal:

```powershell
cd frontend
npm run dev
```

