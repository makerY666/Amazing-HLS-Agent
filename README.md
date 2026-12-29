# Amazing HLS Agent

**An offline replay of the controller behind an FPGA high-level synthesis agent.**
[Hardware Design and Verification Group](https://hdv-research.lively-genet-5667.chatgpt.site/#agent) · Independent student research

A name in a C++ comment caused the test driver to reference a function that did not exist. In some runs the model identified the checker error, yet the old workflow still requested changes to the kernel. This repository shows how the controller can redirect a repair while keeping the candidate source intact.

## Run it

Use Python 3.10 or later and the standard library. From the repository root, run

```sh
python demo.py
python -m unittest -v
```

The demo injects an invalid binding, replays a recorded-style choice with a synthetic header, and prints the selected entry point. The candidate stays unchanged. Its previous compilation evidence is cleared because the driver has changed. A fresh compile would be required in a live environment.

## What happened

Our review of 126 archived runs found a driver referencing text from interface comments in 44 runs across nine tasks. The number counts affected runs. It does not measure the failure rate of GPT-6 Astra, which we used as an engineering assistant while building the agent.

We fixed declaration discovery and changed how the controller handles faults. The coordinator can select another declared function, request a test rebuild or direct a source repair. A change of fault ownership requires a supporting excerpt from the public specification. A quoted excerpt is a guard against unsupported decisions, not a proof of the interpretation.

| Component | What is exercised |
| --- | --- |
| [Controller replay](hdv/replay.py) | Entry-point selection, role isolation, repair decisions and candidate choice |
| [Source cleanup](hdv/source_cleanup.py) | C++ non-code masking and narrowly scoped syntax fixes |
| [Source edits](hdv/source_edits.py) | Atomic replacements against the original candidate |
| [Comparison](hdv/comparison.py) | Exact tokens and decimal comparisons with explicit tolerances |
| [Regression tests](test_replay.py) | Ambiguous declarations, invalid edits, false success, timeouts and evidence protection |

## What this release measures

The original system called a model, built tests, ran Vitis HLS and tracked evidence. This public edition extracts controller decisions and uses a recording adapter for downstream actions. The coordinator choices are deterministic fixtures. No generated program is executed. Neither a successful replay nor a passing unit test establishes hardware correctness.

The entry-point scanner supports the simple function declarations used by the fixtures. It is not a general C++ parser. For interfaces with complex templates, namespaces or conditional compilation, validate against a compiler.

## Research use

Give an engineering assistant the faulty implementation and an example failure, withholding the patch. Evaluate it on new interfaces containing comments, literals and decoy declarations as well as genuine kernel errors. Compare incorrect source edits, regressions and time to a verified repair. Hold the inner model responses constant to isolate the assistant's changes to the controller.

[Implementation notes](IMPLEMENTATION.md) explain the source boundaries and how to add a replay.
