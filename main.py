import os

from dotenv import load_dotenv
load_dotenv()  # Must be placed at the very top, after importing load_dotenv

import uvicorn
from typing import Optional
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile, status, Form
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, tuple_ 
from sqlalchemy.orm import Session

from ai_service import analyze_file_with_ai
from database import Base, WordRecord, engine, get_db, User
from schemas import VocabularyList, WordExtraction, LanguageOption, UiLanguageOption, UserCreate, UserLogin, TokenResponse
from auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user_id,       # Mandatory login dependency
    check_extract_permission   # Optional login + 5 requests/day limit for guests
)

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="DocuVocabulary AI",
    description="GDPR-Compliant Document Extraction & LLM Structured Analysis API",
    version="0.4.0"
)

raw_origins = os.getenv("ALLOWED_ORIGINS", "http://127.0.0.1:5500,http://localhost:5500")
origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]


app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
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

# ==========================================
# 1. AI Image/PDF Word Extraction (5/day for guests, unlimited for logged-in users)
# ==========================================
@app.post("/extract-words/{learn_language}", response_model=VocabularyList)
async def extract_words(
    learn_language: LanguageOption,
    ui_language: UiLanguageOption= Form(default=UiLanguageOption.zh_Hant),
    file: UploadFile = File(...), 
    avoid_words_list: list[str] = Form(default=[]),

    # Permission check: returns user_id if logged in, or enforces IP daily limit (5) for guests
    user_id: Optional[int] = Depends(check_extract_permission)
):
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format ({file.content_type}). Please upload a PDF or an image (JPG, PNG, WebP)."
        )
    MAX_FILE_SIZE = 15 * 1024 * 1024  # 15 MB

    file_bytes = await file.read()
    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size exceeds the 15MB limit."
        )

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="GEMINI_API_KEY environment variable is not set.")

    avoid_instruction = f", as well as the following words: {', '.join(avoid_words_list)}" if avoid_words_list else ""
    target_lang = ui_language.target_lang_name

    prompt = f"""
        Extract 10 intermediate-to-advanced {learn_language.ai_name} vocabulary words from the provided content{learn_language.extra_rule} 
        (exclude overly basic vocabulary{avoid_instruction}). 
        For each word, provide its part of speech, {target_lang} translation, and an example sentence with its {target_lang} translation.
    """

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
# 2. Batch Save Words to Personal Vocabulary (Login Required)
# ==========================================
@app.post("/words", response_model=VocabularyList, status_code=status.HTTP_201_CREATED)
def create_new_words(
    input_data: VocabularyList,
    db_session: Session = Depends(get_db),
    # Extract authenticated user_id from JWT token
    user_id: int = Depends(get_current_user_id),
):
    try:
        vocabularylist = input_data.vocabularylist

        if not vocabularylist:
            return {"vocabularylist": []}

        incoming_words = [(item.language, item.word, item.meaning) for item in vocabularylist]

        # Check for duplicates scoped strictly to the current user_id
        query_exist = select(WordRecord.language, WordRecord.word, WordRecord.meaning).where(
            WordRecord.user_id == user_id,
            tuple_(WordRecord.language, WordRecord.word, WordRecord.meaning).in_(incoming_words)
        )
        existing_words = set(db_session.execute(query_exist).all())

        new_records = []
        seen_pairs = set(existing_words)

        for item in vocabularylist:
            pair = (item.language, item.word, item.meaning)
            if pair not in seen_pairs:
                # Attach user_id when creating new word records
                new_records.append(WordRecord(**item.model_dump(), user_id=user_id))
                seen_pairs.add(pair) 

        if new_records:
            db_session.add_all(new_records)
            db_session.commit()
            print(f"✅ User {user_id} inserted {len(new_records)} new words!")
        else:
            print("⚠️ All words in this batch already exist for this user.")

    except Exception as e:
        db_session.rollback()
        print(f"❌ Batch insert failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database write failed: {str(e)}",
        )

    return {"vocabularylist": new_records}


# ==========================================
# 3. Fetch Personal Vocabulary List (Login Required)
# ==========================================
@app.get("/words/{learn_language}", response_model=VocabularyList)                  
def get_all_words(
    learn_language: LanguageOption,
    db_session: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id)
):
    # Retrieve only words belonging to the current user_id
    query = select(WordRecord).where(
        WordRecord.user_id == user_id,
        WordRecord.language == learn_language.value
    )
    words = db_session.execute(query).scalars().all()
    return {"vocabularylist": words} 


# ==========================================
# 4. Delete Word from Personal Vocabulary (Login Required)
# ==========================================
@app.delete('/words', response_model=WordExtraction)
def delete_word(
    word: str,
    meaning: str,
    learn_language: LanguageOption,
    db_session: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id)
):
    query_exist = select(WordRecord).where(
        WordRecord.user_id == user_id,  # Ensure users can only delete their own words
        WordRecord.word == word,
        WordRecord.meaning == meaning,
        WordRecord.language == learn_language.value
    )
    exist_word = db_session.execute(query_exist).scalars().first()

    if not exist_word:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Word '{word}' with meaning '{meaning}' not found."
        )
    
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


# ==========================================
# 5. User Registration & Login
# ==========================================
@app.post("/register", status_code=status.HTTP_201_CREATED)
def create_user(user_data: UserCreate, db_session: Session = Depends(get_db)):
    existing_user = db_session.execute(
        select(User).where(User.user_name == user_data.user_name)
    ).scalar_one_or_none()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username is already registered."
        )

    hashed_pw = hash_password(user_data.password)

    new_user = User(
        user_name=user_data.user_name,
        hashed_password=hashed_pw
    )

    db_session.add(new_user)
    db_session.commit()
    db_session.refresh(new_user)

    return {
        "message": "Registration successful.",
        "user_id": new_user.id,
        "user_name": new_user.user_name,
    }


@app.post("/login", response_model=TokenResponse)
def userlogin(login_data: UserLogin, db_session: Session = Depends(get_db)):
    user = db_session.execute(
        select(User).where(User.user_name == login_data.user_name)
    ).scalar_one_or_none()

    if not user or not verify_password(login_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password."
        )

    access_token = create_access_token(user_id=user.id)

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }


if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
