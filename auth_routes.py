import json
import os

import httpx
import firebase_admin
from firebase_admin import credentials, auth as firebase_auth
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr

router = APIRouter(prefix="/auth", tags=["auth"])

# ── Firebase Admin init ───────────────────────────────────────────────────────

def _init_firebase():
    if firebase_admin._apps:
        return
    sa_env = os.environ.get("FIREBASE_SA")
    if sa_env:
        cred = credentials.Certificate(json.loads(sa_env))
    else:
        from config import FIREBASE_CREDENTIALS
        cred = credentials.Certificate(os.path.abspath(FIREBASE_CREDENTIALS))
    firebase_admin.initialize_app(cred)

_init_firebase()

# ── Helpers ───────────────────────────────────────────────────────────────────

_bearer = HTTPBearer()
_FIREBASE_REST = "https://identitytoolkit.googleapis.com/v1/accounts"

def _api_key() -> str:
    from config import FIREBASE_WEB_API_KEY
    return FIREBASE_WEB_API_KEY

async def verify_token(
    token: HTTPAuthorizationCredentials = Depends(_bearer),
) -> dict:
    try:
        return firebase_auth.verify_id_token(token.credentials)
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

# ── Request schemas ───────────────────────────────────────────────────────────

class AuthRequest(BaseModel):
    email: EmailStr
    password: str

# ── Routes ────────────────────────────────────────────────────────────────────

@router.post("/signup")
async def signup(body: AuthRequest):
    try:
        user = firebase_auth.create_user(email=body.email, password=body.password)
    except firebase_auth.EmailAlreadyExistsError:
        raise HTTPException(status_code=409, detail="Email already registered")
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{_FIREBASE_REST}:signInWithPassword?key={_api_key()}",
            json={"email": body.email, "password": body.password, "returnSecureToken": True},
        )

    if resp.status_code != 200:
        raise HTTPException(status_code=400, detail=resp.json().get("error", {}).get("message", "Signup failed"))

    data = resp.json()
    return {
        "uid":          user.uid,
        "email":        user.email,
        "idToken":      data["idToken"],
        "refreshToken": data["refreshToken"],
        "expiresIn":    data["expiresIn"],
    }


@router.post("/login")
async def login(body: AuthRequest):
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{_FIREBASE_REST}:signInWithPassword?key={_api_key()}",
            json={"email": body.email, "password": body.password, "returnSecureToken": True},
        )

    if resp.status_code != 200:
        err = resp.json().get("error", {}).get("message", "Invalid credentials")
        raise HTTPException(status_code=401, detail=err)

    data = resp.json()
    return {
        "uid":          data["localId"],
        "email":        data["email"],
        "idToken":      data["idToken"],
        "refreshToken": data["refreshToken"],
        "expiresIn":    data["expiresIn"],
    }


@router.post("/refresh")
async def refresh_token(refresh_token: str):
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"https://securetoken.googleapis.com/v1/token?key={_api_key()}",
            json={"grant_type": "refresh_token", "refresh_token": refresh_token},
        )

    if resp.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    data = resp.json()
    return {
        "idToken":      data["id_token"],
        "refreshToken": data["refresh_token"],
        "expiresIn":    data["expires_in"],
    }


@router.post("/logout")
async def logout(user: dict = Depends(verify_token)):
    try:
        firebase_auth.revoke_refresh_tokens(user["uid"])
        return {"message": "Logged out successfully"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/me")
async def me(user: dict = Depends(verify_token)):
    return {
        "uid":            user.get("uid"),
        "email":          user.get("email"),
        "email_verified": user.get("email_verified", False),
        "name":           user.get("name"),
    }
