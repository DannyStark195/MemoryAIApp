from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.schemas.auth import LoginRequest,TokenResponse,RefreshRequest,LogoutRequest

from app.services.auth import login_user, rotate_refresh_token, logout_user, signup_user

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/login", response_model=TokenResponse)
async def login(login_data: LoginRequest, db: AsyncSession = Depends(get_db)):
    try:
        login_user(db, login_data)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

@router.post("/refresh", response_model=TokenResponse)
async def refresh(refresh_data: RefreshRequest, db: AsyncSession=Depends(get_db)):
    try:
        rotate_refresh_token(db, refresh_data)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        )

@router.post("/logout")
async def logout(
    logout_data: LogoutRequest,
    db: AsyncSession = Depends(get_db),
):
    await logout_user(db, logout_data.refresh_token)

    return {"message": "Successfully logged out"}

