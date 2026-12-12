"""Read-only homepage insights derived from the same records as the financial report."""
from functools import lru_cache

import pandas as pd
from pydantic import BaseModel

from tools.currency import indian_amount
from tools.data_loader import data_version, get_inventory_data
from tools.financial_dashboard import dashboard, paise


class Insight(BaseModel):
    title: str
    finding: str
    evidence: str
    action: str
    priority: str


class Briefing(BaseModel):
    period: str
    performance: list[Insight]
    alerts: list[Insight]
    questions: list[str]


def briefing(workspace, year, quarter):
    return _briefing(workspace, year, quarter, data_version())


@lru_cache(maxsize=64)
def _briefing(workspace, year, quarter, version):
    if workspace != "retail-demo":
        raise ValueError("Unknown workspace")
    report = dashboard(year, quarter)
    period = f"{report.start} to {report.end}"
    performance, alerts, questions = [], [], []
    if report.monthly:
        revenue = sum(paise(m.revenue) for m in report.monthly) / 100
        performance.append(Insight(title="Sales performance", priority="Overview",
            finding=f"Recorded revenue was ₹{indian_amount(revenue)}. Gross profit before returns was ₹{indian_amount(report.gross_profit)}.",
            evidence=f"sales.csv · {period}. Revenue after discounts, less recorded product cost for gross profit.",
            action="Review the monthly trend for changes in sales and margin."))
        questions.append("What was total revenue?")
    if report.products:
        lead = report.products[0]
        performance.append(Insight(title="Leading product", priority="Opportunity",
            finding=f"{lead.label} led recorded sales at ₹{indian_amount(lead.revenue)}.",
            evidence=f"sales.csv and products.csv · {period}. Ranked by summed discounted revenue before returns.",
            action="Review availability for the leading product before planning promotions."))
        questions.append("Which products led revenue?")
    if report.stock:
        inventory = get_inventory_data()
        low = inventory.loc[(inventory.date == pd.Timestamp(report.stock.date)) & (inventory.stock_available < 50)].sort_values(["stock_available", "product_id"])
        if not low.empty:
            samples = ", ".join(f"{r.product_id}: {r.stock_available} units" for r in low.head(5).itertuples())
            alerts.append(Insight(title="Low inventory", priority="High" if report.stock.out_of_stock else "Review",
                finding=f"{len(low)} products held fewer than 50 units; {report.stock.out_of_stock} were out of stock.",
                evidence=f"inventory.csv · {report.stock.date}. Snapshot threshold: below 50 units. {samples}.",
                action="Check these products against recent demand and scheduled replenishment."))
        questions.append("Which products had stockout days?")
    for before, after in zip(report.monthly, report.monthly[1:]):
        if pd.Period(after.month, 'M') - 1 != pd.Period(before.month, 'M') or before.revenue <= 0:
            continue
        delta = paise(after.revenue) - paise(before.revenue)
        if abs(delta) * 100 >= 20 * paise(before.revenue):
            direction = "decline" if delta < 0 else "increase"
            alerts.append(Insight(title=f"Revenue {direction}", priority="High" if delta < 0 else "Review",
                finding=f"Recorded revenue changed by {100 * delta / paise(before.revenue):+.1f}% in {after.month}.",
                evidence=f"sales.csv · {before.month}: ₹{indian_amount(before.revenue)}; {after.month}: ₹{indian_amount(after.revenue)}. Alert threshold: 20% month over month.",
                action="Compare product and customer contributions across these months."))
            questions.insert(0, f"Compare revenue between {before.month} and {after.month}.")
    if not performance and report.net_sales is not None:
        performance.append(Insight(title="Net sales", priority="Overview", finding=f"Net sales were ₹{indian_amount(report.net_sales)}.",
            evidence=f"sales.csv and returns.csv · {period}. Returns are valued at the original discounted sale price.",
            action="Review returns against the originating orders."))
        questions.append("What was the returned quantity?")
    alerts.sort(key=lambda a: a.priority != "High")
    return Briefing(period=period, performance=performance, alerts=alerts, questions=questions[:4])
