# Agentic Applications Portfolio

A collection of privacy-safe demonstrations drawn from independent software projects developed with agentic AI tooling. The projects combine human review, deterministic validation and local-first workflows. These examples are reproducible offline and intentionally omit the private production infrastructure and data.

## Demonstrations

- [Clipper](clipper-demo/README.md): evidence-aware selection, bounded feedback learning and human review.
- [Video release pipeline](uploader-demo/README.md): approval gating, duplicate detection, schedule planning and upload-headroom protection using mock records.
- [Compilation Studio](compilation-demo/README.md): context-aware selection, duplicate removal and compilation planning.
- [Client Studio](client-studio-demo/README.md): project isolation, review decisions and integrity-checked delivery using temporary synthetic fixtures.
- [Invoice management](invoice-demo/README.md): property and invoice workflows with fictional examples only.

## Reproduce the examples

Use Python 3.10+ and Node.js (the JavaScript checks need no npm packages). Run `./run-tests.sh` from the repository root for the portable test suite. The invoice app additionally requires macOS and Apple Swift/Xcode Command Line Tools; its README documents how to build, check and run the local demo. No service credentials or external datasets are required.

## Privacy and scope

All sample records are fictional. No production databases, financial records, client materials, recordings, service credentials, account identifiers or historical Git data are included. The media workflows demonstrate decision and review logic rather than operating a live account or accessing private footage. See each project's README for exact capability and test instructions.

This repository is a portfolio snapshot, not a drop-in replacement for the author's private applications. The sanitized demo code is available under the [MIT licence](LICENSE). The private production applications and their data are not part of this licence or repository.

## Independent portable reproduction

On 27 December 2026, a fresh isolated Linux cloud checkout of public commit `6d30fb67c1fc2c43c695920449fd0492686b9b2e` ran the documented `./run-tests.sh` using Python 3.12.16 and Node.js 24.24.0. All 16 Python tests and both Node test suites passed without installing additional Python or npm packages; the checkout remained clean. The invoice checks exercised fictional fixtures, not real data. Native macOS Swift, GUI and PDF build steps were not verified on that Linux host. This verifies the public portable demonstrations, not the private production applications.

## Native macOS build verification

On 27 December 2026, all 13 tracked `invoice-demo` files from public commit `6d30fb67c1fc2c43c695920449fd0492686b9b2e` (unchanged at `5cc90f0d756701de98cb995e562acc971bb07aff`) were verified and copied into a fresh isolated source-only workspace on Apple Silicon macOS 27.3.1 with Apple Swift 6.4.4. The documented `./build.sh` completed native compilation, linking and local ad-hoc signing with compiler parallelism limited to `swiftc -j1` and a fresh module cache. The arm64 app bundle passed strict code-signature verification, and its packaged HTML and Info.plist matched the source. No application installation, GUI launch or real records were involved. Interactive PDF export, receipt and restore workflows, and older macOS releases, remain unverified.
