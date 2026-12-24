"""Passwords, login tokens, and the question "who is calling, and may they do this?" """
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from copilot.api.database import audit, change, first, get_db
from copilot.config import ROOT

MIN_PASSWORD = 12
MIN_SECRET = 32
TOKEN_MINUTES = 60
MAX_FAILED = 5
LOCK_MINUTES = 15
LOGIN_FAILED = (f"Wrong username or password. After {MAX_FAILED} wrong tries an account is locked "
                f"for {LOCK_MINUTES} minutes.")

# scrypt is slow and uses memory on purpose, so that guessing stolen passwords is expensive.
SCRYPT = {"n": 2**14, "r": 8, "p": 5}


def app_secret() -> str:
    load_dotenv(ROOT / ".env")
    secret = os.getenv("APP_SECRET", "")
    # The example text from .env.example is long enough, but everyone can read it.
    if len(secret) < MIN_SECRET or secret.startswith("put-"):
        raise RuntimeError(f"APP_SECRET in .env is missing, still the example, or shorter than {MIN_SECRET} "
                           "characters. Remove that line and run: python -m copilot.migrate")
    return secret


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"scrypt${salt.hex()}${hashlib.scrypt(password.encode(), salt=salt, **SCRYPT).hex()}"


def check_password(password: str, stored: str) -> bool:
    _, salt, wanted = stored.split("$")
    given = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), **SCRYPT)
    return hmac.compare_digest(given, bytes.fromhex(wanted))  # takes the same time, right or wrong


NOBODY = hash_password(secrets.token_hex(16))  # checked for unknown names, so they take as long as real ones


def make_token(username: str) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_MINUTES)
    return jwt.encode({"sub": username, "exp": expires}, app_secret(), algorithm="HS256")


def log_in(db, username: str, password: str) -> dict:
    """Return a token, or raise 401 with the same message for every kind of failure."""
    # FOR UPDATE makes tries on one account wait for each other, so parallel guesses are all counted.
    user = first(db, "SELECT username, password_hash, role, is_active, COALESCE(locked_until > NOW(), 0) AS locked "
                     "FROM app_user WHERE username = %s FOR UPDATE", (username,))
    right = check_password(password, user["password_hash"] if user else NOBODY)
    if user and right and user["is_active"] and not user["locked"]:
        change(db, "UPDATE app_user SET failed_logins = 0, locked_until = NULL WHERE username = %s", (username,))
        audit(db, user["username"], "login")
        db.commit()
        return {"token": make_token(user["username"]), "username": user["username"], "role": user["role"]}

    if user and not right and not user["locked"]:
        change(db, "UPDATE app_user SET "
                   "locked_until = IF(failed_logins + 1 >= %s, NOW() + INTERVAL %s MINUTE, NULL), "
                   "failed_logins = IF(failed_logins + 1 >= %s, 0, failed_logins + 1) WHERE username = %s",
               (MAX_FAILED, LOCK_MINUTES, MAX_FAILED, username))
    # An unknown name is not saved: people sometimes type their password in the name box.
    audit(db, user["username"] if user else "(unknown)", "login_failed",
          detail="account is locked" if user and user["locked"] else "")
    db.commit()
    raise HTTPException(401, LOGIN_FAILED)


def current_user(given: HTTPAuthorizationCredentials | None = Depends(HTTPBearer(auto_error=False)),
                 db=Depends(get_db)) -> dict:
    """Every route except /login and /health needs this."""
    please = HTTPException(401, "Please log in again.")
    if not given:
        raise please
    try:
        token = jwt.decode(given.credentials, app_secret(), algorithms=["HS256"],
                           options={"require": ["exp", "sub"]})
    except jwt.InvalidTokenError:
        raise please from None
    # The role is read from MySQL each time, so a removed user or a changed role counts at once.
    user = first(db, "SELECT username, role FROM app_user WHERE username = %s AND is_active", (token["sub"],))
    if not user:
        raise please
    return user


def manager_only(user=Depends(current_user), db=Depends(get_db)) -> dict:
    if user["role"] != "manager":
        audit(db, user["username"], "refused", detail="manager page")
        db.commit()
        raise HTTPException(403, "Only managers can see this.")
    return user
