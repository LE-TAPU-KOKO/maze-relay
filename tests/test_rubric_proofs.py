from collections import Counter
from copy import deepcopy
import json
import unittest

from examples.same_device_cpu.study import COUNT, edition_for
from harness.tasks import grid_id, shortest
from ops.skill_review import DEFAULT, project


class RubricProofs(unittest.TestCase):
    def test_cpu_protocol_fixes_disjoint_balanced_inputs_and_model_roster(self):
        aa, ab = (edition_for(study) for study in ("cpu-proof-aa","cpu-proof-ab"))
        boards = set()
        for edition in (aa,ab):
            self.assertEqual(edition.models,("hrm","wsp"))
            self.assertEqual(edition.budget_ms,10000)
            self.assertEqual(Counter(case.group for case in edition.cases),
              {group:COUNT//4 for group in ("clean-short","clean-long","shifted-short","shifted-long")})
            self.assertTrue(all(shortest(case.input) for case in edition.cases))
            boards.update(grid_id(case.input) for case in edition.cases)
        self.assertEqual(len(boards),2*COUNT)
        self.assertEqual(edition_for("cpu-proof-aa"),aa)

    def test_portable_projection_requires_exact_source_and_outcome(self):
        evidence=json.loads(DEFAULT.read_text(encoding="utf-8"))
        compact=project(evidence)
        self.assertTrue(compact["stale_approval_refused_for_all"])
        self.assertTrue(compact["git_dependency_blocked_archive"])
        self.assertEqual(compact["stages"]["archive"],{"archived":True})
        altered=deepcopy(evidence)
        altered["transcript"][-1]["observed"]["archived"]=False
        with self.assertRaisesRegex(ValueError,"digest"):
            project(altered)
