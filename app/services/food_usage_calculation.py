"""Pure Decimal calculation; the caller must lock the inventory row.

Quantity and value refer to the current active stock, not the original purchase.
This module performs no database writes and does not enforce authentication.
"""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal('0.01')


@dataclass(frozen=True)
class FoodUsageCalculation:
    used_quantity: Decimal
    used_value: Decimal
    remaining_quantity: Decimal
    remaining_value: Decimal
    estimated_loss: Decimal
    next_status: str


def calculate_food_usage(*, quantity: Decimal, value: Decimal,
                         amount: Decimal, action: str) -> FoodUsageCalculation:
    if action not in ('consumed', 'wasted'):
        raise ValueError('Unsupported food usage action.')
    if not all(isinstance(n, Decimal) and n.is_finite()
               for n in (quantity, value, amount)):
        raise ValueError('Finite Decimal values are required.')
    if quantity <= 0 or amount <= 0 or amount > quantity:
        raise ValueError('Quantity must be greater than zero and not exceed stock.')
    if value < 0 or value != value.quantize(CENT):
        raise ValueError('Stock value must be non-negative with at most two decimals.')
    if any(n != n.quantize(Decimal('0.001')) for n in (quantity, amount)):
        raise ValueError('Quantity supports at most three decimals.')

    full = amount == quantity
    used_value = value if full else (value * amount / quantity).quantize(
        CENT, rounding=ROUND_HALF_UP,
    )
    return FoodUsageCalculation(
        used_quantity=amount,
        used_value=used_value,
        remaining_quantity=quantity - amount,
        remaining_value=value - used_value,
        estimated_loss=used_value if action == 'wasted' else Decimal('0.00'),
        next_status=action if full else 'active',
    )
