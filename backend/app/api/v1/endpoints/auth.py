"""Auth endpoints — register, login, logout, token refresh, /me."""

from fastapi import APIRouter, HTTPException, status
from sqlalchemy.exc import IntegrityError

from app.api.deps import DBSession, CurrentUser
from app.schemas.token import Token, RefreshTokenRequest
from app.schemas.user import UserCreate, UserLogin, UserMeResponse
from app.schemas.common import MessageResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserMeResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserCreate, db: DBSession):
    """Register a new user account."""
    service = AuthService(db)
    if service.get_user_by_email(payload.email):
        raise HTTPException(status_code=400, detail="Email already registered")
    if service.get_user_by_username(payload.username):
        raise HTTPException(status_code=400, detail="Username already taken")
    try:
        user = service.register(payload)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Registration failed")
    return user


@router.post("/login", response_model=Token)
def login(payload: UserLogin, db: DBSession):
    """Authenticate and return JWT access + refresh tokens."""
    service = AuthService(db)
    user = service.authenticate(payload.email, payload.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Account is inactive")
    return service.create_tokens(user)


@router.post("/refresh", response_model=Token)
def refresh_token(payload: RefreshTokenRequest, db: DBSession):
    """Exchange a valid refresh token for a new token pair."""
    service = AuthService(db)
    tokens = service.refresh_access_token(payload.refresh_token)
    if not tokens:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )
    return tokens


@router.get("/me", response_model=UserMeResponse)
def get_me(current_user: CurrentUser):
    """Return the currently authenticated user's profile."""
    return current_user


@router.post("/logout", response_model=MessageResponse)
def logout(current_user: CurrentUser):
    """
    Logout endpoint.
    JWT tokens are stateless; actual invalidation requires a token blocklist
    (Redis-based) — to be implemented in a future iteration.
    """
    return MessageResponse(message="Logged out successfully")
