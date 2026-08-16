"""
auth.py – Authentication API routes for Qanoon Agahi.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from jose import JWTError, jwt

from database import User, get_db
from api.middleware import (
    SECRET_KEY,
    ALGORITHM,
    create_access_token,
    create_refresh_token,
    get_current_user,
    get_password_hash,
    verify_password,
)

# ── Logging ──────────────────────────────────────────────────────────────────
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

# ── Pydantic Models ──────────────────────────────────────────────────────────
class UserRegisterRequest(BaseModel):
    email: str
    full_name: str
    password: str
    city: str
    dob: str

class UserLoginRequest(BaseModel):
    email: str
    password: str

class RefreshTokenRequest(BaseModel):
    refresh_token: str

class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    role: str | None = None

    model_config = {"from_attributes": True}

class LoginResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserResponse

class RegisterResponse(BaseModel):
    success: bool
    message: str
    user: UserResponse
    
class UpdateProfileRequest(BaseModel):
    full_name: str | None = None
    profile_data: dict[str, Any] | None = None


# ── Routes ───────────────────────────────────────────────────────────────────

@router.post("/register", response_model=RegisterResponse)
async def register_user(request: UserRegisterRequest, db=Depends(get_db)):
    """Register a new user account."""
    # Check if email is already registered
    result = await db.execute(select(User).where(User.email == request.email))
    existing_user = result.scalar_one_or_none()
    
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered"
        )
        
    # Create new user
    hashed_pw = get_password_hash(request.password)
    
    new_user = User(
        id=str(uuid.uuid4()),
        email=request.email.strip().lower(),
        full_name=request.full_name.strip(),
        hashed_password=hashed_pw,
        role="user",
        is_active=True,
        is_verified=False,
        created_at=datetime.now(timezone.utc),
        profile_data={"city": request.city.strip(), "dob": request.dob.strip()}
    )
    
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    
    logger.info("Registered new user: %s", request.email)
    
    return RegisterResponse(
        success=True,
        message="User registered successfully",
        user=UserResponse.model_validate(new_user)
    )


@router.post("/login", response_model=LoginResponse)
async def login_user(request: UserLoginRequest, db=Depends(get_db)):
    """Authenticate a user and return JWT tokens."""
    result = await db.execute(select(User).where(User.email == request.email))
    user = result.scalar_one_or_none()
    
    if not user or not verify_password(request.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
        
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive"
        )
        
    # Update last login
    user.last_login = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(user)
    
    # Generate tokens
    access_token = create_access_token(data={"sub": user.email})
    refresh_token = create_refresh_token(data={"sub": user.email})
    
    logger.info("User logged in: %s", user.email)
    
    return LoginResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=UserResponse.model_validate(user)
    )


@router.post("/refresh")
async def refresh_token(request: RefreshTokenRequest, db=Depends(get_db)):
    """Generate a new access token using a valid refresh token."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid refresh token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        payload = jwt.decode(request.refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str | None = payload.get("sub")
        token_type: str | None = payload.get("type")
        
        if email is None or token_type != "refresh":
            raise credentials_exception
            
    except JWTError as exc:
        logger.error("Refresh token validation failed: %s", exc)
        raise credentials_exception
        
    # Verify user still exists
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    
    if user is None or not getattr(user, "is_active", True):
        raise credentials_exception
        
    new_access_token = create_access_token(data={"sub": user.email})
    
    logger.info("Token refreshed for user: %s", user.email)
    
    return {"access_token": new_access_token, "token_type": "bearer"}


@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(current_user=Depends(get_current_user)):
    """Get the currently logged in user's profile."""
    return UserResponse.model_validate(current_user)


@router.put("/me", response_model=UserResponse)
async def update_current_user_profile(
    request: UpdateProfileRequest,
    current_user=Depends(get_current_user),
    db=Depends(get_db)
):
    """Update the current user's profile details."""
    if request.full_name is not None:
        current_user.full_name = request.full_name
        
    if request.profile_data is not None and hasattr(current_user, 'profile_data'):
        current_user.profile_data = request.profile_data
        
    await db.commit()
    await db.refresh(current_user)
    
    logger.info("Profile updated for user: %s", current_user.email)
    
    return UserResponse.model_validate(current_user)


@router.post("/logout")
async def logout_user(current_user=Depends(get_current_user)):
    """Logout the current user (instructs client to clear tokens)."""
    logger.info("User logged out: %s", current_user.email)
    return {"success": True, "message": "Successfully logged out"}
