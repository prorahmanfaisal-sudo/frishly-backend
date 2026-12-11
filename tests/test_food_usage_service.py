import unittest
from decimal import Decimal
from uuid import uuid4
from sqlalchemy import create_engine, select, func, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from fastapi import HTTPException
# Independent temporary SQLite database; never uses production engine.
from app.database import Base
from app.models import User, FoodInventory, FoodUsageRecord
from app.schemas.food_usage import FoodUsageRequest
from app.schemas.food_inventory import FoodUpdate
from app.services.food_usage_service import record_food_usage, list_waste, waste_summary, get_waste
from app.services.food_service import delete_food, update_food

class Tests(unittest.TestCase):
 def setUp(self):
  self.engine=create_engine('sqlite://',poolclass=StaticPool)
  @event.listens_for(self.engine,'connect')
  def enable_fk(conn, rec): conn.execute('PRAGMA foreign_keys=ON')
  Base.metadata.create_all(self.engine)
  self.db=Session(self.engine,expire_on_commit=False)
  self.user=User(full_name='One',email='one@example.com',password_hash='dummy',is_active=True)
  self.other=User(full_name='Two',email='two@example.com',password_hash='dummy',is_active=True)
  self.db.add_all([self.user,self.other]); self.db.flush()
  self.food=FoodInventory(user_id=self.user.id,name='Milk',category='Dairy',unit='bottle',quantity=Decimal('6.000'),price=Decimal('12.00'),status='active')
  self.db.add(self.food); self.db.commit()
 def tearDown(self): self.db.close(); self.engine.dispose()
 def request(self,qty='2',action='wasted',req=None):
  return FoodUsageRequest(request_id=req or uuid4(), action=action, quantity=qty, reason='spoiled' if action=='wasted' else None)
 def call(self,payload=None,user=None): return record_food_usage(self.db,user or self.user.id,self.food.id,payload or self.request())
 def assertHttp(self,code,fn):
  with self.assertRaises(HTTPException) as cm: fn()
  self.assertEqual(cm.exception.status_code,code)
 def test_partial_waste(self):
  r=self.call().record; self.assertEqual(r.estimated_loss,Decimal('4.00')); self.assertEqual(self.food.quantity,4); self.assertEqual(self.food.price,8); self.assertEqual(self.food.status,'active')
 def test_partial_consumed(self):
  r=self.call(self.request(action='consumed')).record; self.assertEqual(r.used_value,4); self.assertEqual(r.estimated_loss,0); self.assertEqual(self.food.quantity,4)
 def test_full_and_no_more(self):
  r=self.call(self.request('6')).record; self.assertEqual(r.status_after,'wasted'); self.assertEqual(self.food.quantity,0); self.assertEqual(self.food.price,0); self.assertHttp(409,lambda:self.call())
 def test_replay_and_conflict(self):
  p=self.request(); a=self.call(p); b=self.call(p); self.assertTrue(b.replayed); self.assertEqual(a.record.id,b.record.id); self.assertEqual(self.food.quantity,4); self.assertHttp(409,lambda:self.call(self.request('1',req=p.request_id))); self.assertEqual(self.food.quantity,4)
 def test_other_user(self):
  self.assertHttp(404,lambda:self.call(user=self.other.id)); r=self.call().record; self.assertHttp(404,lambda:get_waste(self.db,self.other.id,r.id)); self.assertEqual(waste_summary(self.db,self.other.id,None,None).total_records,0)
 def test_overstock(self):
  self.assertHttp(409,lambda:self.call(self.request('7'))); self.assertEqual(self.food.quantity,6); self.assertEqual(self.db.scalar(select(func.count()).select_from(FoodUsageRecord)),0)
 def test_history_delete(self):
  p=self.request(); r=self.call(p).record; delete_food(self.db,self.user.id,self.food.id); self.assertEqual(get_waste(self.db,self.user.id,r.id).food_name,'Milk'); self.assertTrue(self.call(p).replayed)
 def test_summary(self):
  self.call(); self.call(self.request('1','consumed')); self.call(self.request('1')); total,rows=list_waste(self.db,self.user.id,None,None,1,0); self.assertEqual(total,2); self.assertEqual(len(rows),1); self.assertEqual(waste_summary(self.db,self.user.id,None,None).total_estimated_loss,6)
 def test_edit_closed(self):
  self.call(self.request('6','consumed')); self.assertHttp(400,lambda:update_food(self.db,self.user.id,self.food.id,FoodUpdate(name='Changed')))
 def test_rollback(self):
  @event.listens_for(self.db,'before_flush')
  def fail(*args): raise RuntimeError('simulated failure')
  with self.assertRaises(RuntimeError): self.call()
  event.remove(self.db,'before_flush',fail); self.assertEqual(self.food.quantity,6); self.assertEqual(self.db.scalar(select(func.count()).select_from(FoodUsageRecord)),0)
 def test_invalid_dates(self):
  from datetime import date
  self.assertHttp(422,lambda:waste_summary(self.db,self.user.id,date(2026,12,2),date(2026,12,1)))

if __name__=='__main__': unittest.main(verbosity=2)
