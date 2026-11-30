from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


FoodStatus = Literal[
    "active",
    "consumed",
    "wasted",
]

ExpiryStatus = Literal[
    "fresh",
    "expiring_soon",
    "expired",
    "unknown",
]


class FoodBase(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    name: str = Field(
        min_length=1,
        max_length=150,
    )

    category: str = Field(
        min_length=1,
        max_length=50,
    )

    quantity: Decimal = Field(
        gt=0,
        max_digits=10,
        decimal_places=3,
    )

    unit: str = Field(
        min_length=1,
        max_length=30,
    )

    price: Decimal = Field(
        default=Decimal("0.00"),
        ge=0,
        max_digits=10,
        decimal_places=2,
    )

    purchase_date: date | None = None

    expiry_date: date | None = None

    storage_location: str | None = Field(
        default=None,
        max_length=50,
    )

    image_url: str | None = Field(
        default=None,
        max_length=500,
    )

    notes: str | None = Field(
        default=None,
        max_length=2000,
    )

    @model_validator(mode="after")
    def validate_dates(self):
        if (
            self.purchase_date is not None
            and self.expiry_date is not None
            and self.expiry_date < self.purchase_date
        ):
            raise ValueError(
                "Expiry date cannot be before purchase date."
            )

        return self


class FoodCreate(FoodBase):
    pass


class FoodUpdate(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=150,
    )

    category: str | None = Field(
        default=None,
        min_length=1,
        max_length=50,
    )

    quantity: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=10,
        decimal_places=3,
    )

    unit: str | None = Field(
        default=None,
        min_length=1,
        max_length=30,
    )

    price: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=10,
        decimal_places=2,
    )

    purchase_date: date | None = None

    expiry_date: date | None = None

    storage_location: str | None = Field(
        default=None,
        max_length=50,
    )

    image_url: str | None = Field(
        default=None,
        max_length=500,
    )

    notes: str | None = Field(
        default=None,
        max_length=2000,
    )

    @model_validator(mode="after")
    def validate_required_fields(self):
        required_fields = (
            "name",
            "category",
            "quantity",
            "unit",
            "price",
        )

        for field in required_fields:
            if (
                field in self.model_fields_set
                and getattr(self, field) is None
            ):
                raise ValueError(
                    f"{field} cannot be null."
                )

        return self


class FoodResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
    )

    id: UUID
    user_id: UUID

    name: str
    category: str
    quantity: Decimal
    unit: str
    price: Decimal

    purchase_date: date | None
    expiry_date: date | None
    storage_location: str | None
    image_url: str | None
    notes: str | None

    status: FoodStatus

    days_remaining: int | None
    expiry_status: ExpiryStatus

    created_at: datetime
    updated_at: datetime


class FoodListResponse(BaseModel):
    total: int
    items: list[FoodResponse]