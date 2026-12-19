import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID
import jwt 
from pwdlib import PasswordHash
from app.core.config import settings
import json
import hmac
from cryptography.fernet import Fernet, InvalidToken

password_hash= PasswordHash.recommended()

def hash_password(password: str) -> str:
    return password_hash.hash(password)

def verify_password(password: str, hashed_password: str) -> bool:
    return password_hash.verify(password, hashed_password)

def create_access_token(user_id: UUID) -> str:
    payload = {
        "sub": str(user_id),
        "type": "access",
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    }
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    
    return token

def verify_access_token(token: str) -> UUID:
    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid token type")

    return payload

def create_refresh_token() -> str:
    return secrets.token_urlsafe(32)

def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()

def generate_otp()-> str:
    return f"{secrets.randbelow(900000) + 100000}"

def hash_otp(otp: str) -> str:
    return hmac.new(
        settings.SECRET_KEY.encode(),
        otp.encode(),
        hashlib.sha256
    ).hexdigest()

def create_registration_token(email: str, password_hash: str, display_name: str,otp: str, jti: str) -> str:
    payload = {
        "email": email,
        "password_hash": password_hash,
        "display_name": display_name,
        "otp_hash": hash_otp(otp),
        "action": "registration_pending",
        "jti": jti
    }

    registration_token = Fernet(
        settings.REGISTRATION_TOKEN_KEY.encode()
    )

    encrypted_token = registration_token.encrypt(
        json.dumps(payload).encode()
    )

    return encrypted_token.decode()


def verify_registration_token(token: str, otp: str) -> dict:

    registration_token = Fernet(
        settings.REGISTRATION_TOKEN_KEY.encode()
    )

    try:
        decrypted_data = registration_token.decrypt(
            token.encode(),
            ttl=900
        )
        payload = json.loads(decrypted_data)

    except (InvalidToken, ValueError, json.JSONDecodeError):
        raise ValueError("Invalid or expired registration token")

    required_fields = {
        "email",
        "password_hash",
        "display_name",
        "otp_hash",
        "action",
        "jti"
    }

    if (
        not isinstance(payload, dict)
        or not required_fields.issubset(payload)
        or payload["action"] != "registration_pending"
        or not all(isinstance(payload[field], str) for field in required_fields)
    ):
        raise ValueError("Invalid registration token")

    return payload


def verify_otp(otp: str, otp_hash: str) -> bool:
    return hmac.compare_digest(
        otp_hash,
        hash_otp(otp)
    )
