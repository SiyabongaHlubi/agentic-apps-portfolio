#!/bin/sh
# Portable lightweight suite. Native invoice build/typechecks are documented separately.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
export PYTHONDONTWRITEBYTECODE=1
(cd "$root/clipper-demo" && python3 -B -m unittest discover -s tests -v)
(cd "$root/uploader-demo" && python3 -B -m unittest discover -s tests -v)
(cd "$root/compilation-demo" && python3 -B -m unittest -v)
(cd "$root/client-studio-demo" && python3 -B -m unittest -v)
(cd "$root/invoice-demo" && node upgrade-test.mjs && node demo-safety-test.mjs)
printf '\nAll portable portfolio checks passed. See invoice-demo/README.md for macOS-only checks.\n'
