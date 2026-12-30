import os
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from auth import guest_usage_tracker
from database import Base, get_db
from main import app


SQLALCHEMY_TEST_DATABASE_URL = "sqlite:///:memory"
test_engine = create_engine(
    SQLALCHEMY_TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,

)
TestingSessionLocal = sessionmaker(
    autocommit=False, 
    autoflush=False, 
    bind=test_engine
)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)

@pytest.fixture(autouse=True)
def reset_test_environment():
    """每個測試案例執行前，自動重置測試資料表與訪客計數器"""
    Base.metadata.create_all(bind=test_engine)
    guest_usage_tracker.clear()
    yield
    Base.metadata.drop_all(bind=test_engine)

def test_register_validation_and_duplicate():
    # 密碼少於 6 碼應回傳 422 驗證錯誤
    res_short = client.post("/register", json={"user_name": "alice", "password": "123"})
    assert res_short.status_code == 422

    # 正常註冊應回傳 201
    res_ok = client.post("/register", json={"user_name": "alice", "password": "password123"})
    assert res_ok.status_code == 201

    # 重複註冊相同帳號應回傳 400
    res_dup = client.post("/register", json={"user_name": "alice", "password": "password123"})
    assert res_dup.status_code == 400

# ==========================================
# 2. User Login & JWT Issuance Tests
# ==========================================
def test_login_and_jwt_issue():
    client.post("/register", json={"user_name": "bob", "password": "password123"})

    # Incorrect password should return 401 Unauthorized
    res_wrong = client.post("/login", json={"user_name": "bob", "password": "wrongpassword"})
    assert res_wrong.status_code == 401

    # Valid credentials should return 200 OK with a Bearer JWT token
    res_ok = client.post("/login", json={"user_name": "bob", "password": "password123"})
    assert res_ok.status_code == 200
    data = res_ok.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


# ==========================================
# 3. Protected Routes Authentication Tests
# ==========================================
def test_protected_routes_require_auth():
    # Accessing personal vocabulary without a token should fail (401/403)
    res_get = client.get("/words/german")
    assert res_get.status_code in (401, 403)

    # Accessing with a malformed/forged token should return 401 Unauthorized
    res_fake = client.get("/words/german", headers={"Authorization": "Bearer invalid.jwt.token"})
    assert res_fake.status_code == 401


# ==========================================
# 4. File Validation & Guest Rate Limiting Tests
# ==========================================
def test_extract_words_file_validation():
    # Unsupported file MIME type (e.g., text/plain) should return 400 Bad Request
    bad_file = ("notes.txt", b"hello world", "text/plain")
    res_type = client.post("/extract-words/german", files={"file": bad_file})
    assert res_type.status_code == 400

    # File exceeding 15MB limit should return 413 Payload Too Large
    oversized_bytes = b"0" * (15 * 1024 * 1024 + 1)
    large_file = ("huge.png", oversized_bytes, "image/png")
    res_size = client.post("/extract-words/german", files={"file": large_file})
    assert res_size.status_code == 413


@patch.dict(os.environ, {"GEMINI_API_KEY": "fake-test-api-key"})
@patch("main.analyze_file_with_ai")
def test_guest_rate_limit_and_member_bypass(mock_ai):
    # Mock Gemini AI response to avoid real API calls and costs during testing
    mock_ai.return_value = {"vocabularylist": []}
    dummy_file = ("vocab.png", b"fake_image_bytes", "image/png")

    # Guest user can make up to 5 requests per day
    for _ in range(5):
        res = client.post("/extract-words/german", files={"file": dummy_file})
        assert res.status_code == 200

    # 6th request from the same guest IP should trigger 429 Too Many Requests
    res_6th = client.post("/extract-words/german", files={"file": dummy_file})
    assert res_6th.status_code == 429

    # Authenticated user should bypass the daily guest limit
    client.post("/register", json={"user_name": "vip_learner", "password": "password123"})
    token = client.post("/login", json={"user_name": "vip_learner", "password": "password123"}).json()["access_token"]
    res_vip = client.post(
        "/extract-words/german",
        files={"file": dummy_file},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res_vip.status_code == 200


# ==========================================
# 5. Multi-User Data Isolation & Duplicate Deduplication Tests
# ==========================================
def test_multi_user_data_isolation_and_deduplication():
    # Register and log in User A
    client.post("/register", json={"user_name": "userA", "password": "password123"})
    token_a = client.post("/login", json={"user_name": "userA", "password": "password123"}).json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # Register and log in User B
    client.post("/register", json={"user_name": "userB", "password": "password123"})
    token_b = client.post("/login", json={"user_name": "userB", "password": "password123"}).json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    word_item = {
        "language": "german",
        "word": "der Apfel",
        "speech": "Noun",
        "meaning": "蘋果",
        "example": "Ich esse einen Apfel.",
        "example_trans": "我正在吃一顆蘋果。",
    }

    # User A saves the same word twice in one batch -> should deduplicate and insert only 1 record
    res_save_a = client.post("/words", json={"vocabularylist": [word_item, word_item]}, headers=headers_a)
    assert res_save_a.status_code == 201
    assert len(res_save_a.json()["vocabularylist"]) == 1

    # User A sees 1 word in their German vocabulary list
    res_list_a = client.get("/words/german", headers=headers_a).json()
    assert len(res_list_a["vocabularylist"]) == 1

    # User B should see an empty list (strict isolation by user_id)
    res_list_b = client.get("/words/german", headers=headers_b).json()
    assert len(res_list_b["vocabularylist"]) == 0

    # User B cannot delete User A's word (returns 404 Not Found)
    res_del_b = client.delete(
        "/words",
        params={"word": "der Apfel", "meaning": "蘋果", "learn_language": "german"},
        headers=headers_b,
    )
    assert res_del_b.status_code == 404

    # User A can successfully delete their own word
    res_del_a = client.delete(
        "/words",
        params={"word": "der Apfel", "meaning": "蘋果", "learn_language": "german"},
        headers=headers_a,
    )
    assert res_del_a.status_code == 200
