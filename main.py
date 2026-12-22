import os

from dotenv import load_dotenv
load_dotenv()  # 必須放在最上方，且需要先 from dotenv import load_dotenv

import uvicorn
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile, status, Form, Header
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, tuple_ 
from sqlalchemy.orm import Session

from ai_service import analyze_file_with_ai
from database import Base, WordRecord, engine, get_db
from schemas import VocabularyList, WordExtraction, LanguageOption


Base.metadata.create_all(bind=engine)
# 建立 FastAPI 應用程式實例
app = FastAPI(
    title="DocuVocabulary AI",
    description="GDPR-Compliant Document Extraction & LLM Structured Analysis API",
    version="0.3.1"
)

origins = [
    "https://huajanchang.github.io",
    "http://127.0.0.1:5500",  # 方便本機用 VS Code Live Server 測試
    "http://localhost:5500",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,  # 開發階段允許所有來源，正式上線建議改為前端網址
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
def verify_secret(x_app_secret: str = Header(..., description="Enter the password")):
  if not APP_SECRET or x_app_secret != APP_SECRET:
    raise HTTPException(status_code=401, detail="Access denied")

@app.post("/extract-words/{learn_language}", response_model=VocabularyList)
async def extract_words(
    learn_language: LanguageOption,
    _: None = Depends(verify_secret),
    file: UploadFile = File(...), 
    avoid_words_list: list[str] = Form(default=[]) # 修正 1 & 2：使用 Form 並給予預設空串列
):
    print("learn_language ")
    print(learn_language.value)

    # 1. 檢查檔案類型是否為支援的 PDF 或圖片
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

    # 4. 呼叫 ai_service.py 的函式，並傳入 VocabularyList 作為輸出格式規範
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
# 3. 將 Pydantic 物件寫入 MySQL 的函式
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

        # 取出這批資料中所有的單字名稱
        incoming_words = [(item.language, item.word, item.meaning) for item in vocabularylist]


        # 一次性查詢資料庫中「已經存在」的單字（避免一筆筆查詢）
        query_exist = select(WordRecord.language, WordRecord.word, WordRecord.meaning).where(
            tuple_(WordRecord.language, WordRecord.word, WordRecord.meaning).in_(incoming_words)
            )
        existing_words = set(db_session.execute(query_exist).all())


        # 過濾掉已存在的單字，將新單字轉成 WordRecord 物件列表
        new_records = []
        seen_pairs = set(existing_words)

        for item in vocabularylist:
            pair = (item.language, item.word, item.meaning)
            if pair not in seen_pairs:
                new_records.append(WordRecord(**item.model_dump()))
                seen_pairs.add(pair) 

        if new_records:
            db_session.add_all(new_records)  # 一次加入多筆紀錄
            db_session.commit()              # 正式寫入資料庫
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
    # "main:app" 的格式為 "檔名:FastAPI變數名稱"
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
