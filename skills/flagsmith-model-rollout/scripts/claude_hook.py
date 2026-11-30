#!/usr/bin/env python3
"""Claude Code PreToolUse bridge for the portable rollout command."""
import json
from pathlib import Path
import shlex
import subprocess
import sys


def deny(reason):
    return {"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny",
                                  "permissionDecisionReason":reason}}


def hook(event):
    if event.get("hook_event_name") != "PreToolUse" or event.get("tool_name") != "Bash":
        return {}
    command = event.get("tool_input",{}).get("command","")
    if "portable.py" not in command or " apply " not in command:
        return {}
    try:
        arguments = shlex.split(command)
        root = Path(event["cwd"]).resolve()
        script = Path(__file__).with_name("portable.py").resolve()
        direct = (len(arguments) >= 5 and Path(arguments[0]).name in {"python","python3","python.exe"}
                  and (root/arguments[1]).resolve() == script and arguments[2] == "apply")
        if not direct:
            return deny("Run the portable apply command on its own using its installed path.")
        result = subprocess.run([sys.executable, str(script), "gate", *arguments[3:]],cwd=root,
                                capture_output=True,timeout=30)
        if result.returncode or not json.loads(result.stdout).get("allow"):
            return deny("Review the current portable plan and approve its exact digest.")
    except (KeyError, OSError, ValueError, subprocess.TimeoutExpired):
        return deny("The portable plan could not be checked.")
    # Successful verification leaves the host's normal permission rules in force.
    return {}


if __name__ == "__main__":
    raw = sys.stdin.buffer.read(8193)
    result = deny("The matching tool request exceeds the hook limit.") if len(raw) > 8192 else hook(json.loads(raw))
    if result:
        print(json.dumps(result,separators=(",",":")))
