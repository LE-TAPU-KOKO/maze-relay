import copy
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from harness.eval.contracts import Edition
from harness.eval.external import KAGGLE_DEFAULT, kaggle_policy
from harness.eval.registry import Registry
from harness.eval.storage import Ledger
from integrations.kaggle.runner import BASELINES, run_packet
from ops.capabilities import catalog, search
from ops.kaggle_bridge import make_packet, verify_result, write_bundle


class KaggleTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.registry = Registry()
        self.ledger = Ledger(self.root / "ledger.db", dsn="")
        self.edition = Edition(id="mini-maze", title="Mini maze", task="maze", verifier="maze-any-shortest-v1",
                               budget_ms=1000, source="test fixture", visibility="public",
                               cases=[{"id": "puzzle-one", "input": "S  ##   G", "expected": "Soo##o  G"},
                                      {"id": "puzzle-two", "input": "S       G"}],
                               models=list(BASELINES))
        _, models = self.registry.select(self.edition)
        self.seal = self.ledger.seal(self.edition, models)

    def packet(self, mode="head-to-head"):
        return make_packet(self.registry, self.ledger, self.seal, mode, None, KAGGLE_DEFAULT)[0]

    def verify(self, packet, raw, policy=KAGGLE_DEFAULT):
        return verify_result(self.registry, self.ledger, packet, raw, policy)

    def test_executable_notebook_and_duel(self):
        packet = self.packet()
        self.assertNotIn("expected", packet["cases"][0])
        write_bundle(packet, self.root, kernel="owner/notebook", dataset="owner/data")
        notebook = json.loads((self.root / "maze-relay.ipynb").read_text())
        code = {}
        previous = Path.cwd()
        try:
            os.chdir(self.root)
            for cell in notebook["cells"]:
                if cell["cell_type"] == "code":
                    exec(compile(cell["source"], "maze-relay.ipynb", "exec"), code)
        finally:
            os.chdir(previous)
        data = json.loads((self.root / "predictions.json").read_text())
        report = self.verify(packet, data)
        self.assertEqual(report["counts"], {"complete": 4})
        self.assertEqual(report["source"]["duels"], {"both-verified": 2})
        self.assertEqual(report["source"]["native_exposures"], 0)
        self.assertTrue(all(item["verified"] == 2 for item in report["scores"].values()))
        self.assertEqual(self.ledger.counts(self.seal), {"queued": 4})
        metadata = json.loads((self.root / "kernel-metadata.json").read_text())
        self.assertTrue(metadata["is_private"])
        self.assertFalse(metadata["enable_internet"])

    def test_coverage_revocation_and_untrusted_predictions(self):
        packet = self.packet("benchmark")
        receipts = self.root / "predictions.json"
        run_packet(packet, BASELINES, receipts)
        data = json.loads(receipts.read_text())
        for rewrite in (lambda value: value["results"].pop(),
                        lambda value: value["results"].append(value["results"][0]),
                        lambda value: value["results"][0].update({"case": "elsewhere"}),
                        lambda value: value.update({"packet": "0" * 64})):
            changed = copy.deepcopy(data)
            rewrite(changed)
            with self.assertRaises(ValueError):
                self.verify(packet, changed)
        forged = copy.deepcopy(packet)
        forged["cases"][0]["input"] = "S       G"
        with self.assertRaises(ValueError):
            self.verify(forged, data)
        with self.assertRaises(ValueError):
            self.verify(packet, data, KAGGLE_DEFAULT.model_copy(update={"max_cases": 1}))
        data["results"][0]["prediction"] = None
        report = self.verify(packet, data)
        self.assertFalse(report["receipts"][0]["result"]["verified"])
        self.assertEqual(report["source"]["duels"], {})

    def test_private_edition_and_native_gate(self):
        private = self.edition.model_copy(update={"visibility": "private"})
        _, models = self.registry.select(private)
        seal = self.ledger.seal(private, models)
        with self.assertRaisesRegex(ValueError, "public"):
            make_packet(self.registry, self.ledger, seal, "head-to-head", None, KAGGLE_DEFAULT)
        flags = Mock()
        with patch("harness.runtime.settings", return_value={"key": "fake", "url": "http://local"}), \
             patch("flagsmith.Flagsmith") as sdk:
            sdk.return_value.get_environment_flags.return_value = flags
            flags.is_feature_enabled.return_value = False
            with self.assertRaisesRegex(ValueError, "closed"):
                kaggle_policy()
            flags.is_feature_enabled.return_value = True
            flags.get_feature_value.return_value = KAGGLE_DEFAULT.model_dump_json()
            self.assertEqual(kaggle_policy(), KAGGLE_DEFAULT)
            flags.get_feature_value.return_value = '{"max_cases":9999}'
            with self.assertRaisesRegex(ValueError, "validated"):
                kaggle_policy()
            sdk.return_value.get_environment_flags.side_effect = RuntimeError("private configuration")
            with self.assertRaisesRegex(ValueError, "validated"):
                kaggle_policy()

    def test_catalog_keeps_results_bounded_without_loading_skills(self):
        entries = catalog()
        self.assertGreaterEqual(len(entries), 100)
        matches = search(entries, "kaggle", "evaluate", 2)
        self.assertEqual(len(matches), 2)
        self.assertTrue(all(row["activation"] == "explicit" for row in matches))


if __name__ == "__main__":
    unittest.main()
