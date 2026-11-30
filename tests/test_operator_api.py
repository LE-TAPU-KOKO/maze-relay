import tempfile
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from fastapi.testclient import TestClient

from harness import service
from harness.eval.contracts import Edition
from harness.eval.registry import Registry
from harness.eval.storage import Ledger as EvaluationLedger
from harness.store import Ledger


class OperatorAPI(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.ledger=Ledger(Path(temp.name)/"test.sqlite3")
        self.app=service.app
        self.flags=Mock()
        self.flags.get_flag.return_value=SimpleNamespace(value="hrm",enabled=True,variant="control",
            experiment=SimpleNamespace(id=3,in_experiment=True))
        self.worker=SimpleNamespace(infer=AsyncMock(return_value={"prediction":"", "model_ms":1}))
        self.sdk=Mock()
        runtime={"active":set(),"workers":{"hrm":self.worker},"shadow":{},"arena_busy":False,
                 "cfg":{"sim_token":"test-token","session":"test-key"},"boot":"test-boot","limit":20,
                 "ledger":self.ledger,"sdk":self.sdk,"outbox_error":None}
        context=patch.multiple(self.app,create=True,**runtime)
        context.start()
        self.addCleanup(context.stop)
        self.client=TestClient(self.app)
        self.addCleanup(self.client.close)
        self.auth={"Authorization":"Bearer test-token"}
        self.payload={"simulated_user":"qa","grid":"S"+" "*898+"G",
                      "intent":"evaluate","request_id":str(uuid.uuid4()),"mode":"serve"}

    def test_evaluation_has_zero_exposures_even_when_the_flag_is_running(self):
        with patch.object(service,"resolve_policy",AsyncMock(return_value=(self.flags,{},None))):
            result=self.client.post("/api/solve",headers=self.auth,json=self.payload)
        self.assertEqual(result.status_code,200)
        self.assertFalse(result.json()["enrolled"])
        self.assertEqual(result.json()["served"],"rescue")
        self.sdk.get_experiment_flag.assert_not_called()
        sampled=self.client.get("/api/operator/telemetry",headers=self.auth)
        self.assertEqual(sampled.status_code,200)
        self.assertEqual(sampled.json()["sample"],0)
        with self.ledger.db() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM trials").fetchone()[0],0)
            self.assertEqual(connection.execute("SELECT count(*) FROM outbox").fetchone()[0],0)

    def test_operator_routes_and_intents_are_private(self):
        self.assertEqual(self.client.get("/api/operator/routing").status_code,403)
        raw="a"*24
        self.client.cookies.set("maze_session",raw+"."+service.signed(raw))
        self.assertEqual(self.client.post("/api/solve",json=self.payload).status_code,403)

    def test_replaying_arena_containment_preserves_the_http_result(self):
        self.payload["mode"]="arena"
        with patch.object(service,"resolve_policy",AsyncMock(return_value=(self.flags,{},"segment_override"))):
            statuses=[self.client.post("/api/solve",headers=self.auth,json=self.payload) for _ in range(2)]
        for status in statuses:
            self.assertEqual(status.status_code,409)
            self.assertEqual(status.json()["detail"],"segment_override")

    def test_private_edition_and_enrollment_boundaries(self):
        store = EvaluationLedger(self.ledger.path.with_name("eval.sqlite3"), dsn="")
        edition = Edition.model_validate({"id":"bank-private","title":"Private banking trial","task":"intent",
            "verifier":"banking77-label-v1","budget_ms":1000,"visibility":"private","source":"test",
            "models":["word-nb","character-centroid"],"cases":[{"id":"qa-case","input":"Help with a card","expected":0}]})
        with patch.multiple(self.app, create=True, eval_store=store, eval_registry=Registry()):
            body = edition.model_dump(mode="json")
            self.assertEqual(self.client.post("/api/eval/editions",json=body).status_code,403)
            result = self.client.post("/api/eval/editions",headers=self.auth,json=body)
            self.assertEqual(result.status_code,201)
            path = "/api/eval/editions/" + result.json()["seal"] + "/cases"
            self.assertNotIn("expected", self.client.get(path,headers=self.auth).json()["cases"][0])
            raw = "a"*24
            self.client.cookies.set("maze_session",raw+"."+service.signed(raw))
            with patch.object(service.app.sdk,"get_identity_flags",return_value=self.flags):
                self.assertEqual(self.client.get(path).status_code,404)
            self.assertEqual(self.client.post("/api/eval/serve",json={"study":"intent-aa","case":"qa-case"}).status_code,403)
            self.sdk.get_experiment_flag.assert_not_called()

    def test_runtime_probes_use_distinct_traits_without_experiments(self):
        self.assertEqual(self.client.get("/api/runtime/policy").status_code,401)
        raw="a"*24
        self.client.cookies.set("maze_session",raw+"."+service.signed(raw))
        async def lookup(identity,traffic,sla,deadline):
            self.assertTrue(identity.endswith(("-preview-standard","-preview-strict","-preview-shifted")))
            return self.flags,{"traffic":traffic,"sla_ms":sla},"segment_override" if traffic=="shifted" else None
        with patch.object(service,"resolve_policy",side_effect=lookup) as resolve:
            response=self.client.get("/api/runtime/policy")
        self.assertEqual(response.status_code,200)
        self.assertEqual(resolve.call_count,3)
        self.assertEqual(response.headers["cache-control"],"private, no-store")
        data=response.json()
        self.assertEqual(data["profiles"]["strict"]["sla_ms"],1499)
        self.assertEqual(data["profiles"]["standard"]["route"],"hrm")
        self.assertEqual(data["profiles"]["shifted"]["route"],"rescue")
        self.sdk.get_experiment_flag.assert_not_called()
