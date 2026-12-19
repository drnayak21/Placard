import hashlib
import hmac
import json
import os
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs,urlsplit
from app import identity, whatsapp
from app.service import Store,service
from test_wedding import party


class ProviderFlows(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env=patch.dict(os.environ,dict(PLACECARD_DB=tmp.name+"/db",PLACECARD_TABLE="",WA_APP_SECRET="test",WA_PHONE_ID="42",
              WA_BUSINESS_NUMBER="15551234567",WA_VERIFY_TOKEN="test",WA_TOKEN="test",WA_GRAPH_VERSION="vTest",
              WA_REQUEST_TEMPLATE="request",WA_CHANGE_TEMPLATE="change"))
        env.start()
        self.addCleanup(env.stop)
        self.admin=service(dict(action="create",parties=[party("A",10),party("B",10),party("C",10),party("D",9),party("Solo",1,True)]))
        self.guest=dict(id=self.admin["id"],key=self.view()["passes"]["Solo"])

    def view(self):
        return service(dict(self.admin,action="view"))

    def test_account_survives_new_signin(self):
        with patch.object(identity,"verify",return_value=dict(sub="google-1",name="Guest",email="guest@example.com")):
            with self.assertRaises(ValueError):
                service(dict(self.guest,action="google",key="wrong"))
            first=service(dict(self.guest,action="google"))
            self.assertEqual(first["links"][0]["role"],"guest")
            self.assertEqual(first,service(dict(action="google")))
        with patch.object(identity,"verify",return_value=dict(sub="different",name="Guest",email="guest@example.com")):
            self.assertFalse(service(dict(action="google"))["links"])

    def callback(self,value):
        raw=json.dumps({"entry":[{"changes":[{"value":dict(metadata={"phone_number_id":"42"},**value)}]}]}).encode()
        with self.assertRaises(ValueError):
            whatsapp.webhook(Store(),raw,"invalid")
        sig=hmac.new(b"test",raw,hashlib.sha256).hexdigest()
        whatsapp.webhook(Store(),raw,"sha256="+sig)

    def test_offsite_alerts_and_delivery_receipt(self):
        url=service(dict(self.guest,action="wa_start"))["url"]
        join=parse_qs(urlsplit(url).query)["text"][0]
        self.callback({"messages":[{"from":"15550000001","text":{"body":join}}]})
        with patch.object(whatsapp,"send",return_value="mock-message") as send:
            service(dict(self.admin,action="propose",version=self.view()["version"],party=party("Late",1),front_only=True))
            self.assertEqual(send.call_args.args[1]["kind"],"request")
            prop=self.view()["pending"]["id"]
            service(dict(self.guest,action="respond",proposal=prop,accept=True))
            job=send.call_args.args[1]
            self.assertEqual(job["kind"],"change")
            self.assertNotEqual(job["old"],job["new"])
            self.assertEqual(send.call_count,2)
        self.callback({"statuses":[{"id":"mock-message","status":"delivered","biz_opaque_callback_data":job["callback"]}]})
        self.assertEqual(service(dict(self.guest,action="pass"))["wa_state"],"delivered")
        service(dict(self.guest,action="wa_stop"))
        self.assertFalse(service(dict(self.guest,action="pass"))["wa_connected"])
