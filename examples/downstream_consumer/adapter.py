"""Independent battery inspection adapter using the published Maze Relay contract."""
from harness.eval.contracts import Verdict
from harness.eval.registry import Task


def prepare(value, expected):
    if (not isinstance(value,dict) or set(value)!={"sample","voltage_mv","temperature_c","insulation_ok"}
            or not isinstance(value["sample"],str) or type(value["voltage_mv"]) is not int
            or type(value["temperature_c"]) is not int or type(value["insulation_ok"]) is not bool
            or expected not in {"accept","inspect","reject"}):
        raise ValueError("Malformed inspection sample or reference disposition")
    return value,expected


def verify(value, prediction, reference):
    ok = prediction==reference
    return Verdict(verified=ok,reason="verified" if ok else "disposition-mismatch",
                   output={"disposition":prediction} if ok else None)


INSPECTION = Task("battery","Battery inspection","battery-label-v1","label",prepare,verify,
                  {"type":"object"},{"type":"string","enum":["accept","inspect","reject"]})


class Threshold:
    def infer(self, sample, deadline):
        return ("reject" if sample["voltage_mv"]<2900 else "accept"),1


class ThreeWay:
    def infer(self, sample, deadline):
        if not sample["insulation_ok"] or sample["voltage_mv"]<2900:
            return "reject",1
        return ("inspect" if sample["temperature_c"]>=48 else "accept"),1
