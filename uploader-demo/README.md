# Video Release Pipeline — offline portfolio demo

An isolated demonstration of the creator tool's scheduling and preflight algorithms. It plans approved clips, holds incomplete quality checks, avoids duplicate fingerprints, protects existing release slots, and demonstrates a single-use reconciliation receipt with reserved owner upload headroom.

**Run locally with Python 3.10+ (standard library only):**

```sh
python3 -B demo.py
python3 -B -m unittest discover -s tests -v
```

The output is JSON describing a fictional plan and simulated quota reservation. The test date, configurable release grid, quota sizes, identifiers and source references are invented. The demonstration does not connect to a service, send anything, open media, use credentials, create an account, or change a schedule. It writes no files. There is deliberately no uploader adapter, browser automation, authentication flow, media or production configuration.

## Modules
- `scheduler.py`: selected pure functions from the actual scheduling algorithm, with generalized comments; no provider client or state-file reads.
- `demo.py`: simplified in-memory adaptation of approval gating and rolling-count reserve logic. A fabricated reconciliation demonstrates the concept, not verification of a real channel, concurrent processes or uncertain external acceptance. No real publishing implementation is included.
- `tests/test_demo.py`: synthetic approval, duplicate, spacing, single-use, quota, stale-receipt and count-decrease tests.

This is a reproducible, intentionally limited portfolio demonstration rather than a production deployment.

This sanitized demo is provided under the repository’s [MIT licence](../LICENSE).
