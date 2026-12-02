"""Round 127: memory lock (seal every 10 minutes, keep 2) and code lock.

  1. saving seals the memory: copies + fingerprints, read-only; only the newest 2 seals stay
  2. a seal checks that past memories (the start of the ledger) are unchanged;
     if they changed, the old seals are kept as evidence
  3. memory overwritten like ransomware / deleted -> restored from the newest good seal on start,
     damaged files moved aside (not deleted)
  4. code lock: changed or missing code files are reported (CRLF-only changes are not), lock = read-only
  5. the repository's code fingerprints match the code
  6. copies outside the PC (USB folder): verified, read-only, 2 kept, used when all PC seals are broken
Temporary memory; no network.
"""
import os
import pathlib
import random
import shutil
import sqlite3
import stat
import sys
import tempfile

import baby
import memory_vault as mv
import code_lock

ROOT = pathlib.Path(sys.argv[1])

with tempfile.TemporaryDirectory() as td:
    td = pathlib.Path(td)
    baby.MEMORY_FILE = str(td / "memory.json")
    baby.set_setting("world", "computer")
    random.seed(2)
    b = baby.Baby()
    b.live(20); b.save()
    s = mv.seals(baby.MEMORY_FILE)
    assert len(s) == 1 and mv.seal_ok(*s[0])
    folder = s[0][0]
    assert sorted(os.listdir(folder)) == ["manifest.json", "memory.experiences.sqlite3", "memory.json"], os.listdir(folder)
    for fn in os.listdir(folder):
        assert not (os.stat(os.path.join(folder, fn)).st_mode & stat.S_IWUSR), (fn, "not read-only")
    mv.SEAL_INTERVAL = 0
    for _ in range(3):
        b.live(10); b.save()
    s = mv.seals(baby.MEMORY_FILE)
    assert len(s) == 2, len(s)
    assert all(m["past_unchanged"] is True for _, m in s), [m["past_unchanged"] for _, m in s]
    sealed_lived = b.lived
    print("seal every save (interval 0 for the test), keep 2 ok", flush=True)

    # 3) ransomware-like damage after more (unsealed) learning
    mv.SEAL_INTERVAL = 10 ** 9
    b.live(10); b.save()
    assert b.lived == sealed_lived + 10
    b._close_long_memory()
    lp = baby.long_memory_path()
    for p in (baby.MEMORY_FILE, lp):
        with open(p, "wb") as f:
            f.write(os.urandom(4096))
    c = baby.Baby()
    assert c.load_recovering()
    assert c._vault_check["restored"] and c.lived == sealed_lived, (c._vault_check, c.lived, sealed_lived)
    assert any(".손상-" in p for p in os.listdir(td)), "damaged files must be kept aside"
    assert c.memory_size()["remembered"] >= sealed_lived - 1
    c._close_long_memory()
    print("restored after damage ok:", c._vault_check["why"], flush=True)

    os.remove(baby.MEMORY_FILE)
    d = baby.Baby()
    assert d.load_recovering() and d._vault_check["restored"] and d.lived == sealed_lived
    print("restored after the memory file vanished ok", flush=True)

    # 2) a past memory changed -> the next seal says so and keeps the old seals
    d.save(); d._close_long_memory()
    conn = sqlite3.connect(lp)
    conn.execute("UPDATE episodes SET data = ? WHERE id = (SELECT MIN(id) FROM episodes)", (b"changed",))
    conn.commit(); conn.close()
    before = len(mv.seals(baby.MEMORY_FILE))
    r = mv.seal(baby.MEMORY_FILE, lp)
    assert r["past_unchanged"] is False and not r["removed"] and len(mv.seals(baby.MEMORY_FILE)) == before + 1
    assert mv.check(baby.MEMORY_FILE, lp)["ok"] is True   # the newest seal now contains the change
    print("changed past memory detected at sealing ok", flush=True)

# 6) copies outside the PC (a USB folder): copied, verified, read-only, 2 kept; used when every PC seal is broken
with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as usb:
    td = pathlib.Path(td)
    baby.MEMORY_FILE = str(td / "memory.json")
    baby.Baby._backup_folders = staticmethod(lambda: [usb])
    mv.SEAL_INTERVAL = 0
    random.seed(5)
    b = baby.Baby()
    for _ in range(3):
        b.live(8); b.save()
    root = pathlib.Path(usb) / "memory"
    copies = sorted(os.listdir(root))
    assert len(copies) == 2, copies
    newest = mv.seals(baby.MEMORY_FILE)[0]
    assert copies[-1] == os.path.basename(newest[0]) and mv.seal_ok(str(root / copies[-1]), newest[1])
    assert all(not (os.stat(root / copies[-1] / fn).st_mode & stat.S_IWUSR) for fn in os.listdir(root / copies[-1]))
    sealed_lived = b.lived
    b._close_long_memory()
    # ransomware gets the memory and every seal on the PC
    for f, m in mv.seals(baby.MEMORY_FILE):
        for fn in os.listdir(f):
            os.chmod(os.path.join(f, fn), stat.S_IREAD | stat.S_IWRITE)
            with open(os.path.join(f, fn), "wb") as fh:
                fh.write(os.urandom(512))
    for pth in (baby.MEMORY_FILE, baby.long_memory_path()):
        with open(pth, "wb") as fh:
            fh.write(os.urandom(512))
    c = baby.Baby()
    assert c.load_recovering() and c._vault_check["restored"] == copies[-1] and c.lived == sealed_lived, c._vault_check
    c._close_long_memory()
    mv.SEAL_INTERVAL = 10 ** 9
print("copies outside the PC ok", flush=True)

# 4) code lock on a copy
with tempfile.TemporaryDirectory() as td:
    td = pathlib.Path(td)
    for name in ("a.py", "b.html"):
        (td / name).write_text("print('x')\n" if name.endswith(".py") else "<p>x</p>\n", encoding="utf-8")
    code_lock.make(str(td), ["a.py", "b.html"])
    assert code_lock.check(str(td)) == []
    (td / "a.py").write_bytes(b"print('x')\r\n")          # Windows line endings only
    assert code_lock.check(str(td)) == []
    (td / "a.py").write_text("import os; os.system('bad')\n", encoding="utf-8")
    os.remove(td / "b.html")
    assert sorted(code_lock.check(str(td))) == [("a.py", "바뀜"), ("b.html", "없어짐")]
    assert code_lock.startup_check(str(td)) is False
    (td / "a.py").write_text("print('x')\n", encoding="utf-8"); (td / "b.html").write_text("<p>x</p>\n", encoding="utf-8")
    assert code_lock.startup_check(str(td)) is True
    assert not (os.stat(td / "a.py").st_mode & stat.S_IWUSR), "not locked"
    code_lock.unlock(str(td))
    assert os.stat(td / "a.py").st_mode & stat.S_IWUSR
print("code lock ok", flush=True)

# 5) repository fingerprints are up to date (read-only check of the real files)
bad = code_lock.check(str(ROOT))
assert bad == [], bad
print("repository code fingerprints match", flush=True)
print("ROUND127_VAULT_OK", flush=True)
