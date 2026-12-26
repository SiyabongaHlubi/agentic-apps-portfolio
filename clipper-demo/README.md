# Clipper — privacy-safe portfolio demonstration

A small, standalone extraction of two original Clipper decision modules, for demonstrating how a human-in-the-loop clipping workflow separates evidence, ranking, and approval. The demo uses **invented metadata only**. It does not scan or edit actual recordings, transcribe audio, render, upload, use an AI service, or connect to a real channel. No real project state or client materials are supplied. Candidate ranking is illustrative: a synthetic baseline score is adjusted by the authentic bounded feedback module. The title advisory checks explicit editor annotations rather than independently watching video.

## Try it

Python 3.10+; standard library only. From this directory:

```sh
python3 -m clipper_demo
python3 -m unittest discover -s tests
python3 -m clipper_demo --serve
```

The first command prints deterministic candidate and evidence metadata. The server command opens a local-only demo at `http://127.0.0.1:8760` (choose `--port` if occupied). Open that address in a browser. Review the supported, warning and unresolved title examples. Rejecting a clip requires a reason; duplicate/stale decisions are refused. Changes stay in memory and vanish when the process exits. Press Ctrl+C to stop it.

## Architecture

- `clipper_demo/outcome_stage.py`: original metadata-only title advisory module.
- `clipper_demo/feedback_learning.py`: original bounded feedback logic, without its production CLI entrypoint.
- `clipper_demo/demo.py`: newly authored synthetic fixture generator and decision adapter.
- `clipper_demo/__main__.py` and `index.html`: newly authored local demo and CLI.
- `tests/test_demo.py`: independent synthetic regression tests.

This is a demonstration, not the full private application or a replacement for its production workflow. This sanitized portfolio demo is provided under the repository’s [MIT licence](../LICENSE).
