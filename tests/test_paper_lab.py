from pathlib import Path
import tempfile
import unittest

from harness.arrival_clock import WINDOW_SECONDS, claim, connection, create, offset_for, status
from ops.job import route
from ops.paper import hanoi_valid, sudoku_valid


class PaperLabTests(unittest.TestCase):
    def test_seeded_clock_does_not_backfill_expired_slots(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "arrivals.sqlite3"
            config = {"seed": 101, "start_at": 1000}
            due = config["start_at"] + offset_for(config["seed"], 0)
            with connection(path) as db:
                create(db, config, 3)
            with connection(path) as db:
                self.assertIsNone(claim(db, due - 1))
            with connection(path) as db:
                self.assertEqual(claim(db, due)["position"], 0)
            with connection(path) as db:
                self.assertIsNone(claim(db, due + 1))
            third_start = config["start_at"] + 2 * WINDOW_SECONDS
            with connection(path) as db:
                db.execute("UPDATE windows SET state='accepted' WHERE position=0")
            with connection(path) as db:
                self.assertEqual(claim(db, third_start + offset_for(config["seed"], 2))["position"], 2)
            self.assertEqual(status(path)["counts"], {"accepted": 1, "missed": 1, "sending": 1})

    def test_tools_are_selected_for_one_job(self):
        result = route("incident","paper-traffic")
        self.assertEqual(result["tool"], "ops.agent diagnose")
        self.assertEqual(result["extensions"], [])
        self.assertEqual(result["flag"], "paper_holdout_route")

    def test_independent_task_checks(self):
        self.assertTrue(hanoi_valid(1, [(1,0,2)]))
        self.assertFalse(hanoi_valid(1, [(1,0,0)]))
        self.assertTrue(sudoku_valid("0"*81, "".join(
            "".join("123456789"[(x + 3*y + y//3)%9] for x in range(9)) for y in range(9)
        )))
        self.assertFalse(sudoku_valid("0"*81, "1"*81))
