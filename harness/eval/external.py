"""Flagsmith SDK policy for exporting and verifying external notebooks."""
import json
from typing import Literal

from pydantic import ConfigDict, Field

from .contracts import Immutable

KAGGLE_FLAG = "kaggle_eval_rules"
KaggleMode = Literal["benchmark", "head-to-head"]


class KagglePolicy(Immutable):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    modes: list[KaggleMode] = Field(min_length=1, max_length=2)
    max_cases: int = Field(ge=1, le=2000)
    max_models: int = Field(ge=2, le=12)

    def check(self, mode, case_count, model_count):
        if mode not in self.modes or case_count > self.max_cases or model_count > self.max_models:
            raise ValueError("The current Flagsmith Kaggle policy does not admit this packet")


KAGGLE_DEFAULT = KagglePolicy(modes=["benchmark", "head-to-head"], max_cases=100, max_models=4)


def kaggle_policy():
    from flagsmith import Flagsmith
    from harness.runtime import settings

    try:
        cfg = settings()
        flags = Flagsmith(environment_key=cfg["key"], api_url=cfg["url"] + "/api/v1/", request_timeout_seconds=4)
        state = flags.get_environment_flags()
        if state.is_feature_enabled(KAGGLE_FLAG):
            return KagglePolicy.model_validate_json(state.get_feature_value(KAGGLE_FLAG))
    except Exception:
        # Credentials and raw SDK errors belong to the operator, not notebook output.
        raise ValueError("Flagsmith Kaggle policy could not be read or validated") from None
    raise ValueError("Flagsmith has closed the Kaggle evaluation gate")
