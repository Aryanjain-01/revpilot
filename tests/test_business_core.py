"""Integration tests against an explicitly supplied migrated, disposable PostgreSQL database."""
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.main import app
from backend.app.core.auth import issue
from backend.app.core.db import engine
from backend.app.core.service import Line, post, reverse

client = TestClient(app)
root = "/api/core"
pytestmark = pytest.mark.skipif(not os.getenv("LEDGERHEART_TEST_DATABASE_URL"), reason="Requires disposable PostgreSQL")


@pytest.fixture
def setup(monkeypatch):
    monkeypatch.setenv("LEDGERHEART_DATABASE_URL", os.environ["LEDGERHEART_TEST_DATABASE_URL"])
    def credential():
        email = str(uuid4()) + "@example.test"
        with Session(engine()) as db, db.begin():
            token = issue(db, email)
            user = db.scalar(text("SELECT id FROM app_user WHERE email=:e"), {"e": email})
        return user, email, {"Authorization": "Bearer " + token}
    owner, _, headers = credential()
    org = client.post(root + "/organizations", json={"name": "Test organization"}, headers=headers).json()["id"]
    company = client.post(f"{root}/organizations/{org}/companies", json={"name": "Test company"}, headers=headers).json()["id"]
    path = root + "/companies/" + company
    assert client.post(path + "/years", json={"year": 2041}, headers=headers).status_code == 201
    return owner, headers, company, path, credential


def test_company_access_and_revocation(setup):
    _, headers, company, path, credential = setup
    _, email, guest = credential()
    assert client.get(root + "/companies").status_code == 401
    assert client.get(path + "/years", headers=guest).status_code == 404
    assert client.post(path + "/numbers", json={"kind":"sales","year":2041}, headers=guest).status_code == 404
    assert client.get(root + "/companies", headers=guest).json() == []
    assert client.put(path + "/members", headers=headers, json={"email":email,"role":"Viewer"}).status_code == 200
    assert client.get(root + "/companies", headers=guest).json()[0]["id"] == company
    assert client.post(path + "/numbers", json={"kind":"sales","year":2041}, headers=guest).status_code == 403
    from tools.data_loader import get_sales_data
    from tools.home_intelligence import briefing
    with pytest.raises(PermissionError):
        get_sales_data()
    with pytest.raises(PermissionError):
        briefing("retail-demo", 2023, 0)
    assert client.get("/overview", headers=guest).status_code == 404
    assert client.post("/query", headers=guest, json={"question":"Revenue?"}).status_code == 404
    assert client.delete(root + "/session", headers=guest).status_code == 204
    assert client.get(root + "/companies", headers=guest).status_code == 401


def test_concurrent_numbers_and_lock(setup):
    _, headers, _, path, _ = setup
    def reserve(_):
        response = client.post(path + "/numbers", headers=headers, json={"year":2041,"kind":"sales"})
        assert response.status_code == 201, response.text
        return response.json()["number"]
    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sorted(pool.map(reserve, range(24))) == list(range(1,25))
    period = next(y for y in client.get(path + "/years", headers=headers).json() if y["year"] == 2041)
    assert (period["start"], period["end"]) == ("2041-04-01","2042-03-31")
    assert client.put(path + "/years/2041/lock", headers=headers, json={"locked":True}).status_code == 200
    assert client.post(path + "/numbers", headers=headers, json={"year":2041,"kind":"sales"}).status_code == 409
    assert len(client.get(path + "/audit?limit=5", headers=headers).json()) == 5


def test_posting_and_reversals(setup):
    owner, _, company, _, _ = setup
    with Session(engine()) as db, db.begin():
        lines = [Line(reference="cash",value="12.34"),Line(reference="sales",value="-12.34")]
        original = post(db,company,owner,"journal",date(2041,4,1),lines)
        reverse(db,company,owner,original,date(2042,3,31))
        with pytest.raises(ValueError):
            post(db,company,owner,"journal",date(2041,4,1),lines[:1])
        movement = post(db,company,owner,"movement",date(2041,4,1),[Line(reference="SKU-1",value="1.250")])
        reverse(db,company,owner,movement,date(2041,4,2))
    with pytest.raises(IntegrityError), Session(engine()) as db, db.begin():
        reverse(db,company,owner,original,date(2041,4,2))
    for table in ("posted_event","audit_event"):
        with pytest.raises(IntegrityError), Session(engine()) as db, db.begin():
            db.execute(text(f"DELETE FROM {table} WHERE company_id=:id"),{"id":company})


@pytest.mark.parametrize(("role", "allowed", "denied"), [
    ("Admin", "journal", None), ("Accountant", "journal", "stock"),
    ("Sales", "sales", "stock"), ("Inventory", "stock", "sales"), ("Viewer", None, "journal")
])
def test_role_permissions_are_company_specific(setup, role, allowed, denied):
    _, headers, _, path, credential = setup
    _, email, member = credential()
    assert client.put(path + "/members", headers=headers, json={"email":email,"role":role}).status_code == 200
    if allowed:
        assert client.post(path + "/numbers", headers=member, json={"kind":allowed,"year":2041}).status_code == 201
    if denied:
        assert client.post(path + "/numbers", headers=member, json={"kind":denied,"year":2041}).status_code == 403
    assert client.put(path + "/members", headers=member, json={"email":email,"role":"Owner"}).status_code == 403
    other_org = client.post(root + "/organizations", headers=headers, json={"name":"Other"}).json()["id"]
    other = client.post(f"{root}/organizations/{other_org}/companies", headers=headers, json={"name":"Other"}).json()["id"]
    assert client.get(f"{root}/companies/{other}/settings", headers=member).status_code == 404
    assert client.post(f"{root}/companies/{other}/numbers", headers=member, json={"kind":"sales","year":2041}).status_code == 404


def test_expired_session_and_locked_posting(setup):
    owner, headers, company, path, credential = setup
    _, _, expired = credential()
    from backend.app.core.auth import digest
    from fastapi import HTTPException
    with Session(engine()) as db, db.begin():
        db.execute(text("UPDATE user_credential SET expires_at=now() WHERE digest=:d"),
                   {"d":digest(expired["Authorization"].split()[1])})
    assert client.get(root + "/companies", headers=expired).status_code == 401
    assert client.put(path + "/years/2041/lock", headers=headers, json={"locked":True}).status_code == 200
    with pytest.raises(HTTPException) as error, Session(engine()) as db, db.begin():
        post(db,company,owner,"movement",date(2042,3,31),[Line(reference="SKU",value="2.500")])
    assert error.value.status_code == 409
