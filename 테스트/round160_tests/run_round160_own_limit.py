"""Run the round 160 own-limit test (내 말은 해 본 것보다 한 낱말 더까지 — 진행기록 160) in an isolated temporary
folder. No network: dict_loader is not copied (built-in pages).

Usage: python round160_tests/run_round160_own_limit.py
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TEST = Path(__file__).resolve().parent / "test_own_limit.py"

def main():
    with tempfile.TemporaryDirectory(prefix="baby-round160-limit-") as td:
        d = Path(td)
        for name in ("baby.py", "computer_world.py", "parent.py", "long_memory.py", "language_learning.py", "memory_vault.py",
                     "concepts.py", "hypotheses.py", "screen_world.py", "web_source.py", "person_watch.py",
                     "recall_practice.py", "learning_progress.py", "download_guard.py", "config.py"):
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
