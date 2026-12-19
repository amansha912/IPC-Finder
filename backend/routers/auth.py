import logging
import secrets
import bcrypt
from datetime import datetime, timedelta
from pydantic import BaseModel, EmailStr
from fastapi import APIRouter, Response, HTTPException, status, Depends, Request
import resend

from backend.auth import hash_otp, create_access_token, get_current_user
from backend.db.mongo import get_collection
from backend.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["auth"])

class RequestOTPRequest(BaseModel):
    email: EmailStr

class VerifyOTPRequest(BaseModel):
    email: EmailStr
    otp: str

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str

class LoginRequest(BaseModel):
    email: EmailStr
    password: str


def _hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _verify_password(password: str, hashed: str) -> bool:
    """Verify a password against a bcrypt hash."""
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))


def _issue_token_and_cookie(email: str, response: Response, request: Request) -> str:
    """
    Helper: look up user, create JWT, set HTTP-only cookie, return token string.
    """
    users_col = get_collection("users")
    user = users_col.find_one({"email": email})
    user_id = str(user["_id"]) if user else ""

    token = create_access_token(email, user_id=user_id)

    # Determine if cookie should be secure (HTTPS) or not (local dev)
    secure_cookie = True
    hostname = request.url.hostname or ""
    if hostname in ("127.0.0.1", "localhost"):
        x_forwarded_proto = request.headers.get("x-forwarded-proto", "").lower()
        if x_forwarded_proto != "https" and request.url.scheme != "https":
            secure_cookie = False

    response.set_cookie(
        key="token",
        value=token,
        httponly=True,
        secure=secure_cookie,
        samesite="lax",
        path="/",
        max_age=60 * 60 * 24 * 7  # 7 days in seconds
    )

    return token


@router.post("/request-otp")
def request_otp(payload: RequestOTPRequest):
    email = payload.email.lower().strip()
    
    otp_col = get_collection("otp_codes")
    
    # Rate limit: max 5 requests per hour per email
    one_hour_ago = datetime.utcnow() - timedelta(hours=1)
    request_count = otp_col.count_documents({
        "email": email,
        "created_at": {"$gte": one_hour_ago}
    })
    
    if request_count >= 5:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many OTP requests. Please try again after an hour."
        )
        
    # Generate 6-digit OTP code
    otp = "".join(secrets.choice("0123456789") for _ in range(6))
    
    # Store OTP details in mongo: otp_codes
    otp_hash = hash_otp(otp)
    now = datetime.utcnow()
    expires_at = now + timedelta(minutes=10)
    
    otp_col.insert_one({
        "email": email,
        "otp_hash": otp_hash,
        "expires_at": expires_at,
        "attempts": 0,
        "created_at": now
    })
    
    dev_mode = False
    if not settings.RESEND_API_KEY:
        logger.warning(f"[DEV OTP LOG] Email: {email}, OTP: {otp}")
        dev_mode = True
    else:
        try:
            resend.api_key = settings.RESEND_API_KEY
            resend.Emails.send({
                "from": settings.RESEND_FROM_EMAIL,
                "to": [email],
                "subject": "Your OTP Code for IPC Finder",
                "html": f"""
                    <div style="font-family: Georgia, 'Times New Roman', serif; max-width: 500px; margin: 0 auto; padding: 20px; border: 1px solid #E5E2DB; border-radius: 8px; background-color: #FAF9F6;">
                      <h2 style="color: #1B2A4A; text-align: center;">Welcome to IPC Finder</h2>
                      <p style="font-size: 16px; color: #2D3748; font-family: 'Segoe UI', Arial, sans-serif;">Use the following One-Time Password (OTP) to verify your email for IPC Finder — your Personal Legal RAG Assistant:</p>
                      <div style="text-align: center; margin: 30px 0;">
                        <span style="font-size: 32px; font-weight: bold; letter-spacing: 5px; color: #4F5D8A; background-color: #F0F0F8; padding: 10px 25px; border-radius: 5px; border: 1px dashed #4F5D8A;">
                          {otp}
                        </span>
                      </div>
                      <p style="font-size: 12px; color: #6B7280; text-align: center;">This code is valid for 10 minutes and can only be used once.</p>
                    </div>
                """
            })
            logger.info(f"OTP successfully sent via Resend to {email}")
        except Exception as e:
            logger.error(f"Failed to send email via Resend to {email}: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to send verification email. Please try again later."
            )
            
    return {
        "message": "Verification code sent successfully.",
        "dev_mode": dev_mode
    }

@router.post("/verify-otp")
def verify_otp(payload: VerifyOTPRequest):
    """
    Verify OTP for email ownership. Does NOT issue JWT.
    Stores a verification record so /register can confirm the email was verified.
    """
    email = payload.email.lower().strip()
    otp_code = payload.otp.strip()
    
    otp_col = get_collection("otp_codes")
    
    # Look up the latest OTP record for this email
    otp_record = otp_col.find_one(
        {"email": email},
        sort=[("created_at", -1)]
    )
    
    if not otp_record:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP not found. Please request a new OTP."
        )
        
    # Check expiry
    if datetime.utcnow() > otp_record["expires_at"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP has expired. Please request a new OTP."
        )
        
    # Check attempts
    if otp_record.get("attempts", 0) >= 5:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Too many incorrect OTP attempts. Please request a new OTP."
        )
        
    # Validate OTP
    hashed_input = hash_otp(otp_code)
    if hashed_input != otp_record["otp_hash"]:
        otp_col.update_one(
            {"_id": otp_record["_id"]},
            {"$inc": {"attempts": 1}}
        )
        attempts_after = otp_record.get("attempts", 0) + 1
        if attempts_after >= 5:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Too many incorrect OTP attempts. Please request a new OTP."
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid OTP. Please check the code and try again."
        )
        
    # OTP valid — delete all OTP codes for this email
    otp_col.delete_many({"email": email})
    
    # Store a verification record (expires in 10 minutes)
    verifications_col = get_collection("otp_verifications")
    verifications_col.delete_many({"email": email})  # clean old ones
    verifications_col.insert_one({
        "email": email,
        "verified_at": datetime.utcnow(),
        "expires_at": datetime.utcnow() + timedelta(minutes=10)
    })
    
    logger.info(f"Email {email} verified via OTP.")
    return {
        "verified": True,
        "email": email,
        "message": "Email verified successfully. Please create your password."
    }


@router.post("/register")
def register(payload: RegisterRequest, response: Response, request: Request):
    """
    Register a new user. Requires prior OTP verification.
    Accepts email + password, hashes password, stores in users collection, issues JWT.
    """
    email = payload.email.lower().strip()
    password = payload.password
    
    if len(password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 8 characters long."
        )
    
    # Check that this email was OTP-verified recently
    verifications_col = get_collection("otp_verifications")
    verification = verifications_col.find_one({"email": email})
    
    if not verification:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email not verified. Please complete OTP verification first."
        )
    
    if datetime.utcnow() > verification.get("expires_at", datetime.utcnow()):
        verifications_col.delete_many({"email": email})
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification expired. Please request a new OTP."
        )
    
    # Clean up verification record
    verifications_col.delete_many({"email": email})
    
    # Check if user already has a password (already registered)
    users_col = get_collection("users")
    existing_user = users_col.find_one({"email": email})
    if existing_user and existing_user.get("password_hash"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists. Please log in instead."
        )
    
    # Hash password and store user
    password_hash = _hash_password(password)
    now = datetime.utcnow()
    
    users_col.update_one(
        {"email": email},
        {
            "$set": {
                "email": email,
                "password_hash": password_hash,
                "last_login": now,
                "last_login_at": now
            },
            "$setOnInsert": {
                "created_at": now
            }
        },
        upsert=True
    )
    
    # Issue JWT and cookie
    token = _issue_token_and_cookie(email, response, request)
    
    logger.info(f"New user {email} registered successfully.")
    return {
        "email": email,
        "token": token,
        "message": "Registration successful."
    }


@router.post("/login")
def login(payload: LoginRequest, response: Response, request: Request):
    """
    Log in an existing user with email + password.
    """
    email = payload.email.lower().strip()
    password = payload.password
    
    users_col = get_collection("users")
    user = users_col.find_one({"email": email})
    
    if not user or not user.get("password_hash"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password."
        )
    
    if not _verify_password(password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password."
        )
    
    # Update last login
    now = datetime.utcnow()
    users_col.update_one(
        {"email": email},
        {"$set": {"last_login": now, "last_login_at": now}}
    )
    
    # Issue JWT and cookie
    token = _issue_token_and_cookie(email, response, request)
    
    logger.info(f"User {email} logged in successfully.")
    return {
        "email": email,
        "token": token,
        "message": "Login successful."
    }


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(key="token", path="/")
    return {"message": "Logged out successfully"}

@router.get("/me")
def me(current_user: str = Depends(get_current_user)):
    return {"email": current_user}
