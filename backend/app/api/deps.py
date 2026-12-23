from fastapi import Depends, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.errors import ApiError, ErrorCode
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if creds is None:
        raise ApiError(status.HTTP_401_UNAUTHORIZED, ErrorCode.NOT_AUTHENTICATED, "Not authenticated")
    payload = decode_access_token(creds.credentials)
    if not payload or "sub" not in payload:
        raise ApiError(status.HTTP_401_UNAUTHORIZED, ErrorCode.INVALID_TOKEN, "Invalid token")
    user = db.scalars(select(User).where(User.id == int(payload["sub"]))).first()
    if not user:
        raise ApiError(status.HTTP_401_UNAUTHORIZED, ErrorCode.USER_NOT_FOUND, "User not found")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if not user.is_admin:
        raise ApiError(status.HTTP_403_FORBIDDEN, ErrorCode.ADMIN_REQUIRED, "Admin privileges required")
    return user


def get_optional_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User | None:
    if creds is None:
        return None
    payload = decode_access_token(creds.credentials)
    if not payload or "sub" not in payload:
        return None
    return db.scalars(select(User).where(User.id == int(payload["sub"]))).first()
