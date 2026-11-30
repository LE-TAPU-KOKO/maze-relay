"""Decode the Flagsmith arena policy and construct the safe public roster."""
import json


DEFAULT_MODELS = ("hrm", "wsp")
DEFAULT_RULE = {"models":["hrm","wsp","wsp128"],"budget_ms":20000}


def arena_policy(flags, registry):
    """Return a validated remotely controlled policy or a closed verdict."""
    try:
        flag = flags.get_flag("arena_rules")
        if not flag.enabled:
            return None
        value = json.loads(flag.value)
        models = value["models"]
        budget = value["budget_ms"]
        if (
            not isinstance(models,list)
            or not 2 <= len(models) <= 8
            or not all(isinstance(key,str) and key in registry for key in models)
            or len(set(models)) != len(models)
            or type(budget) is not int
            or not 200 <= budget <= 90000
        ):
            return None
        return {"models":models,"budget_ms":budget}
    except Exception:
        return None
