import csv
import io
import json
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from pydantic import Field, ValidationError
from sqlalchemy import text

from backend.app.core.auth import authorize, rights
from backend.app.core.routes import DB, Limit, Offset, User
from backend.app.core.service import Input, audit

from .models import models, permissions, references

router = APIRouter(
    prefix="/api/core/companies/{company}/masters", tags=["Business masters"]
)


def access(db, user, company, kind, write=False):
    if kind not in models:
        raise HTTPException(404, "Unknown master type")
    if write:
        # Serialize master changes before validating references, hierarchy and uniqueness.
        db.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key,0))"),
            {"key": str(company)},
        )
    return authorize(
        db, user, company, permissions.get(kind, "stock") if write else "read"
    )


def record(db, company, kind, code):
    return (
        db.execute(
            text("""SELECT code,name,fields,archived FROM business_master
        WHERE company_id=:c AND kind=:k AND code=:v"""),
            {"c": company, "k": kind, "v": code},
        )
        .mappings()
        .first()
    )


def public(row):
    return {"code": row.code, "name": row.name, **row.fields, "archived": row.archived}


def save(db, user, company, kind, payload, editing=None):
    try:
        values = (
            models[kind]
            .model_validate(payload)
            .model_dump(mode="json", exclude_none=True)
        )
    except ValidationError as exc:
        raise HTTPException(
            422,
            "; ".join(
                f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()
            ),
        ) from None
    code, name = values.pop("code"), values.pop("name")
    params = {"c": company, "k": kind, "v": code, "n": name, "data": json.dumps(values)}
    old = record(db, company, kind, code)
    if editing is not None and editing != code:
        raise HTTPException(422, "Record codes are immutable")
    if editing and not old:
        raise HTTPException(404, "Record unavailable")
    if old and (not editing or old.archived):
        raise HTTPException(409, "Code already exists or record is archived")
    for field, target in references.items():
        if field not in values:
            continue
        linked = record(db, company, target, values[field])
        if not linked or linked.archived:
            raise HTTPException(
                422, f"{field}: choose an active {target} code in this company"
            )
    if kind == "accounts":
        parent = values.get("parent")
        while parent:
            if parent == code:
                raise HTTPException(422, "Circular account hierarchy")
            ancestor = record(db, company, kind, parent)
            if ancestor.fields["account_type"] != values["account_type"]:
                raise HTTPException(422, "Parent account type must match")
            parent = ancestor.fields.get("parent")
        if (
            old
            and old.fields["account_type"] != values["account_type"]
            and used(db, params)
        ):
            raise HTTPException(409, "Referenced account type cannot change")
    if kind == "conversions" and values["from_unit"] == values["to_unit"]:
        raise HTTPException(422, "Conversion units must differ")
    if old:
        db.execute(
            text(
                "UPDATE business_master SET name=:n,fields=CAST(:data AS jsonb) WHERE company_id=:c AND kind=:k AND code=:v"
            ),
            params,
        )
        db.execute(
            text("DELETE FROM master_link WHERE company_id=:c AND kind=:k AND code=:v"),
            params,
        )
    else:
        db.execute(
            text(
                "INSERT INTO business_master(company_id,kind,code,name,fields) VALUES(:c,:k,:v,:n,CAST(:data AS jsonb))"
            ),
            params,
        )
    for field, target in references.items():
        if field in values:
            db.execute(
                text("INSERT INTO master_link VALUES(:c,:k,:v,:f,:target,:value)"),
                {**params, "f": field, "target": target, "value": values[field]},
            )
    audit(
        db,
        company,
        user,
        "master.updated" if old else "master.created",
        kind=kind,
        code=code,
    )
    return {"code": code, "name": name, **values, "archived": False}


def used(db, params):
    return db.scalar(
        text(
            "SELECT 1 FROM master_link WHERE company_id=:c AND target_kind=:k AND target_code=:v LIMIT 1"
        ),
        params,
    )


@router.get("")
def catalog(company: UUID, db: DB, user: User):
    role = authorize(db, user, company, "read")
    return {
        k: {
            "fields": list(model.model_fields),
            "required": [f for f, v in model.model_fields.items() if v.is_required()],
            "references": {
                f: t for f, t in references.items() if f in model.model_fields
            },
            "can_write": permissions.get(k, "stock") in rights[role],
        }
        for k, model in models.items()
    }


def query(db, company, kind, q, status, sort, direction, limit=None, offset=0):
    column = {"name": "name", "code": "code"}[sort]
    order = {"asc": "ASC", "desc": "DESC"}[direction]
    stmt = f"""SELECT code,name,fields,archived FROM business_master WHERE company_id=:c AND kind=:k
        AND (:status='all' OR archived=(:status='archived'))
        AND (strpos(lower(name),lower(:q))>0 OR strpos(lower(code),lower(:q))>0 OR strpos(lower(coalesce(fields->>'sku','')),lower(:q))>0)
        ORDER BY {column} {order},code"""
    if limit is not None:
        stmt += " LIMIT :limit OFFSET :offset"
    return db.execute(
        text(stmt),
        {
            "c": company,
            "k": kind,
            "q": q,
            "status": status,
            "limit": limit,
            "offset": offset,
        },
    ).mappings()


Status = Literal["active", "archived", "all"]
Sort = Literal["name", "code"]
Direction = Literal["asc", "desc"]


@router.get("/{kind}")
def listing(
    company: UUID,
    kind: str,
    db: DB,
    user: User,
    q: str = "",
    status: Status = "active",
    sort: Sort = "name",
    direction: Direction = "asc",
    limit: Limit = 50,
    offset: Offset = 0,
):
    access(db, user, company, kind)
    return [
        public(r)
        for r in query(db, company, kind, q, status, sort, direction, limit, offset)
    ]


@router.post("/{kind}", status_code=201)
def create(company: UUID, kind: str, body: dict, db: DB, user: User):
    access(db, user, company, kind, True)
    return save(db, user, company, kind, body)


@router.get("/{kind}/export")
def export(
    company: UUID,
    kind: str,
    db: DB,
    user: User,
    q: str = "",
    status: Status = "active",
    sort: Sort = "name",
    direction: Direction = "asc",
):
    access(db, user, company, kind)
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=models[kind].model_fields.keys())
    writer.writeheader()
    for row in query(db, company, kind, q, status, sort, direction):
        values = public(row)
        del values["archived"]
        for key, value in values.items():
            cell = (
                json.dumps(value, ensure_ascii=False)
                if isinstance(value, dict)
                else str(value)
            )
            values[key] = (
                "'" + cell
                if cell.startswith(("'", "=", "+", "-", "@", "\t", "\r", "\n"))
                else cell
            )
        writer.writerow(values)
    return Response(
        output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{kind}.csv"'},
    )


class Import(Input):
    csv_text: str = Field(min_length=1, max_length=2_000_000)
    preview: bool = True


@router.post("/{kind}/import")
def bulk(company: UUID, kind: str, body: Import, db: DB, user: User):
    from sqlalchemy.exc import IntegrityError

    access(db, user, company, kind, True)
    reader = csv.DictReader(
        io.StringIO(body.csv_text.lstrip("\ufeff"), newline=""), strict=True
    )
    errors, sample = [], []
    count = 0
    with db.begin_nested() as batch:
        try:
            header = reader.fieldnames or []
            fields = models[kind].model_fields
            if (
                len(set(header)) != len(header)
                or set(header) - fields.keys()
                or any(f not in header for f, v in fields.items() if v.is_required())
            ):
                raise HTTPException(
                    422, "Invalid CSV headers. Use the exported template."
                )
            for count, row in enumerate(reader, 1):
                if count > 2000:
                    raise HTTPException(422, "Import up to 2,000 records at once")
                try:
                    if None in row or None in row.values():
                        raise ValueError("Column count differs from header")
                    values = {
                        k: v[1:]
                        if v.startswith("'")
                        and v[1:].startswith(
                            ("'", "=", "+", "-", "@", "\t", "\r", "\n")
                        )
                        else v
                        for k, v in row.items()
                        if v != ""
                    }
                    if "attributes" in values:
                        values["attributes"] = json.loads(values["attributes"])
                    with db.begin_nested():
                        saved = save(db, user, company, kind, values)
                    if len(sample) < 10:
                        sample.append(saved)
                except (HTTPException, ValueError, IntegrityError) as exc:
                    message = (
                        exc.detail
                        if isinstance(exc, HTTPException)
                        else "Record conflicts with an existing value"
                        if isinstance(exc, IntegrityError)
                        else str(exc)
                    )
                    errors.append({"row": reader.line_num, "message": message})
        except csv.Error as exc:
            errors.append({"row": reader.line_num or 1, "message": str(exc)})
        if not count and not errors:
            errors.append({"row": 1, "message": "CSV has no data rows"})
        if errors or body.preview:
            batch.rollback()
    return {
        "rows": count,
        "sample": sample,
        "errors": errors,
        "imported": count if not errors and not body.preview else 0,
    }


@router.get("/{kind}/records/{code}")
def detail(company: UUID, kind: str, code: str, db: DB, user: User):
    access(db, user, company, kind)
    item = record(db, company, kind, code)
    if not item:
        raise HTTPException(404, "Record unavailable")
    return public(item)


@router.put("/{kind}/records/{code}")
def update(company: UUID, kind: str, code: str, body: dict, db: DB, user: User):
    access(db, user, company, kind, True)
    return save(db, user, company, kind, body, code)


@router.post("/{kind}/records/{code}/archive")
def archive(company: UUID, kind: str, code: str, db: DB, user: User):
    access(db, user, company, kind, True)
    params = {"c": company, "k": kind, "v": code}
    if used(db, params):
        raise HTTPException(409, "Record is referenced by another master")
    changed = db.execute(
        text("""UPDATE business_master SET archived=true WHERE company_id=:c AND kind=:k
        AND code=:v AND NOT archived"""),
        params,
    )
    if not changed.rowcount:
        raise HTTPException(404, "Active record unavailable")
    audit(db, company, user, "master.archived", kind=kind, code=code)
    return {"archived": True}
