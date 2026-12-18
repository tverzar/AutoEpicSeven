"""Build the small code update of a release: ``AES-en-vX.Y.Z-update.zip``.

    python -m dev_tools.release.build_update OUT_DIR [--ref HEAD]

The archive holds the committed code and assets only (the paths ``module.app_update`` may replace).
Upload it to the GitHub release next to the full portable build; running apps read it from there.
The version comes from ``module/version.py`` at the chosen ref.
"""
import argparse
import hashlib
import re
import subprocess
import sys
from pathlib import Path

from module.app_update import ALLOWED_FILES, ALLOWED_TOP

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out")
    parser.add_argument("--ref", default="HEAD")
    args = parser.parse_args()

    text = subprocess.run(["git", "show", f"{args.ref}:module/version.py"], cwd=ROOT, check=True,
                          capture_output=True, text=True).stdout
    version = re.search(r"__version__\s*=\s*\"([^\"]+)\"", text).group(1)
    out = Path(args.out) / f"AES-en-v{version}-update.zip"
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "archive", "--format=zip", "-o", str(out), args.ref, *ALLOWED_TOP, *ALLOWED_FILES],
                   cwd=ROOT, check=True)
    print(out)
    print(f"sha256 {hashlib.sha256(out.read_bytes()).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
