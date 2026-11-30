from hashlib import sha256
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from harness.eval.contracts import Edition
from harness.eval.registry import Registry


class ExternalConsumer(unittest.TestCase):
    def test_registry_mounted_consumer_supplies_independent_routes(self):
        directory=Path(__file__).resolve().parents[1]/"examples"/"flagged_consumer"
        with patch.object(sys,"path",[str(directory),*sys.path]):
            registry=Registry(directory/"tasks.json",directory/"models.json")
        edition=Edition.model_validate({"id":"consumer-check","title":"Mounted registry check","task":"dispatch",
          "verifier":"dispatch-label-v1","budget_ms":3000,"source":"Synthetic fixture",
          "models":["dispatch-v1","dispatch-v2"],"cases":[{"id":"manual-case","input":"express:remote","expected":"manual"}]})
        task,models=registry.select(edition)
        value,expected=task.prepare(edition.cases[0].input,edition.cases[0].expected)
        module=sys.modules["external_dispatch"]
        actual=sha256((directory/"external_dispatch.py").read_text(encoding="utf-8").encode()).hexdigest()
        for model,prediction,result in zip(models,("priority","manual"),(False,True)):
            self.assertEqual(model.digest,actual)
            adapter=getattr(module,model.entry.split(":")[1])()
            self.assertEqual(adapter.infer(value,0)[0],prediction)
            self.assertIs(task.verify(value,prediction,expected).verified,result)
