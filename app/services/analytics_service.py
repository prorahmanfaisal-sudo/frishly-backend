from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session

from app.models.food_usage_record import FoodUsageRecord as R
from app.schemas.analytics import AnalyticsResponse, Period
from app.services.food_service import APP_TIMEZONE
from app.services.recommendation_service import WastePatterns

ZERO = Decimal('0.00')


def month_offset(d: date, offset: int) -> date:
    index = d.year * 12 + d.month - 1 + offset
    return date(index // 12, index % 12 + 1, 1)


def analytics_summary(db: Session, user_id: UUID, period: Period,
                      *, today: date | None = None) -> AnalyticsResponse:
    today = today or datetime.now(APP_TIMEZONE).date()
    start = {'week': today - timedelta(days=today.weekday()),
             'month': today.replace(day=1), 'all': None}[period]
    # SQL timestamps are stored in UTC. Convert calendar bounds from MYT.
    def bound(d: date):
        return datetime.combine(d, time.min, tzinfo=APP_TIMEZONE).astimezone(timezone.utc)

    filters = [R.user_id == user_id, R.created_at < bound(today + timedelta(days=1))]
    if start is not None:
        filters.append(R.created_at >= bound(start))
    dialect = db.get_bind().dialect.name
    # SQLite only for local unit tests; PostgreSQL is the deployment target.
    day_expr = (func.date(R.created_at, '+8 hours') if dialect == 'sqlite'
                else cast(func.timezone('Asia/Kuala_Lumpur', R.created_at), Date))
    # One grouped query provides consistent totals and charts in a single snapshot.
    rows = db.execute(select(day_expr.label('day'), R.action, R.category, R.reason, R.food_name,
        func.count().label('records'), func.sum(R.used_value).label('value'),
        func.sum(R.estimated_loss).label('loss')).where(*filters)
        .group_by(day_expr, R.action, R.category, R.reason, R.food_name)).all()

    if period == 'all':
        keys = [month_offset(today, i).strftime('%Y-%m') for i in range(-11, 1)]
        granularity = 'month'
    else:
        keys = [(start + timedelta(days=i)).isoformat() for i in range((today-start).days+1)]
        granularity = 'day'
    activity = {k: {'consumed_records': 0, 'waste_records': 0} for k in keys}
    categories = defaultdict(lambda: [0, ZERO])
    reasons = defaultdict(lambda: [0, ZERO])
    patterns = WastePatterns()
    consumed_count = waste_count = 0
    consumed_value = loss = ZERO
    for row in rows:
        day = row.day.isoformat() if isinstance(row.day, date) else str(row.day)
        key = day[:7] if granularity == 'month' else day
        n = int(row.records)
        if row.action == 'consumed':
            consumed_count += n
            consumed_value += row.value or ZERO
            if key in activity:
                activity[key]['consumed_records'] += n
        elif row.action == 'wasted':
            waste_count += n
            amount = row.loss or ZERO
            loss += amount
            patterns.add(food=row.food_name, category=row.category, reason=row.reason, records=n, loss=amount)
            if key in activity:
                activity[key]['waste_records'] += n
            for groups, label in ((categories, row.category), (reasons, row.reason or 'other')):
                groups[label][0] += n
                groups[label][1] += amount
    total = consumed_value + loss
    rate = (loss * 100 / total).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP) if total else None
    def breakdown(groups, by_loss):
        return [dict(label=k, records=v[0], estimated_loss=v[1])
                for k,v in sorted(groups.items(), key=lambda item: (-item[1][1 if by_loss else 0], item[0]))]
    return AnalyticsResponse(period=period, start_date=start, end_date=today,
        consumed_records=consumed_count, waste_records=waste_count, consumed_value=consumed_value,
        financial_loss=loss, value_waste_rate=rate, trend_granularity=granularity,
        trend=[dict(label=k, **v) for k,v in activity.items()],
        waste_by_category=breakdown(categories, True), waste_by_reason=breakdown(reasons, False),
        recommendations=patterns.recommendations())
