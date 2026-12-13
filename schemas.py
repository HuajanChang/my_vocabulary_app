from pydantic import BaseModel, ConfigDict, Field
from typing import List 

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

# 2. 定義單字的資料結構 (Pydantic Schema)
class WordExtraction(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    word: str = Field(description="提取出德文的單字（請轉為原型，例如 running -> run）")
    speech: str = Field(description="詞性，例如 noun, verb, adjective")
    meaning: str = Field(description="繁體中文翻譯")
    example: str = Field(description="從原文節錄或造一個簡短的德文例句")
    example_trans: str = Field(description="例句的繁體中文翻譯")


class VocabularyList(BaseModel):
    vocabularylist: list[WordExtraction] = Field(description="從文章中提取出的重要單字清單")
