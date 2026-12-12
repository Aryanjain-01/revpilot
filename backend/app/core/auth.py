"""Operator-issued, expiring user credentials. Persist only the token digest."""
import hashlib
import secrets
from enum import Enum

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.orm import Session

from .db import database

bearer = HTTPBearer(auto_error=False)


class Role(str, Enum):
    Owner = "Owner"
    Admin = "Admin"
    Accountant = "Accountant"
    Sales = "Sales"
    Inventory = "Inventory"
    Viewer = "Viewer"


rights = {
    Role.Owner: {"read", "settings", "members", "period", "journal", "stock", "sales", "audit"},
    Role.Admin: {"read", "settings", "members", "period", "journal", "stock", "sales", "audit"},
    Role.Accountant: {"read", "journal", "period", "audit"},
    Role.Sales: {"read", "sales"},
    Role.Inventory: {"read", "stock"},
    Role.Viewer: {"read"},
}


def issue(db, email):
    user = db.scalar(text("""INSERT INTO app_user(email) VALUES (:email)
        ON CONFLICT(email) DO UPDATE SET email=excluded.email RETURNING id"""), {"email": email.lower()})
    token = secrets.token_urlsafe(48)
    db.execute(text("""INSERT INTO user_credential VALUES (:digest,:user,now()+interval '12 hours')"""),
               {"digest": digest(token), "user": user})
    return token


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def identity(credentials: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(database)):
    user = credentials and db.scalar(text("""SELECT user_id FROM user_credential
        WHERE digest=:digest AND expires_at>now()"""), {"digest": digest(credentials.credentials)})
    if not user:
        raise HTTPException(401, "Sign in required", headers={"WWW-Authenticate": "Bearer"})
    return user


def authorize(db, user, company, permission):
    role = db.scalar(text("""SELECT role FROM membership WHERE company_id=:c AND user_id=:u FOR SHARE"""),
                     {"c": company, "u": user})
    if not role:
        raise HTTPException(404, "Company unavailable")
    if permission not in rights[Role(role)]:
        raise HTTPException(403, "Insufficient permission")
    return Role(role)
