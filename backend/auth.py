"""Authentication service with bcrypt password hashing and JWT tokens.

All passwords are hashed with bcrypt (cost factor 12) before storage.
Plaintext passwords are never persisted or logged.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from backend.models import UserAccount, UserRole

# JWT config — in production these come from env vars
_JWT_SECRET = "nfg-hackathon-secret-change-in-prod"
_JWT_ALGORITHM = "HS256"
_JWT_EXPIRY_HOURS = 24


class AuthService:
    """In-memory user store with bcrypt-hashed passwords and JWT tokens."""

    def __init__(self) -> None:
        self._users: dict[str, UserAccount] = {}
        self._seed_demo_accounts()

    def _seed_demo_accounts(self) -> None:
        """Pre-create demo accounts so judges can log in immediately."""
        self.register(
            email="sarah@guardian.demo",
            password="demo1234",
            full_name="Sarah Johnson",
            role=UserRole.GUARDIAN,
        )
        self.register(
            email="admin@guardian.demo",
            password="admin1234",
            full_name="Admin User",
            role=UserRole.ADMIN,
        )

    @staticmethod
    def _hash_password(password: str) -> str:
        """Hash a plaintext password with bcrypt (cost factor 12)."""
        salt = bcrypt.gensalt(rounds=12)
        return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")

    @staticmethod
    def _verify_password(password: str, hashed: str) -> bool:
        """Check a plaintext password against a bcrypt hash."""
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))

    def register(
        self,
        email: str,
        password: str,
        full_name: str,
        role: UserRole = UserRole.GUARDIAN,
    ) -> UserAccount | None:
        """Create a new account. Returns None if email already taken."""
        email_lower = email.lower().strip()
        if email_lower in self._users:
            return None

        account = UserAccount(
            id=f"USR-{uuid.uuid4().hex[:8].upper()}",
            email=email_lower,
            full_name=full_name,
            password_hash=self._hash_password(password),
            role=role,
            created_at=datetime.now(timezone.utc),
        )
        self._users[email_lower] = account
        return account

    def authenticate(self, email: str, password: str) -> UserAccount | None:
        """Validate credentials. Returns the account or None."""
        email_lower = email.lower().strip()
        account = self._users.get(email_lower)
        if account is None:
            return None
        if not self._verify_password(password, account.password_hash):
            return None
        return account

    def issue_token(self, account: UserAccount) -> str:
        """Create a signed JWT for the authenticated user."""
        payload = {
            "sub": account.id,
            "email": account.email,
            "name": account.full_name,
            "role": account.role.value,
            "exp": datetime.now(timezone.utc) + timedelta(hours=_JWT_EXPIRY_HOURS),
            "iat": datetime.now(timezone.utc),
        }
        return jwt.encode(payload, _JWT_SECRET, algorithm=_JWT_ALGORITHM)

    def verify_token(self, token: str) -> dict | None:
        """Decode and validate a JWT. Returns claims or None."""
        try:
            return jwt.decode(token, _JWT_SECRET, algorithms=[_JWT_ALGORITHM])
        except jwt.ExpiredSignatureError:
            return None
        except jwt.InvalidTokenError:
            return None

    def get_user(self, email: str) -> UserAccount | None:
        return self._users.get(email.lower().strip())

    @property
    def user_count(self) -> int:
        return len(self._users)
