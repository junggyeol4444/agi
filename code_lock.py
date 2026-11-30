"""코드 잠금: 프로그램 파일이 몰래 바뀌었는지 확인하고, 읽기 전용으로 잠근다.

사용자가 정한 것(2026-11-30): 학습 데이터뿐 아니라 다른 코드들도 잠근다.
  - 저장소의 '코드_지문.txt'에 파일마다 지문(sha256)을 적어 둔다(개발할 때 만든다).
  - server.py를 켤 때 지문을 맞춰 보고, 하나라도 다르거나 없으면 켜지 않고 어느 파일인지 알려 준다.
  - 맞으면 코드 파일을 읽기 전용으로 잠근다.
  - config.py(허락 폴더·프로그램을 직접 고치는 파일)는 잠그지 않는다.
  - 윈도우에서 git이 줄 끝을 바꿔도(LF↔CRLF) 같은 파일로 본다.
한계: 지문 목록도 같은 PC에 있어서, 이걸 알고 목록까지 고치는 악성 프로그램은 못 막는다.

쓰는 법:
  python code_lock.py --check    지문 확인만
  python code_lock.py --unlock   업데이트(git pull, 새로 받기) 전에 잠금 풀기
  python code_lock.py --accept   직접 코드를 고친 뒤 지금 상태를 새 지문으로 받아들이기
  python code_lock.py --make     (개발용) 지문 목록 새로 만들기
"""
import hashlib
import os
import stat
import subprocess
import sys

MANIFEST = "코드_지문.txt"
NOT_LOCKED = {"config.py"}
CODE_EXT = (".py", ".html", ".bat")


def digest(path):
    with open(path, "rb") as f:
        data = f.read()
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def _repo_code_files(root):
    """개발용: git이 아는 코드 파일(시험 폴더·옛 엔진 사본·config.py 제외)."""
    out = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True).stdout
    files = []
    for p in out.splitlines():
        if not p.endswith(CODE_EXT) or os.path.basename(p) in NOT_LOCKED:
            continue
        if p.startswith(("round", "round117_engine/")) and "/" in p:
            continue
        files.append(p)
    return sorted(files)


def make(root, files=None):
    files = files if files is not None else _repo_code_files(root)
    lines = [f"{digest(os.path.join(root, p))}  {p}" for p in files]
    with open(os.path.join(root, MANIFEST), "w", encoding="utf-8", newline="\n") as f:
        f.write("# 코드 지문(sha256, 줄 끝 LF 기준) — code_lock.py가 만들고 확인한다\n")
        f.write("\n".join(lines) + "\n")
    return files


def read_manifest(root):
    path = os.path.join(root, MANIFEST)
    if not os.path.isfile(path):
        return None
    out = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            d, _, p = line.partition("  ")
            out[p] = d
    return out


def check(root):
    """바뀌었거나 없어진 코드 파일 목록. 지문 목록이 없으면 None."""
    man = read_manifest(root)
    if man is None:
        return None
    bad = []
    for p, d in man.items():
        full = os.path.join(root, p)
        if not os.path.isfile(full):
            bad.append((p, "없어짐"))
        elif digest(full) != d:
            bad.append((p, "바뀜"))
    return bad


def _set(root, readonly):
    man = read_manifest(root) or {}
    for p in list(man) + [MANIFEST]:
        full = os.path.join(root, p)
        if os.path.isfile(full):
            os.chmod(full, stat.S_IREAD if readonly else (stat.S_IREAD | stat.S_IWRITE))
    return len(man)


def lock(root):
    return _set(root, True)


def unlock(root):
    return _set(root, False)


def startup_check(root):
    """server.py가 켤 때 부른다. 켜도 되면 True(그리고 잠근다)."""
    bad = check(root)
    if bad is None:
        print("[코드 잠금] 지문 목록(코드_지문.txt)이 없어서 확인 못 함 — 그대로 켬")
        return True
    if bad:
        print("[코드 잠금] 프로그램 파일이 지문과 달라서 켜지 않아요:")
        for p, why in bad:
            print(f"   - {p}: {why}")
        print("   직접 고친 게 아니면: GitHub에서 다시 받으세요(받기 전에 python code_lock.py --unlock).")
        print("   직접 고친 거면: python code_lock.py --accept 후 다시 켜세요.")
        return False
    n = lock(root)
    print(f"[코드 잠금] 프로그램 파일 {n}개 지문 확인, 읽기 전용으로 잠금(업데이트 전엔 python code_lock.py --unlock)")
    return True


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    arg = sys.argv[1] if len(sys.argv) > 1 else "--check"
    if arg == "--make":
        print("지문 만든 파일:", len(make(here)))
    elif arg == "--unlock":
        print("잠금 풂:", unlock(here), "개")
    elif arg == "--accept":
        man = read_manifest(here) or {}
        unlock(here)
        files = sorted(p for p in man if os.path.isfile(os.path.join(here, p)))
        make(here, files)
        print("지금 상태를 새 지문으로 받아들임:", len(files), "개 (잠금은 다음에 켤 때)")
    else:
        bad = check(here)
        print("지문 목록 없음" if bad is None else ("모두 맞음" if not bad else bad))
