import unittest
from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.database import Base
from app.models import User, FoodUsageRecord
from app.services.analytics_service import analytics_summary

class AnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine('sqlite://')
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.uid = uuid4()
        self.today = date(2026, 12, 11)
        self.db.add(User(id=self.uid, full_name='Test', email='test@example.com', password_hash='dummy', is_active=True))
        self.db.commit()
    def tearDown(self):
        self.db.close(); self.engine.dispose()
    def add(self, action='wasted', value='20', when='2026-12-08T12:00:00', category='Dairy', reason='spoiled', uid=None, food='Test'):
        v = Decimal(value)
        self.db.add(FoodUsageRecord(user_id=uid or self.uid, request_id=uuid4(), food_id=uuid4(), food_name=food, category=category, unit='bottle', action=action, quantity=1, used_value=v, estimated_loss=v if action=='wasted' else 0, remaining_quantity=0, remaining_value=0, status_after=action, reason=reason if action=='wasted' else None, created_at=datetime.fromisoformat(when).replace(tzinfo=timezone.utc)))
        self.db.commit()
    def get(self, period='week'):
        return analytics_summary(self.db,self.uid,period,today=self.today)
    def test_empty(self):
        r=self.get(); self.assertEqual(r.waste_records,0); self.assertIsNone(r.value_waste_rate); self.assertEqual(len(r.trend),5)
    def test_rate(self):
        self.add(); self.add('consumed','80'); r=self.get(); self.assertEqual(r.value_waste_rate,20); self.assertEqual(r.consumed_records,1); self.assertEqual(r.financial_loss,20)
    def test_period(self):
        self.add(when='2026-12-02T12:00:00'); self.add(when='2026-11-30T12:00:00'); self.add(); self.assertEqual(self.get().waste_records,1); self.assertEqual(self.get('month').waste_records,2); self.assertEqual(self.get('all').waste_records,3)
    def test_myt_boundary(self):
        self.add(when='2026-12-06T15:59:59'); self.add(when='2026-12-06T16:00:00'); self.add(when='2026-12-11T16:00:00'); r=self.get(); self.assertEqual(r.waste_records,1); self.assertEqual(r.trend[0].waste_records,1)
    def test_breakdown(self):
        self.add(value='20'); self.add(value='10',category='Fruit',reason='expired'); self.add(value='5',category='Fruit',reason='expired'); r=self.get(); self.assertEqual(r.waste_by_category[0].label,'Dairy'); self.assertEqual(r.waste_by_reason[0].label,'expired'); self.assertEqual(r.waste_by_reason[0].records,2)
    def test_isolation(self):
        other = uuid4()
        self.db.add(User(id=other, full_name="Other", email="other@example.com", password_hash="dummy", is_active=True))
        self.db.commit()
        self.add(uid=other); self.assertEqual(self.get().waste_records,0)
    def test_all_trend(self):
        self.add(when='2025-01-01T10:00:00'); self.add(); r=self.get('all'); self.assertEqual(r.waste_records,2); self.assertEqual(len(r.trend),12); self.assertEqual(sum(x.waste_records for x in r.trend),1)
    def test_zero_value(self):
        self.add(value='0'); r=self.get(); self.assertEqual(r.waste_records,1); self.assertIsNone(r.value_waste_rate)
    def test_recommendations_empty_or_single(self):
        self.assertEqual(self.get().recommendations, [])
        self.add(); self.assertEqual(self.get().recommendations, [])
    def test_recommendations_repeat_and_normalize(self):
        self.add(food=' Fresh Milk ', category='Dairy', value='4')
        self.add(food='fresh milk', category='dairy', value='6')
        r=self.get(); by_kind={x.kind:x for x in r.recommendations}
        self.assertEqual(set(by_kind), {'food','category','reason'})
        self.assertEqual(by_kind['food'].label, 'fresh milk')
        self.assertEqual(by_kind['food'].records, 2)
        self.assertEqual(by_kind['food'].estimated_loss, 10)
        self.assertEqual(by_kind['reason'].label, 'spoiled')
    def test_recommendations_period_and_consumed(self):
        self.add(); self.add('consumed','80'); self.add(when='2026-11-01T12:00:00')
        self.assertEqual(self.get().recommendations, [])
        self.assertEqual(len(self.get('all').recommendations),3)
    def test_recommendations_isolation(self):
        other=uuid4()
        self.db.add(User(id=other, full_name='Other', email='other@example.com', password_hash='dummy', is_active=True)); self.db.commit()
        self.add(); self.add(uid=other); self.add(uid=other)
        self.assertEqual(self.get().recommendations, [])
    def test_recommendation_cap_and_rank(self):
        for i in range(5):
            for _ in range(2): self.add(food=f'food {i}',value=str(i))
        foods=[x.label for x in self.get().recommendations if x.kind=='food']
        self.assertEqual(foods,['food 4','food 3','food 2'])
