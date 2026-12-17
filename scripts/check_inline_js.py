"""Extract the inline script from index.html and syntax-check it with Node."""

# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Alan Soon

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "index.html"


def main():
    node = shutil.which("node")
    if not node:
        print("node was not found on PATH", file=sys.stderr)
        return 1
    html = HTML.read_text(encoding="utf-8")
    match = re.search(r"<script>(.*?)</script>", html, flags=re.DOTALL)
    if not match:
        print("no inline <script> block found", file=sys.stderr)
        return 1
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".js", encoding="utf-8", delete=False
    ) as output:
        output.write(match.group(1))
        path = Path(output.name)
    try:
        result = subprocess.run([node, "--check", str(path)], check=False)
        return result.returncode
    finally:
        path.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main())
