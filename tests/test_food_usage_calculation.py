import unittest
from decimal import Decimal as D
from uuid import uuid4
from pydantic import ValidationError
from app.schemas.food_usage import FoodUsageRequest
from app.services.food_usage_calculation import calculate_food_usage


class TestFoodUsage(unittest.TestCase):
    def calc(self, qty='6', value='12.00', amount='2', action='wasted'):
        return calculate_food_usage(quantity=D(qty), value=D(value),
                                    amount=D(amount), action=action)

    def test_partial_waste(self):
        r = self.calc()
        self.assertEqual((r.remaining_quantity, r.remaining_value,
                          r.estimated_loss, r.next_status),
                         (D('4'), D('8.00'), D('4.00'), 'active'))

    def test_partial_consumption(self):
        r = self.calc(action='consumed')
        self.assertEqual((r.remaining_value, r.estimated_loss, r.next_status),
                         (D('8.00'), D('0.00'), 'active'))

    def test_full_waste(self):
        r = self.calc(amount='6')
        self.assertEqual((r.remaining_quantity, r.remaining_value,
                          r.estimated_loss, r.next_status),
                         (D('0'), D('0.00'), D('12.00'), 'wasted'))

    def test_full_consumption(self):
        self.assertEqual(self.calc(amount='6', action='consumed').next_status,
                         'consumed')

    def test_rounding_conserves_value(self):
        a = self.calc(qty='3', value='10.00', amount='1')
        b = self.calc(qty=str(a.remaining_quantity),
                      value=str(a.remaining_value), amount='2')
        self.assertEqual(a.used_value + b.used_value, D('10.00'))

    def test_invalid_quantities(self):
        for amount in ('0', '-1', '7', '0.0001'):
            with self.subTest(amount=amount), self.assertRaises(ValueError):
                self.calc(amount=amount)

    def test_free_food(self):
        self.assertEqual(self.calc(value='0.00').estimated_loss, D('0.00'))

    def test_schema_valid(self):
        request = FoodUsageRequest(request_id=uuid4(), action='wasted',
                                   quantity='0.250', reason='expired')
        self.assertEqual(request.quantity, D('0.250'))

    def test_schema_invalid(self):
        for params in ({'action':'wasted','quantity':'1'},
                       {'action':'consumed','quantity':'1','reason':'expired'},
                       {'action':'consumed','quantity':'0'},
                       {'action':'consumed','quantity':'0.0001'}):
            with self.subTest(params=params), self.assertRaises(ValidationError):
                FoodUsageRequest(request_id=uuid4(), **params)


if __name__ == '__main__':
    unittest.main()
