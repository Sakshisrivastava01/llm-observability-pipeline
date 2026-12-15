import random
from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.core.jwt import create_access_token, create_refresh_token
from app.core.password import hash_password, verify_password
from app.core.security import get_current_user
from app.db.models.password_reset import PasswordResetToken
from app.db.models.refresh_token import RefreshToken
from app.db.models.user import User
from app.db.session import get_db
from app.repositories.auth_repository import AuthRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import (
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginResponse,
    ResetPasswordRequest,
    ResetPasswordResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserRegisterResponse,
    UserResponse,
)
from app.services.email_service import send_password_reset_email
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserRegisterResponse)
async def register(
    payload: UserRegisterRequest, db: AsyncSession = Depends(get_db)
) -> UserRegisterResponse:
    user_repo = UserRepository(db)
    existing_user = await user_repo.get_by_email(payload.email)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )

    hashed = hash_password(payload.password)
    user = User(
        email=payload.email,
        name=payload.name,
        hashed_password=hashed,
    )
    await user_repo.create(user)
    return UserRegisterResponse(message="Registration successful")


@router.post("/login", response_model=LoginResponse)
async def login(
    payload: UserLoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> LoginResponse:
    user_repo = UserRepository(db)
    user = await user_repo.get_by_email(payload.email)
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user",
        )

    from app.schemas.auth import UserLoginResponseDetail

    access_token = create_access_token(email=user.email)
    refresh_token_str = create_refresh_token(email=user.email)

    auth_repo = AuthRepository(db)
    await auth_repo.revoke_refresh_tokens_by_user(user.id)

    expires_at = datetime.now(timezone.utc) + timedelta(
        days=settings.REFRESH_TOKEN_EXPIRE_DAYS
    )
    db_refresh_token = RefreshToken(
        user_id=user.id,
        token=refresh_token_str,
        expires_at=expires_at,
    )
    await auth_repo.create_refresh_token(db_refresh_token)

    response.set_cookie(
        key="refresh_token",
        value=refresh_token_str,
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
    )

    return LoginResponse(
        access_token=access_token,
        user=UserLoginResponseDetail(
            id=user.id,
            email=user.email,
            name=user.name,
        ),
    )


@router.post("/refresh", response_model=LoginResponse)
async def refresh(
    request: Request, response: Response, db: AsyncSession = Depends(get_db)
) -> LoginResponse:
    refresh_token_str = request.cookies.get("refresh_token")
    if not refresh_token_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token missing",
        )

    auth_repo = AuthRepository(db)
    db_token = await auth_repo.get_refresh_token(refresh_token_str)
    if not db_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or revoked refresh token",
        )

    token_expiry = (
        db_token.expires_at.replace(tzinfo=timezone.utc)
        if db_token.expires_at.tzinfo is None
        else db_token.expires_at
    )
    if token_expiry < datetime.now(timezone.utc):
        db_token.revoked = True
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Expired refresh token",
        )

    user_repo = UserRepository(db)
    user = await user_repo.get_by_id(db_token.user_id)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Inactive user or user not found",
        )

    db_token.revoked = True

    new_access_token = create_access_token(email=user.email)
    new_refresh_token_str = create_refresh_token(email=user.email)

    new_expires_at = datetime.now(timezone.utc) + timedelta(
        days=settings.REFRESH_TOKEN_EXPIRE_DAYS
    )
    new_db_refresh_token = RefreshToken(
        user_id=user.id,
        token=new_refresh_token_str,
        expires_at=new_expires_at,
    )
    await auth_repo.create_refresh_token(new_db_refresh_token)

    response.set_cookie(
        key="refresh_token",
        value=new_refresh_token_str,
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
    )

    from app.schemas.auth import UserLoginResponseDetail

    return LoginResponse(
        access_token=new_access_token,
        user=UserLoginResponseDetail(
            id=user.id,
            email=user.email,
            name=user.name,
        ),
    )


@router.post("/logout")
async def logout(
    request: Request, response: Response, db: AsyncSession = Depends(get_db)
) -> dict[str, str]:
    refresh_token_str = request.cookies.get("refresh_token")
    if refresh_token_str:
        auth_repo = AuthRepository(db)
        await auth_repo.revoke_refresh_token(refresh_token_str)

    response.delete_cookie(
        key="refresh_token",
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="lax",
    )
    return {"message": "Logged out successfully"}


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
async def forgot_password(
    payload: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)
) -> ForgotPasswordResponse:
    user_repo = UserRepository(db)
    auth_repo = AuthRepository(db)

    user = await user_repo.get_by_email(payload.email)
    if user:
        await auth_repo.delete_unused_tokens_by_user(user.id)

        otp = f"{random.randint(100000, 999999)}"
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)

        token = PasswordResetToken(
            user_id=user.id,
            otp=otp,
            expires_at=expires_at,
        )
        await auth_repo.create_password_reset_token(token)

        send_password_reset_email(user.email, otp)

    return ForgotPasswordResponse(message="If this email exists, OTP has been sent.")


@router.post("/reset-password", response_model=ResetPasswordResponse)
async def reset_password(
    payload: ResetPasswordRequest, db: AsyncSession = Depends(get_db)
) -> ResetPasswordResponse:
    user_repo = UserRepository(db)
    auth_repo = AuthRepository(db)

    token = await auth_repo.get_active_token_by_email_and_otp(
        payload.email, payload.otp
    )
    if not token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired OTP",
        )

    now = datetime.now(timezone.utc)
    if token.expires_at < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired OTP",
        )

    user = await user_repo.get_by_id(token.user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User not found",
        )

    hashed = hash_password(payload.new_password)
    user.hashed_password = hashed

    token.used = True

    await auth_repo.delete_expired_tokens()

    return ResetPasswordResponse(message="Password reset successful")


@router.get("/me", response_model=UserResponse)
async def me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse(
        id=current_user.id,
        email=current_user.email,
        name=current_user.name,
        created_at=current_user.created_at,
    )
