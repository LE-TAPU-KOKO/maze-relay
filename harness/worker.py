"""One persistent model per child process. Newline-delimited JSON on standard IO."""
import importlib
import json
import sys
import time
import traceback

def main():
    module, name = sys.argv[1].split(":")
    adapter = getattr(importlib.import_module(module), name)()
    print(json.dumps({"ready": True}), flush=True)
    for line in sys.stdin:
        request = json.loads(line)
        try:
            start = time.monotonic()
            result, steps = adapter.infer(request["input"], start + request["seconds"])
            reply = {"prediction": result, "iterations": steps, "model_ms": round((time.monotonic()-start)*1000, 2)}
        except TimeoutError:
            reply = {"error": "inference_deadline"}
        except Exception:
            traceback.print_exc(file=sys.stderr)
            reply = {"error": "adapter_error"}
        print(json.dumps(reply), flush=True)

if __name__ == "__main__":
    main()

