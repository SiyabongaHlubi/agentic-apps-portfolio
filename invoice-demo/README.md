# Invoice Portfolio Demo

A local-first macOS demonstration of a rental invoicing and payment-record workflow, built using Swift, Cocoa, WebKit, PDFKit and vanilla JavaScript. This is a sanitized source-only portfolio version, not a production accounting system or financial product.

**Everything in the default dataset is fictional. Do not send money using any displayed payment details or enter real client records.** Generated invoice and receipt PDFs carry fictional-demo warnings. Default CSV, Excel and manual backup filenames identify the demo; these machine-readable formats retain their regular schema and can be renamed. Imported attachments or archives may not contain watermarks, so use fictional inputs only. The app operates locally; it uses no real business or account information, and the email-draft feature saves local JSON alongside PDF attachments rather than opening Mail or sending messages. Backups are local demo snapshots only; cloud sync, automatic backup retirement and background launch agents are not included. Symlink and hard-link checks reject unsafe state and output paths; they are not a sandbox against malicious concurrent same-user filesystem changes.

## Features

- Property and invoice records, monthly generation, billing dates and lifecycle tracking
- Payment events, partial payments, corrections, outstanding balances and aging
- Invoice PDF preview/export, optional electricity-bill attachment and payment receipts
- CSV import/export and Excel account workbook
- Local draft records for invoice/reminder review, with no delivery
- Versioned local snapshots and restore review

## Build and run

Requires macOS 12 or later and Apple Swift/Xcode Command Line Tools. A local ad-hoc signature is created by the source build; no developer credentials, entitlements, installed production application, or external service are required.

```sh
./build.sh
open ".build/Invoice Portfolio Demo.app"
```

On first normal launch, the app creates its own fictional sample records under the macOS application-support directory named **Invoice Portfolio Demo**. Subsequent launches retain changes to those local records. The private project’s arbitrary-path native self-test switch is disabled. This name and bundle identifier are separate from any underlying private project. The emitted app and data are not in this repository.

## Checks

```sh
node upgrade-test.mjs
node demo-safety-test.mjs
cat DemoStorage.swift storage-safety-test.swift | swift -
swiftc -typecheck DemoStorage.swift main.swift Bill.swift Recovery.swift Accounting.swift
```

To rebuild, first preserve or manually remove the generated .build directory. The build refuses even a symlink at that path.

Node tests exercise the actual JavaScript logic for payment deltas, dates, lifecycle, CSV and audit records, plus static demo identity, data and offline safeguards. The interpreted Swift fixture verifies real filesystem guard behavior in an isolated temporary directory, including linked paths and unchanged outside bytes. Swift type-checking checks source semantics without building the GUI; it is not a compiled end-to-end GUI or PDF test. Build and interactive PDF/restore checks remain to be run on a suitable Mac before relying on the demo. This sample is not hardened for production use; do not import real tenant records.
