"""Run the round 169 echo-one-stretch test (바로 따라 하는 말은 들은 말의 이어진 한 토막에서 — 진행기록 169) in an isolated temporary
folder. No network: dict_loader is not copied (built-in pages).

Usage: python round169_tests/run_round169_echo_stretch.py
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TEST = Path(__file__).resolve().parent / "test_echo_stretch.py"

def main():
    with tempfile.TemporaryDirectory(prefix="baby-round169-stretch-") as td:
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
