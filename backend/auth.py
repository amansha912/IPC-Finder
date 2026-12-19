import hashlib
import logging
from datetime import datetime, timedelta
from fastapi import Request, HTTPException, status
from jose import jwt, JWTError
from backend.config import settings

logger = logging.getLogger(__name__)

JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 days

def hash_otp(otp: str) -> str:
    """
    Generate SHA-256 hash of the OTP string with JWT_SECRET as a pepper.
    """
    pepper = settings.JWT_SECRET
    return hashlib.sha256(f"{otp.strip()}{pepper}".encode("utf-8")).hexdigest()

def create_access_token(email: str, user_id: str = "") -> str:
    """
    Create a signed JWT token for the user.
    """
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode = {
        "sub": email,
        "user_id": user_id,
        "exp": expire
    }
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET, algorithm=JWT_ALGORITHM)
    return encoded_jwt

def verify_token(token: str) -> str:
    """
    Verify the JWT token and return user's email if valid, empty string otherwise.
    """
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[JWT_ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            return ""
        return email
    except JWTError as e:
        logger.warning(f"JWT Verification failed: {str(e)}")
        return ""

def get_current_user(request: Request) -> str:
    """
    Dependency to retrieve current user email from cookie or auth header.
    """
    # 1. Try retrieving from HTTP-only cookie 'token'
    token = request.cookies.get("token")
    
    # 2. Try retrieving from Authorization header
    if not token:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.lower().startswith("bearer "):
            token = auth_header[7:]
            
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token is missing."
        )
        
    email = verify_token(token)
    if not email:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token."
        )
        
    return email
