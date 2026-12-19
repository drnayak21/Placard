import os
import tempfile
import unittest
from unittest.mock import patch
from app.service import Store, service
from app.wedding import sample


class ReturnTests(unittest.TestCase):
    def test_recovery_and_legacy_duplicates(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {"PLACECARD_DB":d+"/test.db","PLACECARD_TABLE":""}):
            first=sample()[0]
            second=dict(first,id="COPY")
            first["apart"]=[]
            second["apart"]=[]
            admin=service(dict(action="create", parties=[first,second]))
            def call(action,**fields):
                return service(dict(admin,action=action,**fields))
            profile=call("profile",name="Dhruv")
            self.assertEqual(admin,service(dict(action="login",**profile)))
            with self.assertRaises(ValueError):
                service(dict(action="login",name="Dhruv",code="wrong"))
            call("remove_copy",party_id="COPY",version=call("view")["version"])
            self.assertEqual(len(call("view")["parties"]),1)
            with self.assertRaisesRegex(ValueError,"already have a booking"):
                call("propose",party=dict(first,id="another"),version=call("view")["version"])
