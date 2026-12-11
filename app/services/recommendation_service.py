"""Deterministic advice from grouped, user-scoped waste records."""
from collections import defaultdict
from decimal import Decimal
from app.schemas.analytics import Recommendation

REPEAT_THRESHOLD = 2
MAX_PER_KIND = 3
REASON_TIPS = {
    'expired': 'Check expiry dates before shopping and use the earliest-expiring items first, when still safe to eat.',
    'spoiled': 'Review storage instructions, fridge organisation and how much you buy. Do not eat spoiled food.',
    'leftovers': 'Plan smaller portions and store suitable leftovers promptly according to food-safety guidance.',
    'overpurchased': 'Check your inventory and make a shopping list before buying more.',
    'preparation_waste': 'Plan recipes and preparation to reduce avoidable trimming and unused ingredients.',
    'other': 'Review your waste notes and identify a practical change for your next purchase.',
}

class WastePatterns:
    def __init__(self):
        self.groups = {kind: defaultdict(lambda: [0, Decimal('0.00')])
                       for kind in ('food', 'category', 'reason')}

    def add(self, *, food, category, reason, records, loss):
        for kind, label in (('food', food), ('category', category), ('reason', reason or 'other')):
            key = ' '.join(label.split()).casefold()
            if not key:
                continue
            entry = self.groups[kind][key]
            entry[0] += records
            entry[1] += loss

    def recommendations(self) -> list[Recommendation]:
        result = []
        for kind, groups in self.groups.items():
            ranked = sorted(groups.items(), key=lambda p: (-p[1][0], -p[1][1], p[0]))
            for label, (count, loss) in [p for p in ranked if p[1][0] >= REPEAT_THRESHOLD][:MAX_PER_KIND]:
                if kind == 'food':
                    title = 'Repeated food waste'
                    message = 'Check your existing stock before buying this food. Try smaller quantities and plan when to use it.'
                elif kind == 'category':
                    title = 'Repeated category waste'
                    message = 'Plan meals around this category and buy only what you expect to use.'
                else:
                    title = 'Repeated waste reason'
                    message = REASON_TIPS.get(label, REASON_TIPS['other'])
                result.append(Recommendation(kind=kind, label=label, records=count,
                    estimated_loss=loss, title=title, message=message))
        return result
