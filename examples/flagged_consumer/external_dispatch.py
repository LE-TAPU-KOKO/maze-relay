"""Standalone package example imported by Maze Relay's registry."""
from harness.eval.contracts import Verdict
from harness.eval.registry import Task


def prepare(value, expected):
    if not isinstance(value,str) or len(value)>80 or value.count(":")!=1:
        raise ValueError("Use a service and destination in one dispatch code")
    service, region = value.split(":")
    if service not in {"standard","express"} or region not in {"domestic","remote"}:
        raise ValueError("Unknown dispatch service or region")
    if expected not in {"batch","priority","manual"}:
        raise ValueError("Supply a known dispatch queue as the reference")
    return value, expected


def score(value, prediction, reference):
    matches = isinstance(prediction,str) and prediction==reference
    return Verdict(verified=matches, reason="verified" if matches else "incorrect-dispatch",
                   output={"queue":prediction} if matches else None)


DISPATCH = Task("dispatch","Parcel dispatch","dispatch-label-v1","dispatch",prepare,score,
                {"type":"string"},{"type":"string","enum":["batch","priority","manual"]})


class DispatchV1:
    def infer(self, value, deadline):
        return ("priority" if value.startswith("express:") else "batch"), 1


class DispatchV2:
    def infer(self, value, deadline):
        service, region = value.split(":")
        return ("manual" if region=="remote" else "priority" if service=="express" else "batch"), 1
