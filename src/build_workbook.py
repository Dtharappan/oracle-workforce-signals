#!/usr/bin/env python3
"""Python entry point for the bundled artifact-tool workbook builder."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NODE = os.environ.get("ORACLE_WORKBOOK_NODE", "node")
raise SystemExit(subprocess.call([NODE, str(ROOT / "src" / "build_workbook.mjs"), *sys.argv[1:]], cwd=ROOT))

