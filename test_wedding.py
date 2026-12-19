import os
import tempfile
import unittest
from unittest.mock import patch
from app.wedding import fits, initial, sample, venue
from app.service import service


def party(id,size,flex=False):
    return dict(id=id,name=id,guests=["Same name"]*size,wheel=0,warm=False,front=True,flex=flex,apart=[])


class WeddingTests(unittest.TestCase):
    def test_400(self):
        parties=sample()
        self.assertEqual(sum(len(p["guests"]) for p in parties),400)
        seats=initial(parties)
        for t in venue():
            row=[p for p in parties if seats[p["id"]]==t["id"]]
            for p in row:
                self.assertTrue(fits(p,t,[q for q in row if q!=p]))
        self.assertEqual(len(seats),100)

    def test_guest_authority_and_confirmation(self):
        # Every front table is full. Only the solo booking allows move requests.
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"PLACECARD_DB":tmp+"/db","PLACECARD_TABLE":""}):
            ps=[party("A",10),party("B",10),party("C",10),party("D",9),party("Solo",1,True)]
            admin=service(dict(action="create",parties=ps))
            def call(action,**kw):
                return service(dict(admin,action=action,**kw))
            floor=call("view")
            guest=dict(id=admin["id"],key=floor["passes"]["Solo"])
            original=floor["seats"]["Solo"]
            with self.assertRaises(ValueError):
                service(dict(guest,action="view"))
            def propose():
                call("propose",version=call("view")["version"],party=party("Late",1),front_only=True)
                return call("view")["pending"]
            first=propose()
            with self.assertRaises(ValueError):
                call("confirm",version=call("view")["version"])
            service(dict(guest,action="respond",proposal=first["id"],accept=False))
            self.assertEqual(call("view")["seats"]["Solo"],original)
            with self.assertRaises(ValueError):
                propose()
            service(dict(guest,action="flexibility",flex=True))
            new=propose()
            service(dict(guest,action="respond",proposal=new["id"],accept=True))
            stale=call("view")["version"]-1
            with self.assertRaises(ValueError):
                call("confirm",version=stale)
            self.assertIsNone(call("view")["pending"])
            refreshed=service(dict(guest,action="pass"))
            self.assertNotEqual(refreshed["table"],original)
            self.assertEqual(refreshed["updates"][-1]["from"],original)
            self.assertEqual(call("view")["seats"]["Late"],original)
