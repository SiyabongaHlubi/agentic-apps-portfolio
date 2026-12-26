#!/bin/sh
# Source-only build. No network, no external identity, no production app.
set -eu
cd -P "$(dirname "$0")"
umask 077
# Never write through a symlink or reuse someone else's build directory.
if [ -e .build ] || [ -L .build ]; then
  echo 'Build directory already exists. Preserve or manually remove the generated .build directory before rebuilding.' >&2
  exit 1
fi
for f in Info.plist index.html DemoStorage.swift main.swift Bill.swift Recovery.swift Accounting.swift; do
  if [ ! -f "$f" ] || [ -L "$f" ]; then
    echo "Unsafe or missing source: $f" >&2
    exit 1
  fi
done
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
trap 'exit 1' HUP INT TERM
app="$stage/Invoice Portfolio Demo.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp Info.plist "$app/Contents/"
cp index.html "$app/Contents/Resources/"
swiftc -module-cache-path "$stage/module-cache" DemoStorage.swift main.swift Bill.swift Recovery.swift Accounting.swift -o "$app/Contents/MacOS/InvoiceDemo"
codesign --force --sign - "$app"
codesign --verify --strict "$app"
# Exclusive creation fails if another process has already created this path.
mkdir -m 700 .build
[ ! -L .build ] && [ -d .build ] || exit 1
target="$PWD/.build/Invoice Portfolio Demo.app"
[ ! -e "$target" ] && [ ! -L "$target" ] || exit 1
mv "$app" "$target"
printf 'Built %s\n' "$target"
