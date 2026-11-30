import tempfile
import unittest
import uuid
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from fastapi.testclient import TestClient

from harness import service
from harness.eval.contracts import Edition
from harness.eval.external import STUDIO_DEFAULT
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

    def test_studio_gate_capacity_retry_and_private_ownership(self):
        store = EvaluationLedger(self.ledger.path.with_name("studio.sqlite3"), dsn="")
        policy = STUDIO_DEFAULT.model_copy(update={"owner_jobs":2, "total_jobs":4})
        self.flags.is_feature_enabled.side_effect = lambda key: key == "race_access"
        self.flags.get_feature_value.return_value = policy.model_dump_json()
        self.sdk.get_identity_flags.return_value = self.flags
        path = "/api/eval/studio"
        body = {"id":"studio-test","title":"Private Studio","task":"maze","verifier":"maze-any-shortest-v1",
                "budget_ms":1000,"visibility":"private","source":"pipeline test",
                "models":["kaggle-bfs","kaggle-astar"],"cases":[{"id":"test-board","input":"S  ##   G"}]}
        with patch.multiple(self.app, create=True, eval_store=store, eval_registry=Registry()):
            self.assertEqual(self.client.post(path,json=body).status_code,401)

            def become(n):
                raw = str(n)*24
                self.client.cookies.set("maze_session", raw+"."+service.signed(raw))

            become(1)
            self.assertFalse(self.client.get(path).json()["enabled"])
            self.assertEqual(self.client.post(path,json=body).status_code,409)
            self.flags.is_feature_enabled.return_value = True
            self.flags.is_feature_enabled.side_effect = None
            self.flags.get_feature_value.return_value = "{}"
            self.assertEqual(self.client.post(path,json=body).status_code,503)
            self.flags.get_feature_value.return_value = policy.model_dump_json()
            self.assertEqual(self.client.post(path,json={**body,"visibility":"public"}).status_code,422)
            created = self.client.post(path,json=body)
            self.assertEqual(created.status_code,201,created.text)
            self.assertEqual(created.headers["cache-control"],"private, no-store")
            first = created.json()["seal"]
            self.assertEqual(self.client.post(path,json=body).json()["seal"],first)
            self.assertEqual(self.client.post(path,json={**body,"id":"other-draft"}).status_code,429)
            cases = "/api/eval/editions/" + first + "/cases"
            self.assertNotIn("expected",self.client.get(cases).json()["cases"][0])
            become(2)
            self.assertEqual(self.client.get(cases).status_code,404)
            self.assertEqual(self.client.get("/api/eval/editions").json(),[])
            second = self.client.post(path,json=body)
            self.assertEqual(second.status_code,201)
            self.assertNotEqual(second.json()["seal"],first)
            become(3)
            self.assertEqual(self.client.post(path,json=body).status_code,429)
            become(1)
            for model in body["models"]:
                ordinal, _, lease = store.claim(first,30,model)
                self.assertTrue(store.finish(first,ordinal,model,lease,{"verified":True}))
            accepted = self.client.post(path,json={**body,"id":"next-draft"})
            self.assertEqual(accepted.status_code,201)
            self.flags.is_feature_enabled.side_effect = lambda key: key == "race_access"
            self.assertEqual(self.client.get(cases).status_code,200)
            self.assertEqual(self.client.post(path,json=body).status_code,409)
            self.sdk.get_experiment_flag.assert_not_called()

    def test_hosted_join_uses_exact_origin_and_secure_session(self):
        self.flags.is_feature_enabled.return_value = True
        self.sdk.get_identity_flags.return_value = self.flags
        environment = {"RELAY_PUBLIC_ORIGIN":"https://relay.example.com","LOCAL_EVENT":"0","EVENT_INVITE":"fixture"}
        with patch.dict(os.environ,environment):
            self.assertEqual(self.client.post("/api/join",headers={"Origin":"http://relay.example.com"},
                                              json={"invite":"fixture"}).status_code,403)
            joined = self.client.post("/api/join",headers={"Origin":"https://relay.example.com"},
                                      json={"invite":"fixture"})
        self.assertEqual(joined.status_code,200)
        self.assertIn("Secure",joined.headers["set-cookie"])
        self.assertIn("HttpOnly",joined.headers["set-cookie"])
