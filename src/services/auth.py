import os
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from src.repositories.auth_users import get_user

password_hash = PasswordHash.recommended()


ACCESS_TOKEN_EXPIRE_MINUTES = 30


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return password_hash.verify(plain_password, hashed_password)


def authenticate_user(username: str, password: str) -> dict | None:
    user = get_user(username)

    if user is None:
        return None

    if not verify_password(password, user["hashed_password"]):
        return None

    return {"username": user["username"]}


class TokenSigningUnavailable(RuntimeError):
    pass


def create_access_token(username: str) -> str:
    secret = os.environ.get("JWT_SECRET")
    if not secret:
        raise TokenSigningUnavailable("缺少JWT_SECRET环境配置")

    expires = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    return jwt.encode(
        {"sub": username, "exp": expires},
        secret,
        algorithm="HS256",
    )