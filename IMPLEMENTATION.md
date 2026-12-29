# Controller replay notes

## Relationship to the development code

This clean export is a focused, executable subset of the student project. It starts with a new history. The development repository also contains deployment material, private task data and experiment archives, all excluded here.

- The source cleanup and edit modules come from the project’s core package.
- The comparison module retains the text comparator. File and subprocess handling are excluded.
- The declaration scan and top setter come from the HLS session. The role context, repair dispatcher and final selection methods come from the cooperative controller.
- The recording adapter, compact candidate type, demo and regression suite are for the public edition. The adapter records repair requests and leaves tool execution to a separate integration. The examples are synthetic.

## Reproduce a control decision

Start with a public header and a candidate. A bad driver binding should invalidate compile results without modifying the solution.

```python
from hdv.replay import Candidate, Replay

session = Replay("// obsolete(int);\nvoid step(int);")
candidate = Candidate("v1", "void step(int x) {}", True, True)
session.top = "obsolete"
session.choice = {"action": "rebind_top", "top": "step"}
session.repair(candidate, {"category": "controller", "stage": "compile"})
assert session.top == "step"
assert candidate.compile_passed is None
assert session.events[-1]["source_changed"] is False
```

## Interpreting the output

An event is a controller decision. It never certifies the result of a compiler, simulation or synthesis run. A timeout leaves the result unknown. After changing a binding, collect new evidence before declaring a pass. When changing test logic, also replay earlier candidates against the new tests.
