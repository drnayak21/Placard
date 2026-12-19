import unittest
from app.handler import ACCESSIBLE, CAPACITY, NEED_ACCESS, TABLES, propose


class PlanTests(unittest.TestCase):
    def test_decline_selects_another_guest(self):
        plan = propose(3, True, declined=["Mira"])
        self.assertEqual([m["guest"] for m in plan["moves"]], ["Kabir", "Isha"])
        self.assertFalse(propose(3, True, declined=["Mira", "Kabir"])["feasible"])

    def test_confirmed_family_stays_together(self):
        seating = {t: list(g) for t, g in TABLES.items()}
        seating[ACCESSIBLE].append("New arrival")
        self.assertFalse(propose(4, True, seating)["feasible"])

    def test_default_family(self):
        plan = propose(3, True)
        self.assertTrue(plan["feasible"])
        self.assertEqual(plan["target"], ACCESSIBLE)
        self.assertEqual(len(plan["moves"]), 2)

    def test_six_tables_and_capacity(self):
        self.assertEqual(len(TABLES), 6)
        self.assertTrue(all(len(guests) <= CAPACITY for guests in TABLES.values()))
        self.assertTrue(all(CAPACITY == 6 for _ in TABLES))

    def test_every_offered_party_size_and_access_option(self):
        for size in range(1, 9):
            for access in (False, True):
                with self.subTest(size=size, access=access):
                    plan = propose(size, access)
                    targets = [ACCESSIBLE] if access else list(TABLES)
                    possible_moves = []
                    for target in targets:
                        needed = max(0, len(TABLES[target]) + size - CAPACITY)
                        movable = len([g for g in TABLES[target] if g not in NEED_ACCESS])
                        vacancies = sum(CAPACITY - len(g) for t, g in TABLES.items() if t != target)
                        if size <= CAPACITY and needed <= min(movable, vacancies):
                            possible_moves.append(needed)
                    self.assertEqual(plan["feasible"], bool(possible_moves))
                    if not plan["feasible"]:
                        continue
                    self.assertEqual(len(plan["moves"]), min(possible_moves))
                    seating = {t: list(names) for t, names in TABLES.items()}
                    for move in plan["moves"]:
                        seating[move["source"]].remove(move["guest"])
                        seating[move["destination"]].append(move["guest"])
                    seating[plan["target"]].extend(["family"] * size)
                    self.assertTrue(all(len(g) <= CAPACITY for g in seating.values()))
                    self.assertTrue(NEED_ACCESS.issubset(seating[ACCESSIBLE]))
                    if access:
                        self.assertEqual(plan["target"], ACCESSIBLE)

    def test_second_booking_uses_updated_seating(self):
        seating = {t: list(guests) for t, guests in TABLES.items()}
        first = propose(3, True, seating)
        self.assertTrue(first["feasible"])
        for move in first["moves"]:
            seating[move["source"]].remove(move["guest"])
            seating[move["destination"]].append(move["guest"])
        seating[first["target"]].extend(["Nayak 1", "Nayak 2", "Nayak 3"])
        second = propose(2, False, seating)
        self.assertTrue(second["feasible"])
        updated = {t: list(guests) for t, guests in seating.items()}
        for move in second["moves"]:
            updated[move["source"]].remove(move["guest"])
            updated[move["destination"]].append(move["guest"])
        updated[second["target"]].extend(["Rao 1", "Rao 2"])
        self.assertTrue(all(len(guests) <= CAPACITY for guests in updated.values()))
        self.assertTrue(all(len(guests) <= CAPACITY for guests in updated.values()))

    def test_party_over_table_capacity_is_infeasible(self):
        plan = propose(7, False)
        self.assertFalse(plan["feasible"])
        self.assertIn("six", plan["reason"])

    def test_rejects_duplicate_guests_in_current_seating(self):
        bad = {t: list(g) for t, g in TABLES.items()}
        bad["Table 2"].append("Leela")
        with self.assertRaises(ValueError):
            propose(2, False, bad)


if __name__ == "__main__":
    unittest.main()
