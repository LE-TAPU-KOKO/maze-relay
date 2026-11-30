import asyncio
from pathlib import Path
import tempfile
import time
import unittest

from harness.eval.contracts import Edition
from harness.eval.registry import Registry
from harness.eval.runner import evaluate
from harness.eval.storage import Ledger
from ops.suite import project


def intent(visibility="private"):
    return Edition.model_validate({"id":"intent-eval","title":"Routing contract","task":"intent",
        "verifier":"banking77-label-v1","budget_ms":5000,"visibility":visibility,"source":"test-case",
        "models":["word-nb","character-centroid"],
        "cases":[{"id":"route-zero","input":"Where is my card?","expected":0}]})


class GenericEvaluation(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.ledger=Ledger(Path(temp.name)/"evaluation.sqlite",dsn="")
        self.registry=Registry()

    def test_lease_recovery_rejects_stale_holder(self):
        edition=intent()
        _,models=self.registry.select(edition)
        seal=self.ledger.seal(edition,models)
        self.assertEqual(seal,self.ledger.seal(edition,models))
        ordinal,model,expired=self.ledger.claim(seal,-1)
        new_ordinal,new_model,live=self.ledger.claim(seal,30)
        self.assertEqual((ordinal,model),(new_ordinal,new_model))
        self.assertFalse(self.ledger.finish(seal,ordinal,model,expired,{"verified":False}))
        self.assertTrue(self.ledger.finish(seal,ordinal,model,live,{"verified":True}))
        self.assertEqual(self.ledger.counts(seal),{"complete":1,"queued":1})
        with self.assertRaises(ValueError):
            project(self.ledger,seal,public=True)

    def test_ranked_intent_does_not_send_expected_label_to_model(self):
        edition=intent("public")
        task,models=self.registry.select(edition)
        class Worker:
            async def infer(self,payload,deadline):
                self.payload=payload
                return {"prediction":0,"model_ms":0.05}
        worker=Worker()
        entry=asyncio.run(evaluate(task,edition.cases[0],models[0],worker,edition.budget_ms))
        self.assertTrue(entry["verified"])
        self.assertEqual(worker.payload,"Where is my card?")
        seal=self.ledger.seal(edition,models)
        self.assertNotIn("expected",project(self.ledger,seal,public=True)["cases"][0])

    def test_cross_task_model_is_refused(self):
        edition=intent().model_copy(update={"models":("word-nb","wsp")})
        with self.assertRaisesRegex(ValueError,"Incompatible"):
            self.registry.select(edition)
