from pydantic import BaseModel, ConfigDict, Field
from typing import List 
from enum import Enum

class StructuredDocumentData(BaseModel):
    document_type: str = Field(description="Type of document, e.g., Medical Invoice, Insurance Policy, Resume, Contract")
    summary: str = Field(description="Concise 2-sentence summary of the document")
    key_dates: List[str] = Field(description="Important dates found in the document")
    key_amounts: List[str] = Field(description="Monetary amounts or financial figures mentioned")
    compliance_notes: str = Field(description="Any regulatory, legal, or action items identified")

class AIExtractionResponse(BaseModel):
    filename: str
    page_count: int
    redacted_items_count: int
    structured_data: StructuredDocumentData


class LanguageOption(str, Enum):
    # 格式：變數名稱 = ("網址路徑值", "給AI的英文語言名稱", "給AI的額外英文規則")
    english = ("english", "English", "")
    german = ("german", "German", ", including the definite article (der, die, das) for nouns")

    def __new__(cls, value: str, ai_name: str, extra_rule: str):
        obj = str.__new__(cls, value)
        obj._value_ = value          # FastAPI 網址路徑值 (e.g., "english")
        obj.ai_name = ai_name        # 給 Prompt 用的語言名稱 (e.g., "English", "German")
        obj.extra_rule = extra_rule  # 該語言專屬的額外規則
        return obj


class UiLanguageOption(str, Enum):
    zh_Hant = ("zh-Hant", "Traditional Chinese")
    zh_Hans = ("zh-Hans", "Simplified Chinese")
    en = ("en", "English")
    de = ("de", "German")
    es = ("es", "Spanish")
    ko = ("ko", "Korean")
    tr = ("tr", "Turkish")
    ar = ("ar", "Arabic")
    fa = ("fa", "Persian (Farsi)")
    ru = ("ru", "Russian")
    uk = ("uk", "Ukrainian")

    def __new__(cls, value: str, target_lang_name: str):
        obj = str.__new__(cls, value)
        obj._value_ = value
        obj.target_lang_name = target_lang_name
        return obj


class WordExtraction(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    word: str = Field(description="Extracted vocabulary word in the target language (converted to its base/lemma form, e.g., running -> run)")
    language: LanguageOption = Field(description="The language of the extracted word, strictly matching the target language option (e.g., 'english' or 'german')")
    speech: str = Field(description="Part of speech, e.g., noun, verb, adjective")
    # ✅ 2. 修改：移除原本寫死的 Traditional Chinese，改為依循 Prompt 指定的目標語言
    meaning: str = Field(description="Translation of the word in the requested target UI language")
    example: str = Field(description="A short example sentence in the target language, either excerpted from the source text or newly generated")
    example_trans: str = Field(description="Translation of the example sentence in the requested target UI language")


class VocabularyList(BaseModel):
    vocabularylist: list[WordExtraction] = Field(description="List of important vocabulary words extracted from the text")


class UserCreate(BaseModel):
    user_name: str = Field(..., min_length=3, max_length=50, description="Username")
    password: str = Field(..., min_length=6, max_length=100, description="Password")


class UserLogin(BaseModel):
    user_name: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6, max_length=100)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
