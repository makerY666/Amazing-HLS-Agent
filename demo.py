"""Replay a synthetic checker fault with a fixed coordinator decision."""
from hdv.replay import Replay, Candidate


def demo():
    header = "// old_entry(int x);\nint stream_word(int x);"
    session = Replay(header)
    candidate = Candidate("first", "int stream_word(int x) { return x; }")
    original = candidate.source
    session.top = "old_entry"  # Recreate the state of an old generated driver.
    print("Fault injected into the driver:", session.top)
    print("Declarations after masking:", session.declared_tops)
    session.choice = {"action": "rebind_top", "top": "stream_word"}
    session.repair(candidate, {"category": "controller", "stage": "compile"})
    print("Decision:", session.events[-1])
    print("Source unchanged:", candidate.source == original)
    print("Compile status pending:", candidate.compile_passed is None)


if __name__ == "__main__":
    demo()
