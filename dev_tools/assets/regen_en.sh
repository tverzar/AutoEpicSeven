#!/bin/sh
# Regenerate asset wrappers. Generated files that only differ by the generator's
# header comment (no new global_en/share template) are restored, so a commit
# contains real template changes only. Pass --keep FILE to protect extra files.
cd "$(dirname "$0")/../.." || exit 1
.venv/Scripts/python.exe -m dev_tools.assets.button_extract >/dev/null 2>&1
for f in $(git diff --name-only -- 'tasks/*/assets/assets_*.py'); do
  if ! git diff -U0 "$f" | grep '^[+-]' | grep -v '^+++\|^---' | grep -vq 'button_extract'; then git checkout -q -- "$f"; fi
done
git diff --stat -- 'tasks/*/assets/assets_*.py' | tail -1
