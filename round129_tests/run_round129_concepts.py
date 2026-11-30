"""Run the round 129 grouping and hypotheses test in an isolated temporary folder (no network).

Usage: python round129_tests/run_round129_concepts.py
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TEST = Path(__file__).resolve().parent / "test_concepts.py"

def main():
    with tempfile.TemporaryDirectory(prefix="baby-round129-concepts-") as td:
        d = Path(td)
        for name in ("concepts.py", "hypotheses.py"):
            shutil.copy(ROOT / name, d / name)
        shutil.copy(TEST, d / TEST.name)
        r = subprocess.run([sys.executable, "-B", TEST.name], cwd=d, text=True,
                           encoding="utf-8", errors="replace", stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=1200)
        print(r.stdout)
        print("exit", r.returncode)
        return r.returncode

if __name__ == "__main__":
    raise SystemExit(main())
