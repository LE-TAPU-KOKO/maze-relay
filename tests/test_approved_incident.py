from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from ops.approved_incident import ApprovedIncident, authorize


class ApprovedIncidentTest(unittest.TestCase):
    PROPOSAL = {"study":"audit-edge","action":"quarantine","approval":"c22528aa85e16014","writes":0,"after":True}

    def summary(self):
        return {"receipts":[{"tool":"inspect_studies"},
                            {"tool":"preview_incident","payload":self.PROPOSAL}]}

    @patch("ops.approved_incident.apply")
    @patch("ops.approved_incident.recommend")
    @patch("ops.approved_incident.inspect")
    @patch("ops.approved_incident.Platform")
    def test_refuses_mismatch_and_records_one_exact_live_attempt(self, platform, inspect, recommend, apply):
        platform.return_value.operator={"url":"http://127.0.0.1:8970"}
        before = {"studies":[{"study":"audit-edge","quarantined":False},
                             {"study":"audit-control","quarantined":False}]}
        after = {"studies":[{"study":"audit-edge","quarantined":True},
                            {"study":"audit-control","quarantined":False}]}
        inspect.side_effect=[before,after,before]
        recommend.return_value=self.PROPOSAL
        apply.return_value={"observed":{"enabled":True}}
        with tempfile.TemporaryDirectory() as directory:
            proof = Path(directory)/"review.json"
            with self.assertRaisesRegex(ValueError,"differs"):
                authorize(self.summary(),"wrong",proof)
            authorize(self.summary(),self.PROPOSAL["approval"],proof)
            agent = ApprovedIncident(proof,["audit-edge","audit-control"])
            with self.assertRaisesRegex(ValueError,"no human authorization"):
                agent.call("execute_approved",{"approval":"0"*16})
            apply.assert_not_called()
            args = {"approval":self.PROPOSAL["approval"]}
            self.assertEqual(agent.call("execute_approved",args)["cohorts"],
                             {"audit-edge":True,"audit-control":False})
            with self.assertRaisesRegex(ValueError,"already attempted"):
                agent.call("execute_approved",args)
        apply.assert_called_once_with("quarantine","audit-edge",self.PROPOSAL["approval"],
                                      actor="human-approved-agent")
