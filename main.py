import os

import uvicorn
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ai_service import analyze_file_with_ai
from database import Base, WordRecord, engine, get_db
from schemas import VocabularyList


Base.metadata.create_all(bind=engine)
# 建立 FastAPI 應用程式實例
app = FastAPI(
    title="DocuVocabulary AI",
    description="GDPR-Compliant Document Extraction & LLM Structured Analysis API",
    version="0.3.0"
)


ALLOWED_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/webp",
}


@app.post("/extract-words", response_model=VocabularyList)
async def extract_words(file: UploadFile = File(...)):
    # 1. 檢查檔案類型是否為支援的 PDF 或圖片
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format ({file.content_type}). Please upload a PDF or an image (JPG, PNG, WebP)."
        )

    # 2. 讀取檔案的二進位資料 (bytes)
    file_bytes = await file.read()

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="GEMINI_API_KEY environment variable is not set.")

    prompt = f"""
        請從中挑選出10個中高級單字（排除過於簡單的基礎字彙，名詞附上冠詞），
        並提供詞性、繁體中文翻譯與例句。

        """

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
):
    try:
        vocabularylist = input_data.vocabularylist

        if not vocabularylist:
            return {"vocabularylist": []}

        # 取出這批資料中所有的單字名稱
        incoming_words = [item.word for item in vocabularylist]

        # 一次性查詢資料庫中「已經存在」的單字（避免一筆筆查詢）
        query_exist = select(WordRecord.word).where(WordRecord.word.in_(incoming_words))
        existing_words = set(db_session.execute(query_exist).scalars().all())

        # 過濾掉已存在的單字，將新單字轉成 WordRecord 物件列表
        new_records = [
            WordRecord(**item.model_dump())
            for item in vocabularylist
            if item.word not in existing_words
        ]

        if new_records:
            db_session.add_all(new_records)  # 一次加入多筆紀錄
            db_session.commit()              # 正式寫入資料庫
            for record in new_records:
                db_session.refresh(record)
            print(f"✅ Successfully inserted {len(new_records)} new words in batch!")
        else:
            print("⚠️ All words in this batch already exist in the database. Nothing to insert.")

        if existing_words:
            print(f"ℹ️ Skipped duplicate words: {', '.join(existing_words)}")

    except Exception as e:
        db_session.rollback()
        print(f"❌ Batch insert failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database write failed: {str(e)}",
        )

    return {"vocabularylist": new_records}


if __name__ == "__main__":
    # "main:app" 的格式為 "檔名:FastAPI變數名稱"
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
