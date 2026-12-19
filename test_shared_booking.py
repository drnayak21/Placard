import os
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from app import identity, notice, whatsapp
from app.service import Store, service
from test_wedding import party


class SharedBookingTests(unittest.TestCase):
    def exercise(self, phone):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"PLACECARD_DB":tmp+"/db","PLACECARD_TABLE":""}):
            admin=service(dict(action="create",bride="Asha",groom="Dev",venue={"table_count":40,"seats_per_table":1}))
            def call(action,key,**values):
                return service(dict(action=action,id=admin["id"],key=key,**values))
            share=call("view",admin["key"])["invite"]
            with self.assertRaises(ValueError):
                call("configure",share,venue={"table_count":1,"seats_per_table":1})
            def book(name):
                receipt=str(uuid4())
                self.assertEqual(call("book",share,receipt=receipt,party=party(name,1),target_id=4),{"saved":True})
                return receipt
            original=book("Nayak")
            guest=call("booking_status",original)["key"]
            call("flexibility",guest,flex=True)
            claims=dict(sub="account",phone_number="+15555550123") if phone else dict(sub="account",email="guest@example.org")
            with patch.object(identity,"verify_phone" if phone else "verify",return_value=claims):
                call("phone" if phone else "google",guest,credential="test",notify=True)
            with patch.object(whatsapp,"send",return_value="provider-id") as wa, patch.object(notice,"deliver",wraps=notice.deliver) as email:
                late=book("Prabhu")
                self.assertEqual(call("booking_status",late)["state"],"waiting")
                data=call("pass",guest)
                self.assertEqual(data["table"],4)
                dest=data["request"]["to"]
                call("respond",guest,proposal=data["request"]["id"],accept=True)
                self.assertEqual(call("pass",guest)["table"],dest)
                new=call("booking_status",late)["key"]
                self.assertEqual(call("pass",new)["table"],4)
                self.assertEqual(wa.call_count,2 if phone else 0)
                if not phone:
                    self.assertEqual(email.call_args.args[0]["emails"][email.call_args.args[1]],claims["email"])
                self.assertEqual(call("pass",new)["couple"],{"bride":"Asha","groom":"Dev"})
            # A retried submission must return the same receipt and reservation.
            call("book",share,receipt=late,party=party("Prabhu",1),target_id=4)
            self.assertEqual(len(call("view",admin["key"])["parties"]),2)
            with self.assertRaises(ValueError):
                call("view",guest)

    def test_phone_move_request_and_confirmation(self):
        self.exercise(True)

    def test_google_move_request_and_confirmation(self):
        self.exercise(False)
