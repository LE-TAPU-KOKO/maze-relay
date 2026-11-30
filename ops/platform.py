"""CLI v2 is the sole management transport after local onboarding."""
import json
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import urlparse

from harness.tasks import STATE
from harness.arena import DEFAULT_RULE
from harness.eval.external import KAGGLE_DEFAULT, KAGGLE_FLAG, STUDIO_DEFAULT, STUDIO_FLAG
from harness.studies import STUDIES, LEGACY


def atomic_json(path, value, *, indent=2):
    import tempfile
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False, encoding="utf-8") as tmp:
        json.dump(value, tmp, indent=indent)
    os.replace(tmp.name, path)


class Platform:
    def __init__(self):
        self.operator = json.loads((Path(os.getenv("CONTROL_STATE", STATE)) / "operator.json").read_text())
        self.sdk = json.loads((STATE / "sdk.json").read_text())
        self.base = f"api/v1/environments/{self.sdk['key']}/"
        host = urlparse(self.operator["url"]).netloc
        scoped = "FLAGSMITH_API_KEY_" + host.replace("-", "__").replace(".", "_").replace(":", "_")
        self.env = {**os.environ, scoped: self.operator["management"],
                    "FLAGSMITH_API_URL": self.operator["url"], "FLAGSMITH_PROJECT": str(self.operator["project"]),
                    "FLAGSMITH_ENVIRONMENT": self.sdk["key"], "FLAGSMITH_NO_INPUT": "true"}
        self.bytes = 0
        self.calls = 0

    def cli(self, *args, body=None, projection=None):
        cmd = [self.operator["cli"], *map(str,args), "--json", "--yes"]
        if body is not None:
            cmd += ["--input", "-"]
        if projection:
            cmd += ["--jq", projection]
        try:
            p = subprocess.run(cmd, env=self.env, input=json.dumps(body) if body is not None else None,
                               capture_output=True, text=True, timeout=25, encoding="utf-8")
        except subprocess.TimeoutExpired:
            raise RuntimeError("Flagsmith CLI request timed out after 25 seconds") from None
        self.calls += 1
        self.bytes += len(p.stdout.encode())
        if p.returncode:
            msg = (p.stderr or p.stdout).replace(self.sdk["key"], "<env>").replace(self.operator["management"], "<key>")
            raise RuntimeError(msg[:900])
        try:
            return json.loads(p.stdout or "null")
        except json.JSONDecodeError:
            return p.stdout.strip()

    def api(self, suffix, method="GET", body=None, projection=None):
        return self.cli("api", self.base + suffix, "-X", method, body=body, projection=projection)


def items(result):
    return result.get("results", []) if isinstance(result, dict) else result


def feature(control, name, default=None, enabled=False):
    existing = control.cli("feature", "list")
    if not any(f["name"] == name for f in items(existing)):
        args = ["feature", "create", name]
        if enabled: args.append("--enabled")
        if default is not None: args += ["--value", default]
        control.cli(*args)
    return control.cli("feature", "get", name)


def option(control, name, key, value):
    options = control.cli("feature", "variant", "list", name)
    if not any(v.get("key")==key for v in items(options)):
        control.cli("feature", "variant", "add", name, "--key", key, "--value", value, "--weight", "0")
    options = items(control.cli("feature", "variant", "list", name))
    if any(not v.get("key") for v in options):
        raise ValueError(f"Unkeyed variation on {name}")
    variant = next(v for v in options if v["key"] == key)
    if str(variant.get("value")) != value:
        raise ValueError(f"Unexpected adapter for {name}/{key}")
    return variant


def segment(control, name, trait, value, operator="EQUAL"):
    rules = {"type":"ALL","conditions":[{"operator":operator,"property":trait,"value":value}],"rules":[]}
    return rules_segment(control,name,rules)


def rules_segment(control,name,rules):
    segments = items(control.cli("segment", "list"))
    for seg in segments:
        if seg["name"] == name:
            return seg
    return control.cli("segment", "create", name, "--rules", json.dumps(rules))


def strict_latency(control):
    lane=segment(control,"Strict latency · under 1500 ms","sla_ms","1500","LESS_THAN")
    target=["--segment",str(lane["id"])]
    try:
        current=control.cli("flag","get","solver_route",*target)
    except RuntimeError as error:
        if "no override" not in str(error).lower() and "404" not in str(error):raise
        control.cli("flag","update","solver_route",*target,"--enable","--value","hrm",
                    "--weight","weight_written=0")
        current=control.cli("flag","get","solver_route",*target)
    if current.get("value")!="hrm" or not current.get("enabled"):
        raise ValueError("Strict-latency override differs from expected HRM policy")
    return lane["id"]


def seed():
    ctl = Platform()
    if not any(w.get("status")=="connected" for w in items(ctl.api("warehouse-connections/"))):
        raise ValueError("Connect a warehouse first")
    pilot = segment(ctl, "Registered participants", "member", "yes")
    shifted = segment(ctl, "Shifted mazes", "traffic", "shifted")
    standard=rules_segment(ctl,"Standard experiment participants",{"type":"ALL","conditions":[
        {"operator":"EQUAL","property":"member","value":"yes"},
        {"operator":"GREATER_THAN_INCLUSIVE","property":"sla_ms","value":"1500"}],"rules":[]})
    for name in ["race_access","solver_safe_mode","solver_emergency_stop"]:
        feature(ctl,name)
    target=["--segment",str(pilot["id"])]
    try:
        ctl.cli("flag","get","race_access",*target)
    except RuntimeError as error:
        if "override" not in str(error).lower() and "404" not in str(error):
            raise
        ctl.cli("flag","update","race_access",*target,"--enable")
    metrics = items(ctl.api("experiment-metrics/"))
    metric_ids = {}
    for event, direction in [("maze_verified_in_budget","up"),("solver_rescue_used","down")]:
        metric = next((m for m in metrics if m["name"]==event),None)
        if metric is None:
            metric = ctl.api("experiment-metrics/","POST",{"name":event,"aggregation":"occurrence","direction":direction,
                                                              "definition":{"version":1,"event":event}})
        metric_ids[event] = metric["id"]
    phases = {}
    feature(ctl,"synthetic_arrivals","enabled",True)
    feature(ctl,"arena_rules",json.dumps(DEFAULT_RULE,separators=(",",":")),True)
    feature(ctl,KAGGLE_FLAG,KAGGLE_DEFAULT.model_dump_json())
    feature(ctl,STUDIO_FLAG,STUDIO_DEFAULT.model_dump_json())
    for phase, spec in STUDIES.items():
        name,flag,base_model = spec.title,spec.flag,spec.control
        audience = standard
        if phase not in LEGACY:
            audience = rules_segment(ctl,"Research · "+phase,{"type":"ALL","conditions":[
                {"operator":"EQUAL","property":"member","value":"yes"},
                {"operator":"EQUAL","property":"study","value":phase}],"rules":[]})
        f = feature(ctl,flag,base_model,True)
        v = option(ctl,flag,spec.variant,spec.candidate)
        rollout = {"enabled":True,"rollout_percentage":0,"feature_state_value":{"type":"string","value":base_model},
                   "multivariate_feature_state_values":[{"multivariate_feature_option":v["id"],"percentage_allocation":50}],
                   "audience":{"match":"any","segment_ids":[audience["id"]]}}
        existing = items(ctl.api("experiments/"))
        exp = next((e for e in existing if e["name"]==name),None)
        if exp is None:
            exp = ctl.api("experiments/","POST",{"feature":f["id"],"name":name,
                    "hypothesis":spec.hypothesis,
                    "metrics":[{"metric":mid,"expected_direction":"increase" if ev=="maze_verified_in_budget" else "not_increase"}
                               for ev,mid in metric_ids.items()],"experiment_rollout":rollout})
        phases[phase] = {"id":exp["id"],"flag":flag,"rollout":rollout,"variant_id":v["id"]}
    strict_id=strict_latency(ctl)
    manifest = {"phases":phases,"segments":{"pilot":pilot["id"],"shifted":shifted["id"],"strict_latency":strict_id,"standard":standard["id"]},"metrics":metric_ids}
    atomic_json(STATE/"platform.json",manifest)
    return manifest

if __name__ == "__main__":
    print(json.dumps(seed(),indent=2))
