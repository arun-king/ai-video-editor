"""Auth service — business logic for login, register, token refresh."""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.user import User
from app.schemas.user import UserCreate
from app.schemas.token import Token


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_user_by_email(self, email: str) -> Optional[User]:
        return self.db.query(User).filter(User.email == email).first()

    def get_user_by_username(self, username: str) -> Optional[User]:
        return self.db.query(User).filter(User.username == username).first()

    def register(self, data: UserCreate) -> User:
        """Create a new user account."""
        user = User(
            email=data.email,
            username=data.username,
            full_name=data.full_name,
            hashed_password=hash_password(data.password),
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def authenticate(self, email: str, password: str) -> Optional[User]:
        """Return User if credentials are valid, else None."""
        user = self.get_user_by_email(email)
        if not user or not verify_password(password, user.hashed_password):
            return None
        return user

    def create_tokens(self, user: User) -> Token:
        """Generate access + refresh token pair for a user."""
        # Update last login
        user.last_login = datetime.now(timezone.utc)
        self.db.commit()

        return Token(
            access_token=create_access_token(str(user.id)),
            refresh_token=create_refresh_token(str(user.id)),
        )

    def refresh_access_token(self, refresh_token: str) -> Optional[Token]:
        """Validate refresh token and return a new token pair."""
        payload = decode_token(refresh_token)
        if payload is None or payload.get("type") != "refresh":
            return None

        user = self.db.get(User, payload.get("sub"))
        if not user or not user.is_active:
            return None

        return self.create_tokens(user)
