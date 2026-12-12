"""Financial reporting for the single retail demo workspace. Aggregate in integer paise."""
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal

import pandas as pd
from pydantic import BaseModel

from tools.data_loader import get_inventory_data, get_products_data, get_returns_data, get_sales_data


class Month(BaseModel):
    month: str
    revenue: float
    profit: float
    orders: int


class Ranking(BaseModel):
    label: str
    revenue: float


class Stock(BaseModel):
    date: date
    products: int
    out_of_stock: int
    units: int
    value: float | None


class Activity(BaseModel):
    date: date
    kind: Literal["Sale", "Return"]
    reference: str
    quantity: int


class Dashboard(BaseModel):
    workspace: Literal["retail-demo"] = "retail-demo"
    start: date
    end: date
    net_sales: float | None
    gross_profit: float | None
    monthly: list[Month]
    categories: list[Ranking]
    products: list[Ranking]
    customers: list[Ranking]
    stock: Stock | None
    activity: list[Activity]


def period_bounds(year, quarter):
    start = pd.Timestamp(year, 4, 1) + pd.DateOffset(months=3 * (quarter - 1) if quarter else 0)
    end = start + pd.DateOffset(months=3 if quarter else 12) - timedelta(days=1)
    return start, end


def paise(value):
    return int((Decimal(str(value)) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def dashboard(year: int, quarter: int) -> Dashboard:
    start, end = period_bounds(year, quarter)
    sales = get_sales_data()
    returns = get_returns_data()
    inventory = get_inventory_data()
    products = get_products_data().set_index("product_id")
    lines = sales.loc[sales.order_date.between(start, end)].copy()
    returned = returns.loc[returns.return_date.between(start, end)]
    lines["amount"] = lines.revenue.map(paise).astype("int64")
    lines["margin"] = lines.amount - lines.cost.map(paise).astype("int64")
    lines["category"] = lines.product_id.map(products.category)

    def ranking(key, limit=None):
        totals = lines.groupby(key).amount.sum().sort_values(ascending=False, kind="stable")
        if limit:
            totals = totals.head(limit)
        return [Ranking(label=products.at[k, "product_name"] if key == "product_id" else k,
                        revenue=int(v) / 100) for k, v in totals.items()]

    # Value returns at the original discounted selling price on the return date.
    # Refund payments and cost reversals are not recorded.
    credits = returned.merge(sales[["order_id", "product_id", "quantity", "revenue"]].rename(columns={"quantity": "sold_quantity"}),
                             on=["order_id", "product_id"], how="left", validate="many_to_one")
    net_sales = None
    if (len(lines) or len(credits)) and not credits[["sold_quantity", "revenue"]].isna().any().any() and (credits.sold_quantity > 0).all():
        returned_value = sum(paise(Decimal(str(r.revenue)) * r.quantity / r.sold_quantity)
                             for r in credits.itertuples())
        net_sales = (int(lines.amount.sum()) - returned_value) / 100

    monthly = [Month(month=month, revenue=int(group.amount.sum()) / 100,
                     profit=int(group.margin.sum()) / 100, orders=group.order_id.nunique())
               for month, group in lines.groupby(lines.order_date.dt.strftime("%Y-%m"))]
    stock = None
    observations = inventory.loc[inventory.date.between(start, end)]
    if not observations.empty:
        latest = observations.date.max()
        snapshot = observations.loc[observations.date == latest].set_index("product_id")
        costs = products.cost_price.map(paise).reindex(snapshot.index)
        value = None if costs.isna().any() else int((costs * snapshot.stock_available).sum()) / 100
        stock = Stock(date=latest.date(), products=len(snapshot), units=int(snapshot.stock_available.sum()),
                      out_of_stock=int((snapshot.stock_available == 0).sum()), value=value)

    events = pd.concat([
        lines[["order_date", "order_id", "quantity"]].rename(columns={"order_date": "date", "order_id": "reference"}).assign(kind="Sale"),
        returned[["return_date", "return_id", "quantity"]].rename(columns={"return_date": "date", "return_id": "reference"}).assign(kind="Return"),
    ]).sort_values(["date", "reference"], ascending=False).head(5)
    return Dashboard(start=start.date(), end=end.date(), net_sales=net_sales,
                     gross_profit=int(lines.margin.sum()) / 100 if len(lines) else None, monthly=monthly,
                     categories=ranking("category"), products=ranking("product_id", 5), customers=ranking("customer_id", 5),
                     stock=stock, activity=[Activity(date=r.date.date(), kind=r.kind, reference=r.reference, quantity=r.quantity)
                                            for r in events.itertuples()])
