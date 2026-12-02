"""'클린' 폴더를 '테스트' 폴더의 프로그램 코드와 똑같이 맞춘다(개발용).

저장소에는 폴더가 두 개 있다.
  테스트/  프로그램 코드 + 시험·재는 도구·개발 기록·보류 코드. 시험 삼아 학습시켜도 되는 곳.
  클린/    개발이 끝난 프로그램 코드만(시험·개발 기록 없음). 내려받아 처음부터 학습시킬 때 쓰는 곳.
학습한 기억(baby_memory.json 등)과 받은 사전(dict_cache 등)은 원래 깃허브에 올라가지 않는다(.gitignore).

쓰는 법(커밋하기 전에 테스트 폴더에서):
  python 클린_맞추기.py
하는 일:
  1) 테스트 맨 위의 프로그램 파일(.py .html .bat .sh)과 requirements.txt·읽어보세요.txt를 클린으로 복사
     (개발용 파일은 빼고: 이 파일, round117_apply.py)
  2) 클린에만 남아 있는 옛 프로그램 파일은 지움(위 종류만 — 학습 기억 같은 다른 파일은 안 건드림)
  3) git add 한 뒤 두 폴더 모두 코드 지문(코드_지문.txt)을 새로 만듦
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CLEAN = os.path.join(os.path.dirname(HERE), "클린")
CODE_EXT = (".py", ".html", ".bat", ".sh")
EXTRA = ("requirements.txt", "읽어보세요.txt")
DEV_ONLY = {"클린_맞추기.py", "round117_apply.py"}


def program_files(folder):
    out = []
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if not os.path.isfile(path) or name in DEV_ONLY:
            continue
        if name.endswith(CODE_EXT) or name in EXTRA:
            out.append(name)
    return out


def main():
    os.makedirs(CLEAN, exist_ok=True)
    want = program_files(HERE)
    for name in want:
        shutil.copy2(os.path.join(HERE, name), os.path.join(CLEAN, name))
    removed = [name for name in program_files(CLEAN) if name not in want]
    for name in removed:
        os.remove(os.path.join(CLEAN, name))
    subprocess.run(["git", "add", "-A", "--", CLEAN], cwd=HERE, check=True)
    for folder in (HERE, CLEAN):
        subprocess.run([sys.executable, os.path.join(folder, "code_lock.py"), "--make"], cwd=folder, check=True)
    subprocess.run(["git", "add", "-A", "--", HERE, CLEAN], cwd=HERE, check=True)
    print(f"클린에 맞춘 파일 {len(want)}개" + (f", 지운 옛 파일 {len(removed)}개: {', '.join(removed)}" if removed else ""))


if __name__ == "__main__":
    main()
