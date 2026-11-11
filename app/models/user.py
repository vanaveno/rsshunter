"""
user.py — správa uživatelů a přihlašování (API verze pro Vue).
"""

import os
from datetime import datetime, timedelta
from typing import Optional

import bcrypt
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from pydantic import BaseModel

# ═══════════════════════════════════════════════════════════
# KONFIGURACE JWT
# ═══════════════════════════════════════════════════════════
SECRET_KEY = os.environ.get("JWT_SECRET")
if not SECRET_KEY:
    raise RuntimeError("Chybí JWT_SECRET v prostředí (.env)")

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 dní

router = APIRouter()
security = HTTPBearer()


# ═══════════════════════════════════════════════════════════
# PYDANTIC MODELY
# ═══════════════════════════════════════════════════════════

class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


class UserResponse(BaseModel):
    id: int
    name: Optional[str]
    lastname: Optional[str]
    email: str
    role: str


# ═══════════════════════════════════════════════════════════
# DB POMOCNÍCI
# ═══════════════════════════════════════════════════════════

async def get_user_by_email(conn, email: str):
    row = await conn.fetchrow(
        "SELECT id, name, lastname, email, password, role FROM users WHERE email = $1",
        email,
    )
    return dict(row) if row else None


async def get_user_by_id(conn, user_id: int):
    row = await conn.fetchrow(
        "SELECT id, name, lastname, email, role FROM users WHERE id = $1",
        user_id,
    )
    return dict(row) if row else None


# ═══════════════════════════════════════════════════════════
# JWT DEPENDENCY
# ═══════════════════════════════════════════════════════════

async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
):
    """Ověří JWT token a existenci uživatele v DB."""
    token = credentials.credentials
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Neplatný token")
    except JWTError:
        raise HTTPException(status_code=401, detail="Neplatný nebo expirovaný token")

    db = request.state.db
    user = await get_user_by_id(db, int(user_id))
    if not user:
        raise HTTPException(status_code=401, detail="Uživatel neexistuje")

    return user  # dict s id, name, lastname, email, role


# ═══════════════════════════════════════════════════════════
# LOGIN
# ═══════════════════════════════════════════════════════════

@router.post("/api/login", response_model=TokenResponse)
async def post_login(payload: LoginRequest, request: Request):
    db = request.state.db
    user = await get_user_by_email(db, payload.email)

    if not user or not user["password"]:
        raise HTTPException(status_code=401, detail="Špatné přihlašovací údaje")

    if not bcrypt.checkpw(
        payload.password.encode("utf-8"),
        user["password"].encode("utf-8"),
    ):
        raise HTTPException(status_code=401, detail="Špatné přihlašovací údaje")

    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    token = jwt.encode({"sub": str(user["id"]), "exp": expire}, SECRET_KEY, algorithm=ALGORITHM)

    del user["password"]
    return {"access_token": token, "token_type": "bearer", "user": user}


# ═══════════════════════════════════════════════════════════
# VÝPIS UŽIVATELŮ (chráněno)
# ═══════════════════════════════════════════════════════════

@router.get("/api/users")
async def get_users(request: Request, current_user=Depends(get_current_user)):
    db = request.state.db
    rows = await db.fetch("SELECT id, name, lastname, email, role FROM users ORDER BY id")
    return [dict(r) for r in rows]


def get_router():
    return router