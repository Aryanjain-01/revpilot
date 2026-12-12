"""Run against a migrated, disposable LEDGERHEART_TEST_DATABASE_URL."""

from tests import test_business_core as core

client = core.client
pytestmark = core.pytestmark
company_access = core.setup


def test_party_import_is_atomic_and_audited(company_access):
    _, headers, _, path, _ = company_access
    root = path + "/masters/customers"
    data = "code,name,credit_limit\nC1,First,29.95\nC2,Second,-1"

    def upload(csv_text, preview):
        r = client.post(
            root + "/import",
            headers=headers,
            json={"csv_text": csv_text, "preview": preview},
        )
        assert r.status_code == 200, r.text
        return r.json()

    assert upload(data, False)["errors"][0]["row"] == 3
    assert client.get(root, headers=headers).json() == []
    good = data.replace(",-1", ",19.99")
    assert upload(good, True)["sample"][0]["credit_limit"] == "29.95"
    assert client.get(root, headers=headers).json() == []
    assert upload(good, False)["imported"] == 2
    assert (
        client.get(root + "?sort=code&direction=desc&limit=1", headers=headers).json()[
            0
        ]["code"]
        == "C2"
    )
    assert "29.95" in client.get(root + "/export?q=First", headers=headers).text
    assert client.post(root + "/records/C1/archive", headers=headers).status_code == 200
    assert (
        client.get(root + "?status=archived", headers=headers).json()[0]["code"] == "C1"
    )
    logs = client.get(path + "/audit", headers=headers).json()
    assert sum(row["action"] == "master.created" for row in logs) == 2


def test_master_relationships_and_permissions(company_access):
    _, headers, _, path, credential = company_access
    base = path + "/masters/"

    def add(kind, code, **fields):
        return client.post(
            base + kind, headers=headers, json={"code": code, "name": code, **fields}
        )

    for kind in ["brands", "categories", "warehouses"]:
        assert add(kind, "ONE").status_code == 201
    assert add("locations", "L", warehouse="MISSING").status_code == 422
    assert add("locations", "L", warehouse="ONE").status_code == 201
    for code in ["KG", "G"]:
        assert add("units", code, symbol=code).status_code == 201
    assert (
        add(
            "conversions", "KG-G", from_unit="KG", to_unit="G", factor="1000"
        ).status_code
        == 201
    )
    assert add("taxes", "GST", gst_rate_percent="5.5").status_code == 201
    assert (
        add(
            "products",
            "P",
            sku="SKU",
            attributes={"size": "small"},
            tax="GST",
            unit="G",
            brand="ONE",
            category="ONE",
            selling_price="5.29",
            reorder_level="0.005",
        ).status_code
        == 201
    )
    assert add("services", "S", sku="SKU").status_code == 409
    assert add("services", "S", sac="998311").status_code == 201
    assert (
        client.post(base + "brands/records/ONE/archive", headers=headers).status_code
        == 409
    )
    assert add("accounts", "A", account_type="Asset").status_code == 201
    assert add("accounts", "B", account_type="Asset", parent="A").status_code == 201
    assert (
        client.put(
            base + "accounts/records/A",
            headers=headers,
            json={"code": "A", "name": "Cycle", "account_type": "Asset", "parent": "B"},
        ).status_code
        == 422
    )
    _, email, guest = credential()
    assert client.get(base + "products", headers=guest).status_code == 404
    assert (
        client.put(
            path + "/members", headers=headers, json={"email": email, "role": "Sales"}
        ).status_code
        == 200
    )
    assert (
        client.post(
            base + "suppliers", headers=guest, json={"code": "S", "name": "Supplier"}
        ).status_code
        == 403
    )
    assert (
        client.post(
            base + "customers", headers=guest, json={"code": "C", "name": "Customer"}
        ).status_code
        == 201
    )
    org = client.post(
        "/api/core/organizations", headers=headers, json={"name": "Second organization"}
    ).json()["id"]
    other = client.post(
        f"/api/core/organizations/{org}/companies",
        headers=headers,
        json={"name": "Second company"},
    ).json()["id"]
    other_base = f"/api/core/companies/{other}/masters"
    assert (
        client.post(
            other_base + "/products",
            headers=headers,
            json={"code": "P", "name": "Other", "brand": "ONE"},
        ).status_code
        == 422
    )
    assert (
        client.get(other_base + "/products/records/P", headers=headers).status_code
        == 404
    )
