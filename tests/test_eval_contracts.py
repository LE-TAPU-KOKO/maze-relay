import asyncio
import json
from pathlib import Path
import tempfile
import time
import unittest

from harness.eval.contracts import Edition
from harness.eval.clrs import prepare as prepare_lcs, score as score_lcs
from harness.eval.registry import Registry
from harness.eval.runner import evaluate
from harness.eval.storage import Ledger
from harness.eval.tasks import maze_input, maze_score
from harness.tasks import neighbours
from ops.suite import project


def intent(visibility="private"):
    return Edition.model_validate({"id":"intent-eval","title":"Routing contract","task":"intent",
        "verifier":"banking77-label-v1","budget_ms":5000,"visibility":visibility,"source":"test-case",
        "models":["word-nb","character-centroid"],
        "cases":[{"id":"route-zero","input":"Where is my card?","expected":0}]})


class GenericEvaluation(unittest.TestCase):
    def test_clrs_verifies_only_the_final_exact_matrix(self):
        prompt = "lcs_length:\nstring: [0 1], key: [0 0], initial_trace: [[1 1], [-1 -1]]\ntrace | b:"
        answer = "[[1 1], [0 2]]"
        value, reference = prepare_lcs(prompt, answer)
        self.assertTrue(score_lcs(value, answer, reference).verified)
        self.assertFalse(score_lcs(value, "[[1 1], [0 0]]", reference).verified)
        self.assertFalse(score_lcs(value, "[[1 1], [0 2]] | [[1 1], [0 2]]", reference).verified)
        with self.assertRaises(ValueError):
            prepare_lcs(prompt, "[[1 1], [0]]")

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

    def test_maze_distinguishes_a_valid_alternate_from_the_canonical_answer(self):
        board = "S   #   G"
        canonical = "Soo #o  G"
        alternate = "S  o# ooG"
        value, reference = maze_input(board, canonical)
        self.assertTrue(maze_score(value,alternate,reference).verified)
        self.assertFalse(maze_score(value,alternate,reference).checks["canonical_exact"])
        self.assertTrue(maze_score(value,canonical,reference).checks["canonical_exact"])

    def test_compute_lane_claims_only_the_requested_model(self):
        edition = intent()
        _,models = self.registry.select(edition)
        seal = self.ledger.seal(edition,models)
        self.assertEqual(self.ledger.claim(seal,60,"word-nb")[1],"word-nb")
        self.assertIsNone(self.ledger.claim(seal,60,"word-nb"))
        self.assertEqual(self.ledger.claim(seal,60)[1],"character-centroid")

    def test_hero_uses_an_archived_verified_path_and_a_real_dead_end(self):
        web = Path(__file__).resolve().parents[1]/"web"
        hero = json.loads((web/"scene/maze-553.json").read_text())
        edition = json.loads((web/"data/eval/maze-full-holdout.json").read_text())
        case = next(row for row in edition["cases"] if row["id"]==hero["case"])
        receipt = next(row["result"] for row in edition["receipts"] if row["model"]=="wsp" and row["result"]["case"]==hero["case"])
        self.assertTrue(receipt["verified"])
        self.assertEqual(hero["grid"],case["input"])
        self.assertEqual(hero["verified"],receipt["output"])
        branch = hero["illustrative"]
        self.assertEqual(set(branch)&set(hero["verified"]),{branch[0]})
        for first,second in zip(branch,branch[1:]):
            self.assertIn(second,neighbours(first,30))
            self.assertNotEqual(hero["grid"][second],"#")
        self.assertEqual([cell for cell in neighbours(branch[-1],30) if hero["grid"][cell]!="#"],[branch[-2]])
