# DocuVocabulary AI (`my_vocabulary_app`)

**GDPR-Compliant Document Extraction & LLM Structured Analysis API (`v0.3.1`)**

A backend API built with **FastAPI**, **Google Gemini**, and **MySQL**. Upload a PDF or image to extract and structure German vocabulary entries with an LLM, then persist and manage them in MySQL for web and mobile clients.

## Key Features

- **Multimodal Vocabulary Extraction (`POST /extract-words`)**: Parses PDF and image files (up to 15 MB) using Google Gemini with Pydantic structured outputs, supporting dynamic exclusion of known words via `avoid_words_list`.
- **GDPR-Compliant Processing**: Uploaded documents are read and processed strictly in memory without persisting raw user files on disk.
- **Composite Duplicate Prevention (`POST /words`)**: Batch-inserts vocabulary entries into MySQL while allowing polysemous words—skipping records only when both `word` and `meaning` already exist.
- **Vocabulary Management (`GET /words`, `DELETE /words`)**: Full CRUD support to retrieve saved vocabulary lists and delete specific entries.

## Project Structure

- `main.py`: FastAPI application entry point, CORS configuration, and API routes
- `ai_service.py`: AI service for parsing uploaded files (`application/pdf`, `image/jpeg`, `image/png`, `image/webp`)
- `schemas.py`: Pydantic schemas defining request/response models and structured LLM outputs (`VocabularyList`, `WordExtraction`)
- `database.py`: SQLAlchemy database engine, session dependency (`get_db`), and `WordRecord` model
- `requirements.txt`: Python dependency list
- `.env`: Local environment variables (ignored by Git via `.gitignore`)

## API Endpoints

| Method | Endpoint | Description | Parameters / Payload |
| :--- | :--- | :--- | :--- |
| `POST` | `/extract-words` | Extract 10 intermediate/advanced German words from a PDF or image | `multipart/form-data`: `file`, `avoid_words_list` (optional) |
| `POST` | `/words` | Batch insert extracted vocabulary into MySQL (skips duplicate `word` + `meaning` pairs) | JSON Body: `VocabularyList` |
| `GET` | `/words` | Retrieve all saved vocabulary entries from the database | None |
| `DELETE` | `/words` | Delete a specific vocabulary entry | Query Params: `word`, `meaning` |

## Prerequisites

- Python 3.9+
- MySQL server
- Google Gemini API key

## Quick Start

### 1. Create and activate a virtual environment

```bash
python3 -m venv venv
source venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key
DATABASE_URL=mysql+pymysql://username:password@127.0.0.1:3306/vocabulary_db
```

### 4. Run the development server

```bash
fastapi dev main.py
```

*(Alternatively, run `python main.py` to start via Uvicorn.)*

Once running, open the interactive API documentation in your browser:

- Swagger UI: http://127.0.0.1:8000/docs
