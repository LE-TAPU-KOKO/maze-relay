import unittest

from harness.evaluation import pick_winner, perturb, paired_summary
from harness.policy import guard_reason
from harness.tasks import shortest


class EvaluationContract(unittest.TestCase):
    def test_wall_shift_is_deterministic_distinct_and_solvable(self):
        grid = "S   " + " ## " + " ## " + "   G"
        shifted = perturb(grid, 17, count=2)
        self.assertEqual(shifted, perturb(grid, 17, count=2))
        self.assertNotEqual(grid, shifted)
        self.assertEqual(grid.index("S"), shifted.index("S"))
        self.assertEqual(grid.index("G"), shifted.index("G"))
        self.assertTrue(shortest(shifted))
        self.assertEqual(sum(a != b for a, b in zip(grid, shifted)), 2)

    def test_race_prefers_verification_and_reports_time_ties(self):
        control = {"model": "hrm", "reason": "invalid_grid", "model_ms": 1, "path": []}
        candidate = {"model": "wsp", "reason": "verified", "model_ms": 100, "path": [1, 2]}
        self.assertEqual(pick_winner([control, candidate]), ("wsp", "only_verified"))
        other = dict(candidate, model="hrm")
        self.assertEqual(pick_winner([other, candidate]), (None, "tie"))
        self.assertEqual(pick_winner([dict(other, model_ms=99), candidate]), ("hrm", "fastest_verified"))

    def test_paired_summary_keeps_correctness_separate_from_speed(self):
        def outcome(model, success, ms):
            return {"model":model,"reason":"verified" if success else "invalid_grid","model_ms":ms}
        runs = [
            {"winner":"hrm","arena":[outcome("hrm",True,12),outcome("wsp",True,20)]},
            {"winner":"wsp","arena":[outcome("hrm",False,10),outcome("wsp",True,22)]},
            {"winner":None,"arena":[outcome("hrm",False,8),outcome("wsp",False,11)]},
        ]
        result = paired_summary(runs, ("hrm","wsp"))
        self.assertEqual(result["discordant"], {"hrm":0,"wsp":1})
        self.assertEqual(result["joint_verified"], 1)
        self.assertEqual(result["paired_latency_delta_ms"], 8)
        self.assertEqual(result["exact_mcnemar_p"], 1.0)

    def test_control_precedence(self):
        self.assertEqual(guard_reason(True,True,True,32),"emergency_stop")
        self.assertEqual(guard_reason(False,True,True,32),"segment_override")
        self.assertEqual(guard_reason(False,False,True,32),"weighted_terrain")
        self.assertEqual(guard_reason(False,False,False,32),"unsupported_pair_size")
        self.assertIsNone(guard_reason(False,False,False,30))
