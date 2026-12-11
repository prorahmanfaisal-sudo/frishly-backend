from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (CheckConstraint, DateTime, ForeignKey, Index,
                        Numeric, String, Text, UniqueConstraint, func)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class FoodUsageRecord(Base):
    __tablename__ = "food_usage_records"
    __table_args__ = (
        UniqueConstraint("user_id", "request_id", name="uq_food_usage_user_request"),
        CheckConstraint("action IN ('consumed', 'wasted')", name="ck_food_usage_action"),
        CheckConstraint("quantity > 0 AND remaining_quantity >= 0", name="ck_food_usage_quantity"),
        CheckConstraint("used_value >= 0 AND remaining_value >= 0 AND estimated_loss >= 0", name="ck_food_usage_value"),
        CheckConstraint("(action = 'wasted' AND reason IS NOT NULL AND estimated_loss = used_value) OR (action = 'consumed' AND reason IS NULL AND estimated_loss = 0)", name="ck_food_usage_reason_loss"),
        CheckConstraint("reason IS NULL OR reason IN ('expired', 'spoiled', 'leftovers', 'overpurchased', 'preparation_waste', 'other')", name="ck_food_usage_reason"),
        CheckConstraint("(remaining_quantity > 0 AND status_after = 'active') OR (remaining_quantity = 0 AND remaining_value = 0 AND status_after = action)", name="ck_food_usage_status"),
        Index("ix_food_usage_user_action_created", "user_id", "action", "created_at"),
        Index("ix_food_usage_user_food", "user_id", "food_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    request_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    # Historical identifier, intentionally not a FK: deleting an inventory item
    # must not delete (or change) a previously recorded transaction.
    food_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    food_name: Mapped[str] = mapped_column(String(150), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    unit: Mapped[str] = mapped_column(String(30), nullable=False)
    action: Mapped[str] = mapped_column(String(20), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    used_value: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    estimated_loss: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    remaining_quantity: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    remaining_value: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    status_after: Mapped[str] = mapped_column(String(20), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(30), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
