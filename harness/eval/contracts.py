"""Immutable task, model and benchmark edition contracts."""
import hashlib
import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints, model_validator

Key = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]{1,47}$")]
Digest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Revision = Annotated[str, StringConstraints(min_length=1, max_length=80)]


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)


def fingerprint(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


class Immutable(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Case(Immutable):
    id: Key
    input: JsonValue
    expected: JsonValue = None
    group: Key = "default"


class Edition(Immutable):
    id: Key
    title: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    task: Key
    verifier: Revision
    budget_ms: int = Field(ge=100, le=180000)
    visibility: Literal["private", "public"] = "private"
    source: Annotated[str, StringConstraints(min_length=1, max_length=400)]
    cases: tuple[Case, ...] = Field(min_length=1, max_length=2000)
    models: tuple[Key, ...] = Field(min_length=2, max_length=12)

    @model_validator(mode="after")
    def unique_keys(self):
        if len({case.id for case in self.cases}) != len(self.cases):
            raise ValueError("Case identifiers must be unique")
        if len(set(self.models)) != len(self.models):
            raise ValueError("Model revisions must be unique")
        return self


class Model(Immutable):
    id: Key
    label: str
    task: Key
    revision: Revision
    digest: Digest
    source: str
    entry: Annotated[str, StringConstraints(pattern=r"^[a-zA-Z_][\w.]*:[a-zA-Z_]\w*$")]
    device: Literal["cpu", "gpu", "remote"] = "cpu"
    ready: bool = True
    release_eligible: bool = True

    def public(self):
        return self.model_dump(exclude={"entry"})


class Verdict(Immutable):
    verified: bool
    reason: Key
    output: JsonValue = None
    checks: dict[str, bool] | None = None
