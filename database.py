import os
from datetime import datetime

from dotenv import load_dotenv
from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


load_dotenv()  # 讀取 .env 裡的設定

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
  raise ValueError("找不到 DATABASE_URL 環境變數，請檢查 .env 檔案")

# 自動相容雲端平台（如 Railway）產生的 mysql:// 連線字串
if DATABASE_URL.startswith("mysql://"):
  DATABASE_URL = DATABASE_URL.replace("mysql://", "mysql+pymysql://", 1)


engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


class WordRecord(Base):
    __tablename__ = "vocabularys"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    language: Mapped[str] = mapped_column(String(20), nullable=False)
    word: Mapped[str] = mapped_column(String(100), nullable=False)
    speech: Mapped[str] = mapped_column(String(50), nullable=False)
    meaning: Mapped[str] = mapped_column(String(255), nullable=False)
    example: Mapped[str] = mapped_column(Text, nullable=False)
    example_trans: Mapped[str] = mapped_column(Text, nullable=False)
    create_date: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_name: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    create_date: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)



# 提供 API 路由取得資料庫連線的工具
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
