#!/bin/sh
# Regenerate asset wrappers, keeping only generated files that really gained a global_en entry.
cd "$(dirname "$0")/../.." || exit 1
.venv/Scripts/python.exe -m dev_tools.assets.button_extract >/dev/null 2>&1
for f in $(git diff --name-only -- 'tasks/*/assets/assets_*.py'); do
  if ! git diff -U0 "$f" | grep -q '^+.*global_en=Button'; then git checkout -q -- "$f"; fi
done
git diff --stat -- 'tasks/*/assets/assets_*.py' | tail -1
