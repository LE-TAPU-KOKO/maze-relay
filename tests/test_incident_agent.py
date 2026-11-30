import unittest
from unittest.mock import patch

from ops.incident_agent import Workbench, recommend


LIVE = {"connected":True,"studies":[{"study":"edge","environment":"a"*12,"segment":17,
        "quarantined":False,"native":{"id":4,"status":"running","updated_at":"t1"}}]}
PLAN = {"environment_hash":"a"*12,"native_id":4,"payload":{"segment":17,"enabled":True},
        "before":{"status":"running","updated":"t1"},"proof":{"policy":{"enabled":False}},"approval":"c"*16}


class IncidentReview(unittest.TestCase):
    def test_cannot_preview_before_read_or_expose_a_write_tool(self):
        desk = Workbench(["edge"])
        listed = desk.response({"id":1,"method":"tools/list"})["result"]["tools"]
        self.assertEqual([tool["name"] for tool in listed],["inspect_studies","preview_incident"])
        self.assertTrue(all(tool["annotations"]["readOnlyHint"] for tool in listed))
        with self.assertRaisesRegex(ValueError,"Inspect"):
            desk.call("preview_incident",{"action":"quarantine","study":"edge"})
        with self.assertRaisesRegex(ValueError,"Unknown"):
            desk.call("apply",{"approval":"c"*16})

    def test_plan_is_bound_to_native_read_and_policy(self):
        with patch("ops.incident_agent.plan",return_value=PLAN) as planner:
            result = recommend(LIVE,"quarantine","edge")
            self.assertEqual(result["approval"],"c"*16)
            self.assertEqual(result["writes"],0)
            self.assertIs(result["after"],True)
            planner.assert_called_once_with("quarantine","edge",None)
        for updated in ({"environment_hash":"b"*12}, {"before":{"updated":"t2","status":"running"}},
                        {"payload":{"segment":99,"enabled":True}}, {"proof":{"policy":{"enabled":True}}}):
            with self.subTest(updated=updated), patch("ops.incident_agent.plan",return_value=PLAN | updated):
                with self.assertRaisesRegex(ValueError,"drifted"):
                    recommend(LIVE,"quarantine","edge")

    def test_healthy_or_ambiguous_scope_never_reaches_plan(self):
        for data, action, key in ((LIVE,"quarantine",None),(LIVE,"restore","edge"),
                                  (LIVE | {"connected":False},"quarantine","edge")):
            with self.subTest(action=action,key=key), patch("ops.incident_agent.plan") as planner:
                with self.assertRaises(ValueError):
                    recommend(data,action,key)
                planner.assert_not_called()
        self.assertEqual(recommend(LIVE,"hold"),{"action":"hold","writes":0})
