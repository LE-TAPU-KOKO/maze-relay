"""Load code only from the administrator's task and model registries."""
from dataclasses import dataclass
from importlib import import_module
import json
import os
from pathlib import Path
from typing import Callable

from harness.tasks import ROOT
from .contracts import Model, Verdict


@dataclass(frozen=True)
class Task:
    id: str
    name: str
    revision: str
    renderer: str
    prepare: Callable
    verify: Callable[..., Verdict]
    input_schema: dict
    output_schema: dict

    def public(self):
        return {"id": self.id, "name": self.name, "revision": self.revision,
                "renderer": self.renderer, "input_schema": self.input_schema,
                "output_schema": self.output_schema}


class Registry:
    def __init__(self, tasks_path=None, model_path=None):
        tasks_path = Path(tasks_path or os.getenv("EVAL_TASKS", ROOT / "configs/tasks.json"))
        model_path = Path(model_path or os.getenv("EVAL_MODELS", ROOT / "configs/models.json"))
        self.tasks = {}
        for item in json.loads(tasks_path.read_text(encoding="utf-8")):
            module, attr = item.split(":")
            task = getattr(import_module(module), attr)
            if not isinstance(task, Task) or task.id in self.tasks:
                raise ValueError("Invalid or duplicate task entry")
            self.tasks[task.id] = task
        self.models = {}
        for raw in json.loads(model_path.read_text(encoding="utf-8")):
            model = Model.model_validate(raw)
            if model.task not in self.tasks or model.id in self.models:
                raise ValueError("Model references an unknown task or duplicates an existing model")
            self.models[model.id] = model

    def select(self, edition):
        task = self.tasks.get(edition.task)
        if task is None or task.revision != edition.verifier:
            raise ValueError("Unknown task or verifier revision")
        models = []
        for key in edition.models:
            model = self.models.get(key)
            if model is None or model.task != task.id or not model.ready:
                raise ValueError(f"Incompatible or unavailable model: {key}")
            models.append(model)
        for case in edition.cases:
            task.prepare(case.input, case.expected)
        return task, models
