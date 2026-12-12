from datetime import date
from fastapi.testclient import TestClient
from backend.app.main import app
from tools.financial_dashboard import dashboard, period_bounds

client = TestClient(app)


def test_indian_quarters_and_scope():
    start, end = period_bounds(2023, 4)
    assert (start.date(), end.date()) == (date(2024, 1, 1), date(2024, 3, 31))
    assert client.get("/dashboard?year=2023&workspace=other").status_code == 422
    assert client.get("/dashboard?year=2023&quarter=5").status_code == 422


def test_period_and_snapshot():
    full = dashboard(2023, 0)
    quarters = [dashboard(2023, q) for q in range(1, 5)]
    assert round(sum(q.net_sales or 0 for q in quarters), 2) == full.net_sales
    assert round(sum(m.profit for m in full.monthly), 2) == full.gross_profit
    assert full.stock == quarters[2].stock
    assert full.stock.date == date(2023, 12, 31)
    assert len(full.products) == len(full.customers) == 5
    assert quarters[3].net_sales < 0  # January has returns against December sales.
    assert not quarters[3].monthly
    assert all(e.kind == "Return" for e in quarters[3].activity)


def test_empty_period_is_not_a_zero_balance():
    result = client.get("/dashboard?year=2040")
    assert result.status_code == 200
    data = result.json()
    assert data["net_sales"] is None and data["stock"] is None and not data["monthly"]


def test_full_return_reverses_posted_paise(monkeypatch):
    import pandas as pd
    import tools.financial_dashboard as finance

    sale = pd.DataFrame([dict(order_id="A", product_id="P001", customer_id="C1", quantity=1,
                              revenue=10.44, cost=4, unit_price=10.45, discount=0,
                              order_date=pd.Timestamp("2023-04-10"))])
    returned = pd.DataFrame([dict(order_id="A", return_id="R1", product_id="P001", quantity=1,
                                  return_date=pd.Timestamp("2023-07-10"))])
    monkeypatch.setattr(finance, "get_sales_data", lambda: sale)
    monkeypatch.setattr(finance, "get_returns_data", lambda: returned)
    assert finance.dashboard(2023, 1).net_sales == 10.44
    assert finance.dashboard(2023, 2).net_sales == -10.44
    assert finance.dashboard(2023, 0).net_sales == 0
    assert finance.dashboard(2023, 0).gross_profit == 6.44
