"""기억 잠금(학습 데이터 지키기).

사용자가 정한 것(2026-11-30): 10분에 한 번 잠그고, 잠근 이전 판은 2개 남긴다.
  - 잠그기(seal): 기억 파일(memory.json)과 겪은 일 장부(SQLite)의 사본을 만들고,
    지문(sha256)을 적고, 읽기 전용으로 잠근다. 잠근 판은 고치지 않는다.
  - 추가 학습은 장부에 덧붙이기만 한다. 다음에 잠글 때 '이전 판에 있던 기억(앞부분)이
    그대로인가'를 확인하고, 이전 것 + 새로 배운 것을 새 판으로 잠근다.
    예전 기억이 바뀌었으면(누가 고쳤거나 망가졌으면) 이전 판을 지우지 않고 남겨서 알린다.
  - 켤 때(check): 기억 파일이 깨졌거나(암호화 등), 저장 때 적은 지문과 다르거나, 없어졌으면
    멀쩡한 최신 잠금판으로 되돌린다. 망가진 파일은 지우지 않고 옆으로 옮겨 둔다.
한계: 잠근 판도 같은 PC 안에 있어서, 폴더를 통째로 암호화하는 랜섬웨어는 못 막는다.
      그건 평소 연결해 두지 않는 USB 등에 사본을 두어야 막힌다.
"""
import hashlib
import json
import os
import shutil
import sqlite3
import stat
import time

SEAL_INTERVAL = 600   # 10분
KEEP = 2              # 남기는 잠근 판 수(PC 안, USB 사본 모두)
BACKUP_MARK = "AGI아기_백업"   # USB·외장 하드 맨 위에 이 폴더가 있으면 그 장치에 사본을 둔다
BACKUP_SCAN_SECONDS = 60       # 꽂혔는지 보는 간격


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def vault_dir(memory_file):
    stem = os.path.splitext(os.path.abspath(memory_file))[0]
    return stem + ".잠금"


def sidecar(memory_file):
    return memory_file + ".sha256"


def write_sidecar(memory_file):
    """저장할 때마다: 방금 쓴 기억 파일의 지문을 적어 둔다(켤 때 바뀌었는지 본다)."""
    digest = _sha256(memory_file)
    tmp = sidecar(memory_file) + ".tmp"
    with open(tmp, "w", encoding="ascii") as f:
        f.write(digest)
    os.replace(tmp, sidecar(memory_file))
    return digest


def rows_digest(conn, upto=None):
    """장부의 기억들(id 순서)의 지문. upto개까지의 지문도 함께(이전 판과 앞부분 비교용)."""
    h = hashlib.sha256()
    prefix, n = None, 0
    for rid, data in conn.execute("SELECT id, data FROM episodes ORDER BY id"):
        if upto is not None and n == upto:
            prefix = h.hexdigest()
        h.update(str(rid).encode())
        h.update(data if isinstance(data, (bytes, bytearray)) else str(data).encode("utf-8"))
        n += 1
    if upto is not None and n == upto:
        prefix = h.hexdigest()
    return n, h.hexdigest(), prefix


def _lock(path):
    os.chmod(path, stat.S_IREAD)


def _unlock(path):
    os.chmod(path, stat.S_IREAD | stat.S_IWRITE)


def seals(memory_file):
    """잠근 판들(새것부터)."""
    d = vault_dir(memory_file)
    if not os.path.isdir(d):
        return []
    out = []
    for name in sorted(os.listdir(d), reverse=True):
        man = os.path.join(d, name, "manifest.json")
        if os.path.isfile(man):
            try:
                with open(man, encoding="utf-8") as f:
                    out.append((os.path.join(d, name), json.load(f)))
            except Exception:
                out.append((os.path.join(d, name), None))
    return out


def seal_ok(folder, manifest):
    """잠근 판이 멀쩡한가(적어 둔 지문과 같은가)."""
    if not manifest:
        return False
    for name, digest in manifest.get("files", {}).items():
        p = os.path.join(folder, name)
        if not os.path.isfile(p) or _sha256(p) != digest:
            return False
    return True


def seal(memory_file, ledger_path=None, ledger_conn=None, keep=KEEP, now=None):
    """지금 기억을 새 판으로 잠근다. 이전 판의 기억이 그대로인지 확인한다."""
    now = time.time() if now is None else now
    d = vault_dir(memory_file)
    os.makedirs(d, exist_ok=True)
    prev = next(((f, m) for f, m in seals(memory_file) if seal_ok(f, m)), None)
    name = time.strftime("%Y%m%d-%H%M%S", time.localtime(now)) + f"-{int(now * 1000) % 1000:03d}"
    folder = os.path.join(d, name)
    n = 1
    while os.path.exists(folder):
        folder = os.path.join(d, f"{name}-{n}"); n += 1
    os.makedirs(folder)
    files = {}
    base = os.path.basename(memory_file)
    shutil.copyfile(memory_file, os.path.join(folder, base))
    files[base] = _sha256(os.path.join(folder, base))
    report = {"past_unchanged": None}
    rows = None
    if ledger_path and (ledger_conn is not None or os.path.exists(ledger_path)):
        lbase = os.path.basename(ledger_path)
        dst = sqlite3.connect(os.path.join(folder, lbase))
        src = ledger_conn if ledger_conn is not None else sqlite3.connect(ledger_path)
        upto = (prev[1].get("rows") or {}).get("count") if prev else None
        try:
            src.backup(dst)                 # 쓰는 중이어도 한 시점의 온전한 사본
            dst.execute("PRAGMA journal_mode=DELETE")   # 사본은 파일 하나로(-wal/-shm 안 남김)
            count, digest, prefix = rows_digest(dst, upto)
        finally:
            dst.close()
            if ledger_conn is None:
                src.close()
        files[lbase] = _sha256(os.path.join(folder, lbase))
        rows = {"count": count, "sha256": digest}
        if prev and upto is not None:
            report["past_unchanged"] = (prefix == prev[1]["rows"]["sha256"])
    manifest = {"made": now, "files": files, "rows": rows,
                "previous": os.path.basename(prev[0]) if prev else None,
                "past_unchanged": report["past_unchanged"]}
    man = os.path.join(folder, "manifest.json")
    with open(man, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    for fn in list(files) + ["manifest.json"]:
        _lock(os.path.join(folder, fn))
    # 이전 판 정리: 예전 기억이 바뀐 걸 본 때는 증거로 남기고 지우지 않는다
    removed = []
    if report["past_unchanged"] is not False:
        for f, m in seals(memory_file)[keep:]:
            for fn in os.listdir(f):
                _unlock(os.path.join(f, fn))
            shutil.rmtree(f)
            removed.append(os.path.basename(f))
    report.update({"folder": folder, "rows": rows, "removed": removed})
    return report


def _move_aside(path, tag):
    if os.path.exists(path):
        dst = f"{path}.손상-{tag}"
        os.replace(path, dst)
        return dst
    return None


def check(memory_file, ledger_path=None, now=None, backups=()):
    """켤 때: 기억이 멀쩡한지 보고, 망가졌으면 멀쩡한 최신 잠금판으로 되돌린다.
    PC 안 잠금판이 모두 망가졌으면 PC 밖 사본(backups: 사본을 둔 곳들)에서 찾는다.
    돌려주는 값: {"ok": 멀쩡?, "restored": 되돌린 판 이름 또는 None, "why": 이유, "moved": 옮긴 파일}"""
    all_seals = seals(memory_file) + (backup_seals(memory_file, backups) if backups else [])
    if not all_seals:
        return {"ok": True, "restored": None, "why": "잠근 판 없음(확인할 것 없음)", "moved": []}
    problems = []
    if not os.path.exists(memory_file):
        problems.append("기억 파일이 없어짐")
    else:
        try:
            with open(memory_file, encoding="utf-8") as f:
                json.load(f)
        except Exception:
            problems.append("기억 파일이 깨짐(읽을 수 없음)")
        sc = sidecar(memory_file)
        if not problems and os.path.exists(sc):
            with open(sc, encoding="ascii", errors="replace") as f:
                if f.read().strip() != _sha256(memory_file):
                    problems.append("기억 파일이 저장 때와 다름")
    good = next(((f, m) for f, m in all_seals if seal_ok(f, m)), None)
    if ledger_path and os.path.exists(ledger_path) and good and good[1].get("rows"):
        try:
            c = sqlite3.connect(ledger_path)
            try:
                _, _, prefix = rows_digest(c, good[1]["rows"]["count"])
            finally:
                c.close()
            if prefix != good[1]["rows"]["sha256"]:
                problems.append("예전 기억(장부 앞부분)이 바뀜")
        except Exception:
            problems.append("장부가 깨짐(읽을 수 없음)")
    if not problems:
        return {"ok": True, "restored": None, "why": "멀쩡함", "moved": []}
    if good is None:
        return {"ok": False, "restored": None, "why": "; ".join(problems) + " — 멀쩡한 잠금판도 없음", "moved": []}
    tag = time.strftime("%Y%m%d-%H%M%S", time.localtime(time.time() if now is None else now))
    moved = []
    targets = [memory_file, sidecar(memory_file)]
    if ledger_path:
        targets += [ledger_path, ledger_path + "-wal", ledger_path + "-shm"]
    for p in targets:
        m = _move_aside(p, tag)
        if m:
            moved.append(m)
    folder, manifest = good
    for fn in manifest["files"]:
        dst = memory_file if fn == os.path.basename(memory_file) else os.path.join(os.path.dirname(os.path.abspath(memory_file)), fn)
        shutil.copyfile(os.path.join(folder, fn), dst)
        _unlock(dst)
    write_sidecar(memory_file)
    return {"ok": False, "restored": os.path.basename(folder), "why": "; ".join(problems), "moved": moved}


# ───────────── PC 밖 사본(USB·외장 하드) ─────────────
def backup_targets(extra=()):
    """사본을 둘 곳: config.BACKUP_FOLDERS + 'AGI아기_백업' 폴더가 있는 드라이브(윈도우 D:~Z:)."""
    out = []
    for p in extra or ():
        if p and os.path.isdir(p):
            out.append(os.path.abspath(p))
    if os.name == "nt":
        import string
        for letter in string.ascii_uppercase[3:]:          # C: (보통 이 PC)는 빼고 D:부터
            p = f"{letter}:\\{BACKUP_MARK}"
            try:
                if os.path.isdir(p):
                    out.append(p)
            except OSError:
                pass
    seen, uniq = set(), []
    for p in out:
        if p not in seen:
            seen.add(p); uniq.append(p)
    return uniq


def _backup_root(target, memory_file):
    return os.path.join(target, os.path.basename(os.path.splitext(os.path.abspath(memory_file))[0]))


def backup(memory_file, targets, keep=KEEP):
    """멀쩡한 최신 잠금판을 PC 밖으로 복사한다(지문 확인, 읽기 전용, 거기서도 2개만)."""
    good = next(((f, m) for f, m in seals(memory_file) if seal_ok(f, m)), None)
    if good is None:
        return {"copied": [], "why": "복사할 멀쩡한 잠금판 없음"}
    folder, manifest = good
    name = os.path.basename(folder)
    copied, failed = [], []
    for t in targets:
        root = _backup_root(t, memory_file)
        dst = os.path.join(root, name)
        try:
            if os.path.isdir(dst) and seal_ok(dst, _read_manifest(dst)):
                continue                                   # 이미 있음
            if os.path.isdir(dst):
                for fn in os.listdir(dst):
                    _unlock(os.path.join(dst, fn))
                shutil.rmtree(dst)
            os.makedirs(root, exist_ok=True)
            shutil.copytree(folder, dst)
            for fn in os.listdir(dst):
                _lock(os.path.join(dst, fn))
            if not seal_ok(dst, _read_manifest(dst)):
                failed.append((t, "복사본 지문이 다름"))
                continue
            olds = sorted((d for d in os.listdir(root) if os.path.isfile(os.path.join(root, d, "manifest.json"))), reverse=True)
            for d in olds[keep:]:
                full = os.path.join(root, d)
                for fn in os.listdir(full):
                    _unlock(os.path.join(full, fn))
                shutil.rmtree(full)
            copied.append(dst)
        except OSError as e:
            failed.append((t, f"{type(e).__name__}: {e}"))
    return {"copied": copied, "failed": failed, "seal": name}


def _read_manifest(folder):
    try:
        with open(os.path.join(folder, "manifest.json"), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def backup_seals(memory_file, targets):
    """PC 밖 사본들(새것부터) — 켤 때 PC 안 잠금판이 모두 망가졌을 때 쓴다."""
    out = []
    for t in targets:
        root = _backup_root(t, memory_file)
        if not os.path.isdir(root):
            continue
        for d in sorted(os.listdir(root), reverse=True):
            full = os.path.join(root, d)
            m = _read_manifest(full)
            if m is not None:
                out.append((full, m))
    out.sort(key=lambda fm: fm[1].get("made", 0), reverse=True)
    return out
