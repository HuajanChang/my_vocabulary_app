from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel

load_dotenv()

# 在模組載入時建立一次全域客戶端即可
client = genai.Client()


def analyze_file_with_ai(
    file_bytes: bytes,
    prompt: str,
    mime_type: str,
    response_schema: type[BaseModel],
) -> BaseModel:
    
    print("2️⃣ Calling Gemini API...")
    print(prompt)

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=[
            types.Part.from_bytes(
                data=file_bytes,
                mime_type=mime_type,  # 自動帶入 PDF 或圖片的類型
            ),
            prompt,
        ],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=response_schema,
            temperature=0.2,
        ),
    )

    return response.parsed
