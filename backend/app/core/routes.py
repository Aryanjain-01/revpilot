from datetime import datetime
from typing import Annotated, Literal
from fastapi.security import HTTPAuthorizationCredentials
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from .auth import Role, authorize, bearer, digest, identity
from .db import database
from .service import Input, allocate, audit

router = APIRouter(prefix="/api/core", tags=["Company infrastructure"])
DB = Annotated[Session, Depends(database)]
User = Annotated[UUID, Depends(identity)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]
Year = Annotated[int, Field(ge=1900, le=2200)]


class Named(Input):
    name: str = Field(min_length=1, max_length=160)


class Grant(Input):
    email: str = Field(min_length=3, max_length=254)
    role: Role


class Fiscal(Input):
    year: Year


class Lock(Input):
    locked: bool


class Settings(Named):
    locale: Literal["en-IN", "hi-IN"]
    timezone: Literal["Asia/Kolkata"]


class Number(Fiscal):
    kind: Literal["sales", "stock", "journal"]


def rows(db, sql, **params):
    return [dict(row) for row in db.execute(text(sql), params).mappings()]


@router.post("/organizations", status_code=201)
def organization(body: Named, db: DB, user: User):
    return {"id": db.scalar(text("INSERT INTO organization(name,owner_id) VALUES(:n,:u) RETURNING id"),
                            {"n": body.name, "u": user})}


@router.get("/organizations")
def organizations(db: DB, user: User, limit: Limit = 50, offset: Offset = 0):
    return rows(db, """SELECT id,name FROM organization o WHERE owner_id=:u OR EXISTS
        (SELECT 1 FROM company c JOIN membership m ON m.company_id=c.id WHERE c.organization_id=o.id AND m.user_id=:u)
        ORDER BY name,id LIMIT :limit OFFSET :offset""", u=user, limit=limit, offset=offset)


@router.post("/organizations/{organization_id}/companies", status_code=201)
def create_company(organization_id: UUID, body: Named, db: DB, user: User):
    if not db.scalar(text("SELECT 1 FROM organization WHERE id=:o AND owner_id=:u"), {"o": organization_id, "u": user}):
        raise HTTPException(404, "Organization unavailable")
    company = db.scalar(text("INSERT INTO company(name,organization_id) VALUES(:n,:o) RETURNING id"),
                        {"n": body.name, "o": organization_id})
    db.execute(text("INSERT INTO membership VALUES(:c,:u,'Owner')"), {"c": company, "u": user})
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    year = today.year - (today.month < 4)
    db.execute(text("INSERT INTO fiscal_year(company_id,year) VALUES(:c,:y)"), {"c": company, "y": year})
    audit(db, company, user, "company.created", year=year)
    return {"id": company}


@router.get("/companies")
def companies(db: DB, user: User, limit: Limit = 50, offset: Offset = 0):
    return rows(db, """SELECT c.id,c.name,c.organization_id,m.role FROM company c JOIN membership m ON m.company_id=c.id
        WHERE m.user_id=:u ORDER BY c.name,c.id LIMIT :limit OFFSET :offset""", u=user, limit=limit, offset=offset)


@router.get("/companies/{company_id}/members")
def members(company_id: UUID, db: DB, user: User, limit: Limit = 50, offset: Offset = 0):
    authorize(db, user, company_id, "members")
    return rows(db, """SELECT u.id,u.email,m.role FROM membership m JOIN app_user u ON u.id=m.user_id
        WHERE m.company_id=:c ORDER BY u.email LIMIT :limit OFFSET :offset""", c=company_id, limit=limit, offset=offset)


@router.put("/companies/{company_id}/members")
def set_member(company_id: UUID, body: Grant, db: DB, user: User):
    # Acquire the same company lock before any membership row locks in both write paths.
    db.execute(text("""SELECT c.id FROM company c WHERE c.id=:c AND EXISTS
        (SELECT 1 FROM membership WHERE company_id=c.id AND user_id=:u AND role IN ('Admin','Owner'))
        FOR NO KEY UPDATE"""), {"c": company_id, "u": user})
    actor = authorize(db, user, company_id, "members")
    target = db.scalar(text("SELECT id FROM app_user WHERE email=:e"), {"e": body.email.lower()})
    if not target:
        raise HTTPException(404, "User unavailable")
    args = {"c": company_id, "u": target, "role": body.role.value}
    old = db.scalar(text("SELECT role FROM membership WHERE company_id=:c AND user_id=:u"), args)
    if old == "Owner" or body.role == Role.Owner or (actor != Role.Owner and (old == "Admin" or body.role == Role.Admin)):
        raise HTTPException(403, "Protected role")
    db.execute(text("""INSERT INTO membership VALUES(:c,:u,:role) ON CONFLICT(company_id,user_id)
        DO UPDATE SET role=excluded.role"""), args)
    audit(db, company_id, user, "membership.set", member=target, role=body.role)
    return {"role": body.role}


@router.get("/companies/{company_id}/years")
def years(company_id: UUID, db: DB, user: User, limit: Limit = 50, offset: Offset = 0):
    authorize(db, user, company_id, "read")
    return rows(db, """SELECT year,locked,make_date(year,4,1) AS start,make_date(year+1,3,31) AS "end"
        FROM fiscal_year WHERE company_id=:c ORDER BY year DESC LIMIT :limit OFFSET :offset""",
        c=company_id, limit=limit, offset=offset)


@router.post("/companies/{company_id}/years", status_code=201)
def create_year(company_id: UUID, body: Fiscal, db: DB, user: User):
    authorize(db, user, company_id, "period")
    db.execute(text("INSERT INTO fiscal_year(company_id,year) VALUES(:c,:y)"), {"c": company_id, "y": body.year})
    audit(db, company_id, user, "year.created", year=body.year)
    return body


@router.put("/companies/{company_id}/years/{year}/lock")
def lock_year(company_id: UUID, year: int, body: Lock, db: DB, user: User):
    authorize(db, user, company_id, "period" if body.locked else "settings")
    changed = db.execute(text("UPDATE fiscal_year SET locked=:l WHERE company_id=:c AND year=:y"),
                         {"c": company_id, "y": year, "l": body.locked})
    if not changed.rowcount:
        raise HTTPException(404, "Financial year unavailable")
    audit(db, company_id, user, "year.lock", year=year, locked=body.locked)
    return body


@router.get("/companies/{company_id}/settings")
def get_settings(company_id: UUID, db: DB, user: User):
    authorize(db, user, company_id, "read")
    return rows(db, "SELECT name,locale,timezone FROM company WHERE id=:c", c=company_id)[0]


@router.put("/companies/{company_id}/settings")
def settings(company_id: UUID, body: Settings, db: DB, user: User):
    authorize(db, user, company_id, "settings")
    db.execute(text("UPDATE company SET name=:name,locale=:locale,timezone=:timezone WHERE id=:c"),
               {**body.model_dump(), "c": company_id})
    audit(db, company_id, user, "settings.updated", **body.model_dump())
    return body


@router.post("/companies/{company_id}/numbers", status_code=201)
def next_number(company_id: UUID, body: Number, db: DB, user: User):
    authorize(db, user, company_id, body.kind)
    number = allocate(db, company_id, body.year, body.kind)
    audit(db, company_id, user, "number.reserved", **body.model_dump(), number=number)
    return {"year": body.year, "kind": body.kind, "number": number}


@router.get("/companies/{company_id}/audit")
def events(company_id: UUID, db: DB, user: User, limit: Limit = 50, offset: Offset = 0):
    authorize(db, user, company_id, "audit")
    return rows(db, """SELECT id,actor_id,occurred_at,action,detail FROM audit_event WHERE company_id=:c
        ORDER BY id DESC LIMIT :limit OFFSET :offset""", c=company_id, limit=limit, offset=offset)


@router.delete("/companies/{company_id}/members/{member_id}", status_code=204)
def remove_member(company_id: UUID, member_id: UUID, db: DB, user: User):
    db.execute(text("""SELECT c.id FROM company c WHERE c.id=:c AND EXISTS
        (SELECT 1 FROM membership WHERE company_id=c.id AND user_id=:u AND role IN ('Admin','Owner'))
        FOR NO KEY UPDATE"""), {"c": company_id, "u": user})
    role = authorize(db, user, company_id, "members")
    allowed = ["Viewer", "Sales", "Inventory", "Accountant"]
    if role == Role.Owner:
        allowed.append("Admin")
    removed = db.execute(text("""DELETE FROM membership WHERE company_id=:c AND user_id=:u
        AND role=ANY(:roles)"""), {"c": company_id, "u": member_id, "roles": allowed})
    if not removed.rowcount:
        raise HTTPException(404, "Removable membership unavailable")
    audit(db, company_id, user, "membership.removed", member=member_id)


@router.delete("/session", status_code=204)
def logout(db: DB, user: User, credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    db.execute(text("DELETE FROM user_credential WHERE digest=:d AND user_id=:u"),
               {"d": digest(credentials.credentials), "u": user})
