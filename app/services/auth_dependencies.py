import os
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.services.deps import get_db
from app.services.auth_service import decode_access_token
from app.models.user import User


security = HTTPBearer(auto_error=False)


def development_auth_bypass():
    return os.getenv("TSMS_DEV_AUTH_BYPASS", "0") == "1"


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    if development_auth_bypass():
        user = (
            db.query(User)
            .filter(User.is_active.is_(True))

            .order_by(User.id)
            .first()
        )

        if user is None:
            raise HTTPException(
                status_code=503,
                detail="Development bypass requires an active user"
            )

        return user

    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"}
        )
    token = credentials.credentials

    payload = decode_access_token(token)

    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token"
        )

    username = payload.get("sub")

    if not username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token"
        )

    user = (
        db.query(User)
        .filter(User.username == username)
        .first()
    )

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive"
        )

    return user


# Compatibility names for existing route imports.
# Both now require the same active authenticated user.
require_administrator = get_current_user
require_analyst = get_current_user