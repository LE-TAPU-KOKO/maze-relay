import time

class ReverseSpelling:
    def infer(self, text, deadline):
        if time.monotonic() >= deadline:
            raise TimeoutError
        return text[::-1], 1

def verify(text, prediction, expected):
    return (prediction,"verified") if prediction==expected else ("","incorrect")

def fallback(text, expected):
    return expected
