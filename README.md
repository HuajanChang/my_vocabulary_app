# DocuVocabulary AI (`my_vocabulary_app`)

A backend API built with **FastAPI**, **Google Gemini**, and **MySQL**. Upload a PDF or image to extract and structure vocabulary entries with an LLM, then persist them in MySQL for web and mobile clients.

## Project Structure

- `main.py`: FastAPI application entry point and routes (including `POST /extract-words`)
- `ai_service.py`: AI service for parsing uploaded files (`application/pdf`, `image/jpeg`, `image/png`, `image/webp`)
- `schemas.py`: Pydantic schemas defining structured outputs (including `VocabularyList`)
- `database.py`: SQLAlchemy database engine, session dependency (`get_db`), and `WordRecord` model
- `requirements.txt`: Python dependency list
- `.env`: Local environment variables (ignored by Git via `.gitignore`)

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

Once running, open the interactive API documentation in your browser:

- Swagger UI: http://127.0.0.1:8000/docs
