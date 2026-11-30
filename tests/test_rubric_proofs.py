from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from examples.same_device_cpu.study import COUNT, edition_for, run_phase
from harness.eval.contracts import fingerprint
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

    @patch("examples.same_device_cpu.study.draft")
    @patch("examples.same_device_cpu.study.Ledger")
    def test_reconciled_uncalibrated_aa_blocks_ab_before_draft(self, ledger, draft):
        edition=edition_for("cpu-proof-ab").model_dump(mode="json")
        ledger.return_value.get.return_value={"edition":edition}
        protocol={"studies":{"cpu-proof-ab":{"seal":"sealed-ab","fixture_digest":fingerprint(edition)}}}
        with TemporaryDirectory() as directory:
            result=Path(directory)/"cpu-proof-aa.json"
            result.write_text(json.dumps({
                "native":{"counts_reconciled":True,"calibrated":False},"decision":None,
            }),encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"verified A/A"):
                run_phase("cpu-proof-ab",Path(directory),protocol,None,"http://relay:8787")
        draft.assert_not_called()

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
