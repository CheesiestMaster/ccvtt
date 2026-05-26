# scripts/generate_bot_token.py
import os
import hashlib
import jwt
from datetime import datetime, timezone
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from models import JWTToken

load_dotenv()

BOT_ID = 1395053911944990842
EXPIRY = datetime(9999, 12, 31, 23, 59, 59, tzinfo=timezone.utc)

payload = {
    "sub": str(BOT_ID),
    "is_admin": False,
    "is_bot": True,
    "exp": EXPIRY,
}

token = jwt.encode(payload, os.environ["JWT_SECRET"], algorithm="HS256")

engine = create_engine(os.environ["ALEMBIC_DATABASE_URL"])
with Session(engine) as session:
    session.add(JWTToken(
        user_id=BOT_ID,
        ip_hash=hashlib.sha256(b"127.0.0.1").hexdigest(),
        expires_at=EXPIRY,
        token=token,
    ))
    session.commit()

print(token)