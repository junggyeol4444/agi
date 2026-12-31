"""Run the round 170 prototype-name test (무리는 가장 그 무리다운 구성원으로 부름 — 진행기록 170) in an isolated temporary folder (no network).

Usage: python round170_tests/run_round170_prototype.py
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TEST = Path(__file__).resolve().parent / "test_prototype.py"

def main():
    with tempfile.TemporaryDirectory(prefix="baby-round170-prototype-") as td:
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
