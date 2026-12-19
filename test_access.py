import unittest
from unittest.mock import patch
from app.identity import sign_in
from app.wedding import initial,sample,validate

class AccessTests(unittest.TestCase):
    def test_phone_returns_saved_account(self):
        class Store:
            data={}
            def optional(self,k):return self.data.get(k)
            def save(self,v,version):self.data[v['id']]=v
        store=Store()
        with patch('app.identity.verify_phone',return_value={'sub':'verified-user','phone_number':'+15555550101'}):
            info=sign_in(store,dict(action='phone',credential='provider-test'))
            self.assertEqual(info['phone'],'+15555550101')
            self.assertEqual(info,sign_in(store,dict(action='phone',credential='second-token')))
            self.assertEqual(len(store.data),1)

    def test_warmth_competition(self):
        a,b=sample()[:2]
        for p in [a,b]:p.update(wheel=0,front=False,apart=[],guests=['Guest'])
        a.update(warm=True);b.update(warm=False,prefer_warm=True)
        with patch('app.wedding.venue',return_value=[dict(id=1,wheel=0,front=False,warm=True,capacity=1),dict(id=2,wheel=0,front=False,warm=False,capacity=1)]):
            self.assertEqual(initial([b,a]),{a['id']:1,b['id']:2})

    def test_named_accessibility(self):
        p=sample()[1];p.update(wheel=1,wheel_guests=[1],apart=[])
        validate([p]);p['wheel_guests']=[99]
        with self.assertRaises(ValueError):validate([p])
