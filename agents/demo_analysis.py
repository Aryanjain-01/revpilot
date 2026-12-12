"""Deterministic, data-backed analysis used when RevPilot runs in demo mode."""

from __future__ import annotations

import calendar
import re
from datetime import date

from tools.currency import indian_amount
from tools.data_loader import current_window, get_sales_data

from tools.customer_tools import get_revenue_by_region, identify_high_value_customers
from tools.inventory_tools import get_stockout_summary
from tools.product_tools import get_top_products
from tools.returns_tools import get_return_rate, get_total_returns
from tools.sales_tools import (
    calculate_total_profit,
    calculate_total_revenue,
)


def _money(value: float) -> str:
    return indian_amount(value)


MONTH_NUMBERS = {
    name.lower(): index
    for names in (calendar.month_name, calendar.month_abbr)
    for index, name in enumerate(names) if name
}
MONTH_NUMBERS["sept"] = 9
MONTH = re.compile(
    r"\b(?:" + "|".join(sorted(MONTH_NUMBERS, key=len, reverse=True))
    + r")\b(?:[.,]?\s+(?P<year>20\d{2})\b)?|\b(?P<iso>20\d{2}-\d{2})\b"
)
COMPARISON = re.compile(r"\b(compar\w*|chang\w*|increas\w*|decreas\w*|drop\w*|fell|trend\w*|growth|between|versus|vs)\b")
UNSUPPORTED_PERIOD = re.compile(
    r"\b(q[1-4]|quarter\w*|weeks?|today|yesterday|tomorrow)\b|"
    r"\b(last|this|next|past)\s+(?:\d+\s+)?(months?|years?|days?)\b|"
    r"\b20\d{2}-\d{2}-\d{2}\b"
)


def _monthly_answer(text: str) -> str:
    sales = get_sales_data()
    buckets = sales.groupby(sales["order_date"].dt.strftime("%Y-%m"))[["revenue", "profit"]].sum()
    keys = buckets.index.tolist()
    if not keys:
        return "No monthly sales records are available."

    years = set(re.findall(r"\b20\d{2}\b", text))
    requested = []
    matches = list(MONTH.finditer(text))
    for match in matches:
        if match["iso"]:
            key = match["iso"]
        else:
            name = re.match(r"[a-z]+", match.group()).group()
            month = f"{MONTH_NUMBERS[name]:02d}"
            year = match["year"] or (next(iter(years)) if len(years) == 1 else None)
            candidates = [key for key in keys if key.endswith(f"-{month}") and (not year or key.startswith(year))]
            if len(candidates) != 1:
                return f"Choose a month and year within {keys[0]} to {keys[-1]}."
            key = candidates[0]
        if key not in keys:
            return f"The sales data covers {keys[0]} to {keys[-1]}. Choose a month in this range."
        requested.append(key)

    # A lone year is an annual total. Never silently fall back to all available dates.
    if not requested and years:
        if len(years) != 1 or COMPARISON.search(text):
            return "Specify two named months to compare revenue or profit."
        year = next(iter(years))
        year_rows = buckets.loc[buckets.index.str.startswith(year)]
        if year_rows.empty:
            return f"There are no sales records for {year}. Data covers {keys[0]} to {keys[-1]}."
        values = {year: year_rows.sum().to_dict()}
    else:
        if not requested:
            requested = keys[-2:]
        elif len(requested) == 1 and COMPARISON.search(text):
            index = keys.index(requested[0])
            if index == 0:
                return f"No earlier month is available to compare with {requested[0]}."
            requested.insert(0, keys[index - 1])
        if len(requested) > 2:
            return "Choose one month for a total, or two months for a comparison."
        values = {key: buckets.loc[key].to_dict() for key in dict.fromkeys(requested)}

    metrics = []
    if "revenue" in text or "sales" in text:
        metrics.append("revenue")
    if "margin" in text:
        metrics.append("margin")
    elif "profit" in text:
        metrics.append("profit")
    if not metrics:
        return "Choose revenue, profit, or profit margin for a monthly analysis."

    lines = []
    for metric in metrics:
        numbers = {}
        for key, row in values.items():
            if metric == "margin":
                if row["revenue"] == 0:
                    return f"Profit margin is undefined for {key} because revenue was zero."
                numbers[key] = row["profit"] / row["revenue"] * 100
            else:
                numbers[key] = row[metric]
        unit = "%" if metric == "margin" else ""
        for key, number in numbers.items():
            label = date.fromisoformat(key + "-01").strftime("%B %Y") if len(key) == 7 else key
            lines.append(f"- {label} {metric}: **{indian_amount(number)}{unit}**")
        if len(numbers) == 2:
            before, after = numbers.values()
            change = after - before
            if metric == "margin":
                lines.append(f"- Margin change: **{change:+.2f} percentage points**")
            else:
                relative = f" ({100 * change / before:+.1f}%)" if before else ""
                lines.append(f"- {metric.title()} change: **{change:+,.2f}{relative}**")
    return "\n".join(lines) + "\n\n*Source: monthly sales totals from sales.csv.*"


def run_demo_analysis(question: str) -> str:
    """Answer common business questions using deterministic CSV-backed tools."""
    text = question.lower()
    facts: list[str] = []
    if any(term in text for term in ("overdue", "payable", "receivable", "invoice", "भुगतान", "बकाया")):
        return "Overdue payments cannot be evaluated without invoice balances and due dates."
    if UNSUPPORTED_PERIOD.search(text):
        return "For date-filtered analysis, use a named month or compare two months, such as September and October 2023."
    has_period = MONTH.search(text) or re.search(r"\b20\d{2}\b", text)
    if has_period or COMPARISON.search(text):
        if any(term in text for term in ("customer", "region", "product", "inventory", "stockout", "return", "segment")):
            return "The demo compares monthly revenue, profit, and margin across the business. For product, customer, return, and inventory rankings, use the full dataset."
        return _monthly_answer(text)

    if any(word in text for word in ("revenue", "sales")):
        if "region" in text:
            regions = sorted(get_revenue_by_region(), key=lambda row: row["revenue"], reverse=True)
            facts.append("Revenue by region: " + "; ".join(f"{row['location']}: {_money(float(row['revenue']))}" for row in regions[:5]) + ".")
        elif "top" in text or "product" in text:
            products = get_top_products("revenue", 5)
            facts.append("Top products by revenue: " + "; ".join(f"{row['product_id']}: {_money(float(row['revenue']))}" for row in products) + ".")
        else:
            facts.append(f"Total revenue across the available sales data: {_money(calculate_total_revenue())}.")

    if any(word in text for word in ("profit", "margin")):
        if "margin" in text:
            revenue = calculate_total_revenue()
            profit = calculate_total_profit()
            if revenue:
                facts.append(f"Total profit is {_money(profit)} on {_money(revenue)} revenue, a {profit / revenue * 100:.1f}% margin.")
            else:
                facts.append("Margin is unavailable because there is no recorded revenue.")
        else:
            facts.append(f"Total profit across the available sales data: {_money(calculate_total_profit())}.")

    if any(word in text for word in ("stockout", "stock out", "inventory", "out of stock")):
        stockouts = sorted(get_stockout_summary(), key=lambda row: row["stockout_days"], reverse=True)
        facts.append(f"{len(stockouts)} products had at least one recorded stockout day.")
        if stockouts:
            facts.append("Most stockout days: " + "; ".join(f"{row['product_id']}: {row['stockout_days']} days" for row in stockouts[:5]) + ".")

    if any(word in text for word in ("customer", "churn", "high value", "high-value")):
        customers = identify_high_value_customers(5)
        facts.append("Top customers by lifetime revenue: " + "; ".join(f"{row['customer_id']}: {_money(float(row['revenue']))}" for row in customers) + ".")

    if "return" in text:
        facts.append(f"Total returned quantity: {get_total_returns():,}.")
        if not get_sales_data().empty:
            facts.append(f"Returned units divided by units sold in the reporting window: {get_return_rate():.2f}%.")

    if current_window():
        facts = [line.replace("by lifetime revenue", "by period revenue") for line in facts]
    if not facts:
        return (
            "I can analyze revenue, profit, top products, regional sales, inventory stockouts, "
            "customer revenue, and returns from the bundled sample data. Try asking about one of those."
        )

    return "### Demo analysis\n\n" + "\n\n".join(f"- {fact}" for fact in facts) + (
        "\n\n*These figures are calculated from the bundled CSV sample. The demo uses deterministic "
        "analysis and does not establish business causation.*"
    )
