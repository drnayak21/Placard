import json, os, tempfile, unittest
from unittest.mock import patch
from app.handler import handler
from app.service import service

class ReleaseTests(unittest.TestCase):
    def test_local_http_contract_and_guest_permission(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {'PLACECARD_DB':d+'/test.db'}):
            def call(body):
                return handler({'path':'/service','httpMethod':'POST','body':json.dumps(body)},None)
            self.assertEqual(call({'action':'providers'})['statusCode'],200)
            created=json.loads(call({'action':'create','venue':{'table_count':4,'seats_per_table':2}})['body'])
            floor=json.loads(call({'action':'view',**created})['body'])
            self.assertEqual(len(floor['tables']),4)
            denied=call({'action':'configure','id':created['id'],'key':floor['invite'],'version':floor['version'],'venue':{'table_count':8,'seats_per_table':2}})
            self.assertEqual(denied['statusCode'],400)
            self.assertEqual(len(service({'action':'view',**created})['tables']),4)
