# DocuVocabulary AI (`my_vocabulary_app`)

**GDPR-Compliant Multi-User Document Extraction & LLM Structured Analysis API (`v0.4.0`)**

A backend API built with **FastAPI**, **Google Gemini**, **SQLAlchemy**, and **MySQL**. Upload a PDF or image to extract and structure intermediate-to-advanced vocabulary entries (supporting German & English) with an LLM, and manage personalized, multi-tenant vocabulary lists secured with JWT authentication.

## Key Features

- **Multimodal & Multilingual Vocabulary Extraction (`POST /extract-words/{learn_language}`)**: Parses PDF and image files (up to 15 MB) using Google Gemini with Pydantic structured outputs. Dynamically localizes word definitions and example translations into **9 target languages** (Traditional/Simplified Chinese, English, German, Spanish, Korean, Turkish, Arabic, and Persian) based on `ui_language`.
- **JWT Authentication & Tiered Rate Limiting**: Secures user accounts using Argon2 password hashing (`pwdlib`) and stateless Bearer JWT tokens (`PyJWT`). Supports a freemium model allowing **5 AI extractions/day per IP for guests** and **unlimited access for authenticated users**.
- **Multi-Tenant Data Isolation**: Scopes all vocabulary CRUD operations strictly to the authenticated `user_id` via foreign key relationships, preventing unauthorized cross-user access.
- **GDPR-Compliant Processing**: Uploaded documents are read and processed strictly in memory without persisting raw user files on disk.
- **Composite Duplicate Prevention (`POST /words`)**: Batch-inserts vocabulary entries into MySQL while allowing polysemous words—skipping records only when `(user_id, language, word, meaning)` already exists.


## Project Structure

- `main.py`: FastAPI application entry point, CORS configuration, and API routes
- `auth.py`: Password hashing (Argon2), JWT token generation/verification, and IP-based guest rate limiting
- `ai_service.py`: AI service for parsing uploaded files (`application/pdf`, `image/jpeg`, `image/png`, `image/webp`)
- `schemas.py`: Pydantic schemas defining request/response validation models and structured LLM outputs
- `database.py`: SQLAlchemy database engine, session dependency (`get_db`), `User`, and `WordRecord` models
- `tests/test_main.py`: Automated test suite covering validation, authentication, rate limiting, and data isolation
- `requirements.txt`: Python dependency list
- `.env`: Local environment variables (ignored by Git via `.gitignore`)

## API Endpoints

| Method | Endpoint | Auth Required | Description | Parameters / Payload |
| :--- | :--- | :---: | :--- | :--- |
| `POST` | `/register` | No | Register a new user account | JSON Body: `UserCreate` (`user_name`, `password`) |
| `POST` | `/login` | No | Authenticate user and issue a Bearer JWT token | JSON Body: `UserLogin` (`user_name`, `password`) |
| `POST` | `/extract-words/{learn_language}` | Optional (5/day limit if guest) | Extract 10 intermediate/advanced words from a PDF or image | Path: `learn_language`, Form: `file`, `avoid_words_list` |
| `POST` | `/words` | **Yes (Bearer)** | Batch insert extracted vocabulary into personal MySQL list | JSON Body: `VocabularyList` |
| `GET` | `/words/{learn_language}` | **Yes (Bearer)** | Retrieve authenticated user's saved vocabulary for a language | Path: `learn_language` |
| `DELETE` | `/words` | **Yes (Bearer)** | Delete a specific word from authenticated user's list | Query Params: `word`, `meaning`, `learn_language` |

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
JWT_SECRET_KEY=your_random_secret_key
```

### 4. Run the development server

```bash
python main.py
```

Once running, open the interactive API documentation in your browser:

- Swagger UI: http://127.0.0.1:8000/docs

## 🧪 Automated Testing & Security Verification

To ensure API reliability, strict input validation, and multi-tenant data isolation, this project includes an automated test suite built with `pytest` and FastAPI `TestClient` (using an isolated in-memory SQLite database and mocked LLM responses).

### Test Coverage Matrix

| Category | Test Scenario | Expected Status | Security / Engineering Goal |
| :--- | :--- | :---: | :--- |
| **Input Validation** | Password < 6 chars / Duplicate username / Invalid file type or > 15MB | `422` / `400` / `413` | Enforce schema constraints, file safety & DB uniqueness |
| **Authentication** | Wrong password / Missing or tampered JWT token | `401` / `403` | Prevent unauthorized access to protected routes |
| **Rate Limiting** | Guest exceeds 5 AI extractions/day vs. Authenticated user | `429` -> `200` | Control Gemini API costs while preserving guest trial UX |
| **Data Isolation** | User B attempts to read or delete User A's vocabulary | `200` (Empty) / `404` | Prevent IDOR (Insecure Direct Object Reference) vulnerabilities |

### Running Tests Locally

```bash
python -m pytest -v --disable-warnings
```

![Pytest Execution Result](./docs/pytest_result.png)
