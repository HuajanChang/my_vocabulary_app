import os

from dotenv import load_dotenv
load_dotenv()  # Must be placed at the very top, after importing load_dotenv

import uvicorn
from typing import Optional
import time
from collections import defaultdict
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile, status, Form, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, tuple_ 
from sqlalchemy.orm import Session

from ai_service import analyze_file_with_ai
from database import Base, WordRecord, engine, get_db
from schemas import VocabularyList, WordExtraction, LanguageOption


Base.metadata.create_all(bind=engine)
# Initialize FastAPI application instance
app = FastAPI(
    title="DocuVocabulary AI",
    description="GDPR-Compliant Document Extraction & LLM Structured Analysis API",
    version="0.3.1"
)

origins = [
    "https://huajanchang.github.io",
    "http://127.0.0.1:5500",  # Convenient for local testing with VS Code Live Server
    "http://localhost:5500",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,  # Allow all origins during development; restrict to frontend URL in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

ALLOWED_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/webp",
}


APP_SECRET = os.getenv("APP_SECRET")
# Guest rate limiting settings: max 5 requests per IP within 24 hours (86400 seconds)
GUEST_RATE_LIMIT = 5
RATE_LIMIT_WINDOW = 86400  # Seconds (86400 = 1 day, 3600 = 1 hour)

# Store request timestamps per IP: { "1.2.3.4": [1700000001.0, 1700000050.0] }
guest_request_logs: dict[str, list[float]] = defaultdict(list)

def get_client_ip(request: Request) -> str:
    """Retrieve the real client IP (compatible with Reverse Proxy / Render / Railway / Nginx)"""
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.client.host if request.client else "unknown"

def verify_secret_or_rate_limit(
    request: Request,
    x_app_secret: Optional[str] = Header(default=None, description="Optional password for unlimited access")
):

    secret = x_app_secret.strip() if x_app_secret else None

    # 1. If a valid secret is provided -> grant immediate, unlimited access
    if APP_SECRET and secret == APP_SECRET:
        return

    # 2. If a secret is provided but incorrect -> return 401 to avoid misleading the user
    if secret is not None and secret != APP_SECRET:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid x_app_secret."
        )

    # 3. No secret provided (guest mode) -> check IP request count
    client_ip = get_client_ip(request)
    now = time.time()

    # Filter out expired timestamps outside the time window (e.g., older than 24 hours)
    recent_requests = [
        ts for ts in guest_request_logs[client_ip]
        if now - ts < RATE_LIMIT_WINDOW
    ]
    guest_request_logs[client_ip] = recent_requests

    # Check if the rate limit has been reached
    if len(recent_requests) >= GUEST_RATE_LIMIT:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Guest limit reached ({GUEST_RATE_LIMIT} requests per 24h). Please provide x_app_secret for unlimited access."
        )

    # Record current request timestamp
    guest_request_logs[client_ip].append(now)

def verify_secret(x_app_secret: str = Header(..., description="Enter the password")):
  if not APP_SECRET or x_app_secret != APP_SECRET:
    raise HTTPException(status_code=401, detail="Access denied")

@app.post("/extract-words/{learn_language}", response_model=VocabularyList)
async def extract_words(
    learn_language: LanguageOption,
    _: None = Depends(verify_secret_or_rate_limit),
    file: UploadFile = File(...), 
    avoid_words_list: list[str] = Form(default=[])  # Use Form with a default empty list
):
    print("learn_language ")
    print(learn_language.value)

    # 1. Check if the file type is a supported PDF or image
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format ({file.content_type}). Please upload a PDF or an image (JPG, PNG, WebP)."
        )
    MAX_FILE_SIZE = 15 * 1024 * 1024  # 15 MB

    file_bytes = await file.read()
    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,  # Payload Too Large
            detail="File size exceeds the 15MB limit."
        )

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="GEMINI_API_KEY environment variable is not set.")

    avoid_instruction = f", as well as the following words: {', '.join(avoid_words_list)}" if avoid_words_list else ""
    
    prompt = f"""
        Extract 10 intermediate-to-advanced {learn_language.ai_name} vocabulary words from the provided content{learn_language.extra_rule} 
        (exclude overly basic vocabulary{avoid_instruction}). 
        For each word, provide its part of speech, Traditional Chinese translation, and an example sentence with its Traditional Chinese translation.
    """

    print("prompt ")
    print(prompt)

    # 4. Call the function in ai_service.py and pass VocabularyList as the output schema
    try:
        result = analyze_file_with_ai(
            file_bytes=file_bytes,
            prompt=prompt,
            mime_type=file.content_type,
            response_schema=VocabularyList,
        )
        return result

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI analysis failed: {str(e)}")


# ==========================================
# 3. Function to insert Pydantic objects into MySQL
# ==========================================
@app.post("/words", response_model=VocabularyList, status_code=status.HTTP_201_CREATED)
def create_new_words(
    input_data: VocabularyList,
    db_session: Session = Depends(get_db),
    _: None = Depends(verify_secret),
):
    try:
        vocabularylist = input_data.vocabularylist

        if not vocabularylist:
            return {"vocabularylist": []}

        # Extract all word tuples from the incoming batch
        incoming_words = [(item.language, item.word, item.meaning) for item in vocabularylist]


        # Query existing words in the database in a single batch (to avoid N+1 queries)
        query_exist = select(WordRecord.language, WordRecord.word, WordRecord.meaning).where(
            tuple_(WordRecord.language, WordRecord.word, WordRecord.meaning).in_(incoming_words)
            )
        existing_words = set(db_session.execute(query_exist).all())


        # Filter out existing words and convert new words into WordRecord objects
        new_records = []
        seen_pairs = set(existing_words)

        for item in vocabularylist:
            pair = (item.language, item.word, item.meaning)
            if pair not in seen_pairs:
                new_records.append(WordRecord(**item.model_dump()))
                seen_pairs.add(pair) 

        if new_records:
            db_session.add_all(new_records)  # Add multiple records at once
            db_session.commit()              # Commit changes to the database
            print(f"✅ Successfully inserted {len(new_records)} new words in batch!")
        else:
            print("⚠️ All words in this batch already exist in the database. Nothing to insert.")
            #return {}

        if existing_words:
                skipped_str = ", ".join([f"[{lang}]{w} ({m})" for lang, w, m in existing_words])
                print(f"ℹ️ Skipped duplicate words: {skipped_str}")


    except Exception as e:
        db_session.rollback()
        print(f"❌ Batch insert failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database write failed: {str(e)}",
        )

    return {"vocabularylist": new_records}

@app.get("/words/{learn_language}", response_model=VocabularyList)                  
def get_all_words(learn_language: LanguageOption,
                  db_session: Session = Depends(get_db),
                  _: None = Depends(verify_secret)):
    query = select(WordRecord).where(WordRecord.language == learn_language.value)
    words = db_session.execute(query).scalars().all()
    return {"vocabularylist": words} 

@app.delete('/words', response_model=WordExtraction)
def delete_word(word :str, meaning:str, learn_language: LanguageOption, db_session: Session = Depends(get_db), _: None = Depends(verify_secret)):
    query_exist = select(WordRecord).where(
        (WordRecord.word == word) & (WordRecord.meaning == meaning) & (WordRecord.language == learn_language.value)
        )
    exist_word = db_session.execute(query_exist).scalars().first()

    if not exist_word:

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Word '{word}' with meaning '{meaning}' not found."
        )
    else:
        try:
            db_session.delete(exist_word)
            db_session.commit() 
        except Exception as e:
            db_session.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to delete word: {str(e)}"
            )

    return exist_word

if __name__ == "__main__":
    # "main:app" follows the format "filename:fastapi_instance_name"
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
