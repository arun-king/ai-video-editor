"""FastAPI dependency injection — DB session and authenticated user."""

from typing import Annotated, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.security import decode_token
from app.database.session import get_db
from app.models.user import User, UserRole
from app.services.demo_project import ensure_demo_user

# auto_error=False so missing tokens don't hard-fail (auth UI disabled for now)
oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/login",
    auto_error=False,
)

# ── Type aliases ─────────────────────────────────────────────
DBSession = Annotated[Session, Depends(get_db)]


# ── Auth Dependencies ─────────────────────────────────────────
def get_current_user(
    token: Annotated[Optional[str], Depends(oauth2_scheme)],
    db: DBSession,
) -> User:
    """
    Decode JWT and return the current authenticated User.
    When no/invalid token is present, fall back to the local demo user
    so the app remains usable without a login page.
    """
    if not token:
        return ensure_demo_user(db)

    payload = decode_token(token)
    if payload is None or payload.get("type") != "access":
        return ensure_demo_user(db)

    user_id: str = payload.get("sub")
    if user_id is None:
        return ensure_demo_user(db)

    user = db.get(User, user_id)
    if user is None:
        return ensure_demo_user(db)

    return user


def get_current_active_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Raises 400 if the authenticated user is inactive."""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user",
        )
    return current_user


def require_admin(
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> User:
    """Raises 403 if the user is not an admin."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )
    return current_user


# ── Convenience type aliases ──────────────────────────────────
CurrentUser = Annotated[User, Depends(get_current_active_user)]
AdminUser = Annotated[User, Depends(require_admin)]
