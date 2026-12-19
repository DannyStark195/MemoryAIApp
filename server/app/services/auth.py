from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError
from app.models.user import User
from app.models.registration_token import RegistrationToken
from app.models.user_session import UserSession
from app.schemas.user import UserBase
from app.schemas.auth import LoginRequest
from app.schemas.auth import RegisterRequest
from app.core.security import hash_password, verify_password, create_access_token, create_refresh_token, hash_refresh_token, generate_otp, create_registration_token
from app.core.config import settings
import uuid
from uuid import UUID
from datetime import datetime, timedelta, timezone
from app.services.email import send_otp_email

async def signup_user(db:AsyncSession, user_data: UserBase) -> User:
    result = await db.execute(
        select(User).where(User.email == user_data.email)
    )

    existing_user = result.scalar_one_or_none()
    if existing_user:
        raise ValueError("Email already exists")

    new_user = User(
        email=user_data.email,
        hashed_password=hash_password(user_data.password),
        display_name=user_data.display_name
    )

    try:
        db.add(new_user)
        await db.commit()
        await db.refresh(new_user)

        return new_user

    except IntegrityError:
        await db.rollback()
        raise ValueError("Email already registered")

    except Exception:
        await db.rollback()
        raise

async def login_user(db: AsyncSession, login_data: LoginRequest) -> dict:
    result = await db.execute(
        select(User).where(User.email==login_data.email)
    )

    existing_user = result.scalar_one_or_none()

    if not existing_user:
        raise ValueError("Invalid email or password")

    if not verify_password(login_data.password, existing_user.hashed_password):
        raise ValueError("Invalid email or password")

    new_access_token = create_access_token(existing_user.id)
    new_refresh_token = create_refresh_token()
    new_session = UserSession(
        user_id=existing_user.id,
        token_hash=hash_refresh_token(new_refresh_token),
        family_id=uuid.uuid4(),
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    )

    try:
        db.add(new_session)
        await db.commit()
        # await db.refresh(new_session)

        return {
            "access_token": new_access_token,
            "refresh_token": new_refresh_token,
            "token_type": "bearer"
        }
    
    except Exception:
        await db.rollback()
        raise

async def rotate_refresh_token(db: AsyncSession, refresh_token: str) -> dict:
    token_hash = hash_refresh_token(refresh_token)

    result = await db.execute(
        select(UserSession).where(UserSession.token_hash == token_hash)
        .with_for_update()
    )

    old_session = result.scalar_one_or_none()

    if not old_session:
        raise ValueError("Invalid refresh token")
    
    if old_session.revoked_at is not None:
        if old_session.replaced_by_id is not None:
            now = datetime.now(timezone.utc)

            await db.execute(
                update(UserSession).
                where(
                    UserSession.family_id == old_session.family_id,
                    UserSession.revoked_at.is_(None)
                ).values(revoked_at=now)
            )

            await db.commit()

            raise ValueError("Refresh token reuse detected. Please log in again.")
        raise ValueError("Refresh token is no longer valid")
        
    if old_session.expires_at <= datetime.now(timezone.utc):
        old_session.revoked_at = datetime.now(timezone.utc)

        await db.commit()
        raise ValueError("Refresh token expired")

    
    
    result = await db.execute(
        select(User).where(User.id == old_session.user_id)
    )

    user = result.scalar_one_or_none()

    if not user:
        raise ValueError("Invalid Account")
    if not user.is_active:
        raise ValueError("Account unavailable")
        
    new_access_token = create_access_token(user.id)
    new_refresh_token = create_refresh_token()
    new_session = UserSession(
        user_id=user.id,
        token_hash=hash_refresh_token(new_refresh_token),
        family_id=old_session.family_id,
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    )

    try:
        db.add(new_session)

        await db.flush()

        old_session.revoked_at =  datetime.now(timezone.utc) 
        old_session.replaced_by_id = new_session.id

        await db.commit()

        return {
            "access_token": new_access_token,
            "refresh_token": new_refresh_token,
            "token_type": "bearer"
        }
    
    except Exception:
        await db.rollback()
        raise

async def logout_user(db: AsyncSession, refresh_token: str)-> None:
    token_hash = hash_refresh_token(refresh_token)

    result = await db.execute(
        select(UserSession).where(UserSession.token_hash == token_hash)
    )

    old_session = result.scalar_one_or_none()

    if not old_session:
        return
    if old_session.revoked_at is not None:
        return

    now = datetime.now(timezone.utc)
  
    await db.execute(
        update(UserSession).
            where(
                UserSession.family_id == old_session.family_id,
                UserSession.revoked_at.is_(None)
            ).values(revoked_at=now)
        )

    try: 
        await db.commit()
    except Exception:
         await db.rollback()
         raise

    return

async def logout_all_devices(db: AsyncSession, user_id: UUID) -> None:
    now = datetime.now(timezone.utc)
    await db.execute(
           update(UserSession).
               where(
                   UserSession.user_id == user_id,
                   UserSession.revoked_at.is_(None)
               ).values(revoked_at=now)
           )

    try: 
        await db.commit()
    except Exception:
        await db.rollback()
        raise

