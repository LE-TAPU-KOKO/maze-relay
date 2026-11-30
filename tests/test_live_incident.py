import json
import sqlite3
import unittest
from unittest.mock import Mock

from harness.eval.incident import affected_cohort, telemetry
from ops.live_incident import native_parity


class LiveIncidentTests(unittest.TestCase):
    def test_only_terminal_enrolled_current_boot_receipts_drive_containment(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE runs(receipt TEXT)")
        keys = {"edge":1,"control":2}
        for phase,native_id in keys.items():
            receipt = {"phase":phase,"experiment":native_id,"created":990,"boot":"same",
                       "mode":"serve","enrolled":True,"status":"complete","verified":phase=="control",
                       "reason":"verified" if phase=="control" else "incorrect-dispatch"}
            for change in ({},{},{},{},{"boot":"old"},{"created":0},{"experiment":3},
                           {"status":"running"},{"enrolled":False},{"mode":"shadow"}):
                db.execute("INSERT INTO runs VALUES(?)",(json.dumps(receipt|change),))
        snapshot = telemetry(db,"same",keys,now=1000)
        self.assertEqual(snapshot["cohorts"]["edge"]["failures"],{"incorrect-dispatch":4})
        self.assertEqual(snapshot["cohorts"]["control"]["verified"],4)
        self.assertEqual(affected_cohort(snapshot),"edge")
        snapshot["cohorts"]["control"]["verified"]=3
        self.assertIsNone(affected_cohort(snapshot))

    def test_native_projection_must_equal_live_decision_fields(self):
        ctl = Mock()
        full = {"id":6,"status":"running","updated_at":"stamp",
                "experiment_rollout":{"rollout_percentage":100,"audience":{}},
                "description":"Unprojected metadata"}
        projected = {"id":6,"status":"running","updated_at":"stamp","allocation":100}
        ctl.api.side_effect = [full,projected]
        _, parity = native_parity(ctl,{"edge":6})
        self.assertEqual(parity[0]["fields"],projected)
        self.assertLess(parity[0]["projected_bytes"],parity[0]["full_bytes"])
        ctl.api.side_effect = [full,projected|{"allocation":0}]
        with self.assertRaisesRegex(ValueError,"differs"):
            native_parity(ctl,{"edge":6})
