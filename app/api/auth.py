"""
PropDesk OS — Endpoints de autenticação.
"""

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, status

from app.core.database import get_db
from app.core.security import create_access_token, hash_password, verify_password
from app.models.schemas import TokenResponse, UserCreate, UserLogin, UserOut

router = APIRouter(prefix="/api/v1/auth", tags=["Auth"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(payload: UserCreate, db: asyncpg.Connection = Depends(get_db)):
    existing = await db.fetchrow(
        "SELECT id FROM users WHERE username = $1 OR email = $2",
        payload.username,
        payload.email,
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Usuário ou e-mail já cadastrado",
        )

    hashed = hash_password(payload.password)
    row = await db.fetchrow(
        """
        INSERT INTO users (username, email, password_hash, full_name, role)
        VALUES ($1, $2, $3, $4, $5)
        RETURNING id, username, email, full_name, role, is_active, created_at
        """,
        payload.username,
        payload.email,
        hashed,
        payload.full_name,
        payload.role.value,
    )
    return dict(row)


@router.post("/login", response_model=TokenResponse)
async def login(payload: UserLogin, db: asyncpg.Connection = Depends(get_db)):
    user = await db.fetchrow(
        "SELECT id, username, password_hash, role, is_active FROM users WHERE username = $1",
        payload.username,
    )
    if user is None or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciais inválidas",
        )
    if not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Conta desativada",
        )

    token = create_access_token({"sub": str(user["id"]), "role": user["role"]})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user_id": user["id"],
        "username": user["username"],
        "role": user["role"],
    }
