import hashlib
from datetime import datetime, timezone
import httpx
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from app.core.config import settings
from app.database.session import get_db
from app.models.records import GuestSession

bearer = HTTPBearer(auto_error=False)

def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

async def current_user(credentials: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(get_db)):
    if not credentials:
        raise HTTPException(status_code=401, detail="Continue with your name and email to start a MentorSpeak session.")
    if settings.supabase_url and settings.supabase_anon_key:
        try:
            async with httpx.AsyncClient(timeout=8) as client:
                response = await client.get(f"{settings.supabase_url.rstrip('/')}/auth/v1/user", headers={"apikey": settings.supabase_anon_key, "Authorization": f"Bearer {credentials.credentials}"})
            if response.status_code != 200:
                raise HTTPException(status_code=401, detail="Your session is invalid or expired. Please continue again.")
            user = response.json()
            if not user.get("id"):
                raise HTTPException(status_code=401, detail="Supabase returned an invalid user session.")
            return {"id": user["id"], "email": user.get("email"), "is_anonymous": bool(user.get("is_anonymous"))}
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=503, detail="Could not verify your session with Supabase.") from exc
    if settings.app_env.lower() == "production":
        raise HTTPException(status_code=503, detail="Configure Supabase anonymous authentication for production sessions.")
    guest = db.query(GuestSession).filter_by(token_hash=token_hash(credentials.credentials)).first()
    if not guest:
        raise HTTPException(status_code=401, detail="Your local session is invalid. Continue to start a new private space.")
    expires_at = guest.expires_at.replace(tzinfo=timezone.utc) if guest.expires_at.tzinfo is None else guest.expires_at.astimezone(timezone.utc)
    if expires_at <= datetime.now(timezone.utc):
        db.delete(guest);db.commit()
        raise HTTPException(status_code=401, detail="Your local session expired. Continue to start a new private space.")
    return {"id": guest.user_id, "email": None, "is_anonymous": True, "local": True}
