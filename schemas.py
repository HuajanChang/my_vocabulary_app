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
# 2. 定義單字的資料結構 (Pydantic Schema)
# class WordExtraction(BaseModel):
#     model_config = ConfigDict(from_attributes=True)

#     word: str = Field(description="提取出德文的單字（請轉為原型，例如 running -> run）")
#     speech: str = Field(description="詞性，例如 noun, verb, adjective")
#     meaning: str = Field(description="繁體中文翻譯")
#     example: str = Field(description="從原文節錄或造一個簡短的德文例句")
#     example_trans: str = Field(description="例句的繁體中文翻譯")

# 2. 定義單字的資料結構 (Pydantic Schema)
class WordExtraction(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    word: str = Field(description="Extracted vocabulary word in the target language (converted to its base/lemma form, e.g., running -> run)")
    language: LanguageOption = Field(description="The language of the extracted word, strictly matching the target language option (e.g., 'english' or 'german')")
    speech: str = Field(description="Part of speech, e.g., noun, verb, adjective")
    meaning: str = Field(description="Traditional Chinese translation of the word")
    example: str = Field(description="A short example sentence in the target language, either excerpted from the source text or newly generated")
    example_trans: str = Field(description="Traditional Chinese translation of the example sentence")


class VocabularyList(BaseModel):
    vocabularylist: list[WordExtraction] = Field(description="List of important vocabulary words extracted from the text")
    #vocabularylist: list[WordExtraction] = Field(description="從文章中提取出的重要單字清單")


