"""Company-scoped write contracts. Call inside a single database transaction."""
import json
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from .auth import authorize


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Line(Input):
    reference: str = Field(min_length=1, max_length=100)
    value: Annotated[Decimal, Field(max_digits=19, decimal_places=3, allow_inf_nan=False)]


def audit(db, company, user, action, **details):
    db.execute(text("""INSERT INTO audit_event(company_id,actor_id,action,detail)
        VALUES(:c,:u,:action,CAST(:detail AS jsonb))"""),
        {"c": company, "u": user, "action": action, "detail": json.dumps(details, default=str)})


def open_period(db, company, year):
    locked = db.scalar(text("SELECT locked FROM fiscal_year WHERE company_id=:c AND year=:y FOR SHARE"),
                       {"c": company, "y": year})
    if locked is None or locked:
        raise HTTPException(409, "Financial year missing or locked")


def allocate(db, company, year, kind):
    open_period(db, company, year)
    return db.scalar(text("""INSERT INTO doc_number VALUES (:c,:y,:kind,1)
        ON CONFLICT(company_id,year,kind) DO UPDATE SET last_number=doc_number.last_number+1
        RETURNING last_number"""), {"c": company, "y": year, "kind": kind})


def post(db, company: UUID, user: UUID, kind: Literal["journal", "movement"], day: date,
         lines: list[Line], reverses: UUID | None = None):
    if kind not in {"journal", "movement"}:
        raise ValueError("Unsupported posting kind")
    authorize(db, user, company, "journal" if kind == "journal" else "stock")
    if not lines or any(line.value == 0 for line in lines):
        raise ValueError("A posting requires non-zero lines")
    if kind == "journal" and (len({line.reference for line in lines}) < 2 or
                              any(line.value != line.value.quantize(Decimal(".01")) for line in lines) or
                              sum(line.value for line in lines) != 0):
        raise ValueError("A journal must balance across accounts in whole paise")
    year = day.year - (day.month < 4)
    number = allocate(db, company, year, kind)
    entry = db.scalar(text("""INSERT INTO posted_event(company_id,year,posted_on,kind,number,lines,reverses,actor_id)
        VALUES(:c,:y,:day,:kind,:num,CAST(:lines AS jsonb),:rev,:u) RETURNING id"""),
        {"c": company, "y": year, "day": day, "kind": kind, "num": number, "rev": reverses, "u": user,
         "lines": json.dumps([line.model_dump(mode="json") for line in lines])})
    audit(db, company, user, "post." + kind, id=entry, number=number, reverses=reverses)
    return entry


def reverse(db, company, user, entry, day):
    authorize(db, user, company, "read")
    original = db.execute(text("SELECT kind,lines FROM posted_event WHERE company_id=:c AND id=:id"),
                          {"c": company, "id": entry}).mappings().one_or_none()
    if not original:
        raise HTTPException(404, "Posting unavailable")
    lines = [Line(reference=row["reference"], value=-Decimal(row["value"])) for row in original["lines"]]
    return post(db, company, user, original["kind"], day, lines, entry)
