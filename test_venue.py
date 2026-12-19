import os
import tempfile
import unittest
from unittest.mock import patch

from app.service import Store, service
from app.wedding import DEFAULT_VENUE


def party(name, n, front=False, flex=False):
    return dict(id=name, name=name, guests=[f"{name} guest {i+1}" for i in range(n)],
                wheel=0, warm=False, front=front, flex=flex, apart=[])


class VenueTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, {"PLACECARD_DB": tmp.name + "/weddings.db", "PLACECARD_TABLE": ""})
        env.start()
        self.addCleanup(env.stop)

    def test_custom_venue_is_separate_and_persisted(self):
        venue = {"table_count": 12, "seats_per_table": 8}
        admin = service(dict(action="create", venue=venue))
        first = service(dict(admin, action="view"))
        self.assertEqual(first["venue"], venue)
        self.assertEqual(first["parties"], [])
        self.assertEqual([(t["id"], t["capacity"], t["used"]) for t in first["tables"]],
                         [(i, 8, 0) for i in range(1, 13)])
        service(dict(admin, action="propose", party=party("Family", 8), version=first["version"], target_id=12))
        proposed = service(dict(admin, action="view"))
        service(dict(admin, action="confirm", version=proposed["version"]))
        final = service(dict(admin, action="view"))
        guest = service(dict(action="pass", id=admin["id"], key=final["passes"]["Family"]))
        self.assertEqual(guest["table"], 12)
        self.assertEqual(guest["tables"][-1]["used"], 8)
        self.assertEqual(guest["tables"][-1]["capacity"], 8)
        other = service(dict(action="create", venue={"table_count": 2, "seats_per_table": 3}))
        self.assertEqual(len(service(dict(other, action="view"))["tables"]), 2)
        self.assertEqual(len(service(dict(admin, action="view"))["tables"]), 12)

    def test_custom_limits_enforced(self):
        for settings in (None, {"table_count": 101, "seats_per_table": 8},
                         {"table_count": 2, "seats_per_table": 0},
                         {"table_count": True, "seats_per_table": 8},
                         {"table_count": 1.5, "seats_per_table": 8}):
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                service(dict(action="create", venue=settings))
        venue = {"table_count": 2, "seats_per_table": 4}
        admin = service(dict(action="create", venue=venue))
        with self.assertRaisesRegex(ValueError, "one table"):
            service(dict(admin, action="propose", version=1, party=party("Large", 5)))
        with self.assertRaisesRegex(ValueError, "this wedding"):
            service(dict(admin, action="propose", version=1, party=party("Small", 2), target_id=3))
        with self.assertRaisesRegex(ValueError, "8 seats"):
            service(dict(action="create", venue=venue, parties=[party("A", 4), party("B", 4), party("C", 1)]))

    def test_demos_and_legacy_use_the_original_venue(self):
        admin = service(dict(action="create"))
        row = Store().read(admin["id"])
        original_passes = row["passes"].copy()
        row.pop("venue")
        Store().save(row, row["version"])
        old = service(dict(admin, action="view"))
        self.assertEqual(old["passes"], original_passes)
        self.assertEqual(old["venue"], DEFAULT_VENUE)
        self.assertEqual(sum(len(p["guests"]) for p in old["parties"]), 400)
        self.assertEqual(len(old["tables"]), 42)
        self.assertEqual(sum(t["capacity"] for t in old["tables"]), 420)

    def test_families_still_move_only_with_consent(self):
        venue = {"table_count": 5, "seats_per_table": 2}
        seed = [party(n, 2, True) for n in "ABC"] + [party("D", 1, True), party("Movable", 1, True, True)]
        admin = service(dict(action="create", venue=venue, parties=seed))
        floor = service(dict(admin, action="view"))
        old = floor["seats"]["Movable"]
        guest = dict(id=admin["id"], key=floor["passes"]["Movable"])
        service(dict(admin, action="propose", version=floor["version"], party=party("Late", 1, True), front_only=True))
        before = service(dict(guest, action="pass"))
        self.assertEqual(before["table"], old)
        self.assertEqual(before["request"]["to"], 5)
        after = service(dict(guest, action="respond", proposal=before["request"]["id"], accept=True))
        self.assertEqual(after["table"], 5)
        self.assertEqual(service(dict(admin, action="view"))["seats"]["Late"], old)
