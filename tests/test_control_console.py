from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from ops import control_console


ORIGIN = "http://127.0.0.1:8799"


class OperatorConsole(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.keys = Path(folder.name)
        control_console.provision(self.keys)
        self.client = TestClient(control_console.create_app(ORIGIN, self.keys),base_url=ORIGIN)
        self.addCleanup(self.client.close)
        studies = patch.object(control_console,"registered",return_value={"example-aa":{}})
        studies.start()
        self.addCleanup(studies.stop)
        self.target = {"study":"example-aa","action":"start"}
        self.review = self.target | {"digest":"0"*16}

    def sign_in(self, role):
        return self.client.post("/api/session",json={"key":(self.keys/role).read_text()},headers={"Origin":ORIGIN})

    def test_reviewer_can_preview_and_cannot_apply(self):
        with patch.object(control_console,"plan",return_value=self.target) as plan, patch.object(control_console,"apply") as apply:
            self.assertEqual(self.client.get("/api/session").status_code,401)
            self.assertEqual(self.sign_in("reviewer").json(),{"role":"reviewer"})
            self.assertEqual(self.client.post("/api/proposal",json=self.target,headers={"Origin":ORIGIN}).status_code,200)
            self.assertEqual(self.client.post("/api/decision",json=self.review,headers={"Origin":ORIGIN}).status_code,403)
            plan.assert_called_once_with("start","example-aa")
            apply.assert_not_called()

    def test_operator_mutation_requires_exact_origin_and_live_digest(self):
        self.assertEqual(self.sign_in("operator").status_code,200)
        with patch.object(control_console,"apply",side_effect=ValueError("Approval is stale")) as apply:
            self.assertEqual(self.client.post("/api/decision",json=self.review).status_code,403)
            self.assertEqual(self.client.post("/api/decision",json=self.review,headers={"Origin":"https://elsewhere.invalid"}).status_code,403)
            self.assertEqual(self.client.post("/api/decision",json=self.review,headers={"Origin":ORIGIN}).status_code,409)
            apply.assert_called_once_with("start","example-aa","0"*16,actor="browser-operator")
