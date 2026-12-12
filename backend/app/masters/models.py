"""Typed master fields shared by validation, CSV and the management forms."""

from decimal import Decimal
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from backend.app.core.service import Input

Code = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_upper=True,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$",
    ),
]
Name = Annotated[str, Field(min_length=1, max_length=160)]
Address = Annotated[str, Field(max_length=1000)]
Money = Annotated[Decimal, Field(ge=0, max_digits=18, decimal_places=2)]
Quantity = Annotated[Decimal, Field(ge=0, max_digits=18, decimal_places=3)]
Attribute = Annotated[str, Field(min_length=1, max_length=160)]


class Named(Input):
    code: Code
    name: Name


class Party(Named):
    gstin: (
        Annotated[
            str,
            StringConstraints(
                to_upper=True,
                pattern=r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][0-9A-Z]Z[0-9A-Z]$",
            ),
        ]
        | None
    ) = None
    billing_address: Address | None = None
    shipping_address: Address | None = None
    credit_limit: Money | None = None
    payment_terms_days: Annotated[int, Field(ge=0, le=3650)] | None = None


class Service(Named):
    sku: Code | None = None
    sac: Annotated[str, Field(pattern=r"^99[0-9]{4}$")] | None = None
    purchase_price: Money | None = None
    selling_price: Money | None = None
    category: Code | None = None
    unit: Code | None = None
    tax: Code | None = None
    attributes: Annotated[dict[Attribute, Attribute], Field(max_length=50)] | None = (
        None
    )


class Product(Named):
    sku: Code | None = None
    hsn: Annotated[str, Field(pattern=r"^(?:[0-9]{4}|[0-9]{6}|[0-9]{8})$")] | None = (
        None
    )
    purchase_price: Money | None = None
    selling_price: Money | None = None
    category: Code | None = None
    brand: Code | None = None
    unit: Code | None = None
    tax: Code | None = None
    attributes: Annotated[dict[Attribute, Attribute], Field(max_length=50)] | None = (
        None
    )
    reorder_level: Quantity | None = None


class Unit(Named):
    symbol: Annotated[str, Field(min_length=1, max_length=16)]


class Conversion(Named):
    from_unit: Code
    to_unit: Code
    factor: Annotated[Decimal, Field(gt=0, max_digits=24, decimal_places=10)]


class Warehouse(Named):
    address: Address | None = None


class Location(Named):
    warehouse: Code


class Tax(Named):
    gst_rate_percent: Annotated[Decimal, Field(ge=0, le=100, decimal_places=3)]


class Account(Named):
    account_type: Literal["Asset", "Liability", "Equity", "Income", "Expense"]
    parent: Code | None = None


models = {
    "customers": Party,
    "suppliers": Party,
    "products": Product,
    "services": Service,
    "categories": Named,
    "brands": Named,
    "units": Unit,
    "conversions": Conversion,
    "warehouses": Warehouse,
    "locations": Location,
    "taxes": Tax,
    "accounts": Account,
}
references = {
    "category": "categories",
    "brand": "brands",
    "unit": "units",
    "tax": "taxes",
    "from_unit": "units",
    "to_unit": "units",
    "warehouse": "warehouses",
    "parent": "accounts",
}
permissions = {
    "customers": "sales",
    "suppliers": "journal",
    "accounts": "journal",
    "taxes": "journal",
}
