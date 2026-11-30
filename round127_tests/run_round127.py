"""Run the round 127 senses test in an isolated temporary folder.

Usage: python round127_tests/run_round127.py
Copies only the engine files and vision.py (no dictionary download, no network).
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TEST = Path(__file__).resolve().parent / "test_senses.py"

def main():
    with tempfile.TemporaryDirectory(prefix="baby-round127-") as td:
        d = Path(td)
        for name in ("baby.py", "computer_world.py", "long_memory.py", "language_learning.py", "memory_vault.py", "method_learning.py", "concepts.py", "hypotheses.py", "vision.py", "person_watch.py", "recall_practice.py", "learning_progress.py", "screen_world.py", "web_source.py"):
            shutil.copy(ROOT / name, d / name)
        shutil.copy(TEST, d / TEST.name)
        r = subprocess.run([sys.executable, "-B", TEST.name], cwd=d, text=True,
                           encoding="utf-8", errors="replace", stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=600)
        print(r.stdout)
        print("exit", r.returncode)
        return r.returncode

if __name__ == "__main__":
    raise SystemExit(main())
