import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from harness.arena import arena_policy
from harness.benchmarks import edition_from_report
from harness.studies import STUDIES, generated_maze, schedule_digest, schedule_for
from harness.tasks import shortest


class ResearchLabTests(unittest.TestCase):
    def test_generated_mazes_are_seeded_and_in_declared_bands(self):
        for seed in (1, 49, 2601130):
            for long_route, (low, high) in ((False, (38, 53)), (True, (94, 154))):
                board = generated_maze(seed, long_route)
                self.assertEqual(board, generated_maze(seed, long_route))
                self.assertEqual(len(board), 900)
                self.assertLessEqual(low, len(shortest(board)) - 1)
                self.assertLessEqual(len(shortest(board)) - 1, high)

    def test_iteration_schedule_seals_distinct_balanced_cases(self):
        study = STUDIES["iteration-budget"]
        schedule = schedule_for("iteration-budget", study.count, study.seed)
        self.assertEqual(len({item["identity"] for item in schedule}), 144)
        self.assertEqual(len({item["puzzle"] for item in schedule}), 144)
        self.assertEqual(sum(item["stratum"] == "short" for item in schedule), 72)
        self.assertEqual(schedule_digest(schedule),
            "9cb68d4ba2a0b4bea65a2afa8bee8375f6928eab583a0e7054cd44ed4b85c854")

    def test_remote_arena_policy_closes_on_invalid_payload(self):
        flags = Mock()
        registry = {"hrm", "wsp", "wsp128"}
        def test_policy(value, enabled=True):
            flags.get_flag.return_value = SimpleNamespace(enabled=enabled, value=json.dumps(value))
            return arena_policy(flags, registry)
        policy = {"models": ["wsp", "wsp128"], "budget_ms": 1000}
        self.assertEqual(test_policy(policy), policy)
        self.assertIsNone(test_policy(policy, enabled=False))
        for models, budget in ((["unknown", "wsp"], 1000), (["wsp", "wsp"], 1000),
                               (["hrm", "wsp"], True), (["hrm", "wsp"], 100000)):
            self.assertIsNone(test_policy({"models": models, "budget_ms": budget}))

    def test_rank_only_complete_paired_results_and_share_tied_rank(self):
        report = {"status": "complete", "enrolled": 0, "pass": True,
                  "paired": {"held_out": {"pairs": 4, "verified": {"hrm": 4, "wsp": 4}}},
                  "scheduled_pairs": 4, "adapters": {"hrm": {}, "wsp": {}}, "manifest_sha256": "seal",
                  "seed": 4, "budget_ms": 20000, "safety": []}
        edition = edition_from_report("lab", "Lab", report)
        self.assertEqual([score["rank"] for score in edition["scores"]], [1, 1])
        with self.assertRaises(ValueError):
            edition_from_report("lab", "Lab", {**report, "scheduled_pairs": 5})
        with self.assertRaises(ValueError):
            edition_from_report("lab", "Lab", {**report, "enrolled": 1})
