"""The one order shape every source is translated into. Connectors depend on this and nothing else."""

from decimal import Decimal

from pydantic import BaseModel, Field


class Line(BaseModel):
    line_no: int = Field(ge=1)
    description: str = Field(min_length=1)
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    contract_ref: str = Field(min_length=1)


class Order(BaseModel):
    external_id: str = Field(min_length=1, max_length=40)
    version: int = Field(ge=1)
    supplier_ref: str = Field(min_length=1)
    supplier_name: str = Field(min_length=1)
    tax_id: str = Field(min_length=1)
    currency: str = Field(pattern="^[A-Z]{3}$")
    terms_days: int = Field(ge=0, le=365)
    lines: list[Line] = Field(min_length=1, max_length=50)
