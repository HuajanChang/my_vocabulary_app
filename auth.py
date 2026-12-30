import os
from datetime import date, datetime, timedelta, timezone
from typing import Optional

import jwt
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash

load_dotenv()

# 1. JWT & Password Hashing Configuration
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-secret-key-please-change-in-env")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = 24

# Guest daily free extraction limit and in-memory tracker
DAILY_GUEST_LIMIT = 5
guest_usage_tracker: dict[str, dict] = {}

password_hash = PasswordHash.recommended()
security = HTTPBearer()
optional_security = HTTPBearer(auto_error=False)


# 2. Hash password (used during user registration)
def hash_password(plain_password: str) -> str:
    return password_hash.hash(plain_password)


# 3. Verify password (used during user login)
def verify_password(plain_password: str, hashed_password: str) -> bool:
    return password_hash.verify(plain_password, hashed_password)


# 4. Issue JWT Token (used after successful login)
def create_access_token(user_id: int) -> str:
    expire = datetime.now(timezone.utc) + timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS)
    payload = {
        "sub": str(user_id),
        "exp": expire
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


# 5. Validate JWT Token (mandatory login dependency for protected routes)
def get_current_user_id(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> int:
    token = credentials.credentials
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload."
            )
        return int(user_id)
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expired. Please log in again."
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials."
        )


# 6. Optional JWT validation (returns user_id if valid, None if guest or invalid token)
def get_optional_user_id(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(optional_security)
) -> Optional[int]:
    if credentials is None:
        return None
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        return int(user_id) if user_id is not None else None
    except jwt.InvalidTokenError:
        return None


# 7. Extract real client IP (compatible with reverse proxies like Railway/Nginx)
def get_client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


# 8. Rate-limit guard: unlimited for logged-in users, 5 requests/day per IP for guests
def check_extract_permission(
    request: Request,
    user_id: Optional[int] = Depends(get_optional_user_id)
) -> Optional[int]:
    # Logged-in users get unlimited access
    if user_id is not None:
        return user_id

    # Guest mode: retrieve IP and current date
    client_ip = get_client_ip(request)
    today_str = date.today().isoformat()

    record = guest_usage_tracker.get(client_ip)
    # Reset counter if first request today or a new day has started
    if not record or record["date"] != today_str:
        guest_usage_tracker[client_ip] = {"date": today_str, "count": 1}
        return None

    # Enforce daily limit
    if record["count"] >= DAILY_GUEST_LIMIT:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Guest daily limit reached (5 extractions/day). Please log in for unlimited access."
        )

    # Increment count and allow request
    record["count"] += 1
    return None
