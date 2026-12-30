"""따라 하는 것은 새것이 든 가장 짧은 마디 시험(진행기록 165).

  1. 따라 하는 낱말이 아직 내 말이 아니면 그 낱말 하나 — 옆에 말해 본 낱말('것')이 있어도 붙이지 않음
     ('공책 같은 것' → '공책'. 163은 되는 것 중 가장 긴 '공책 것').
  2. 낱말은 이미 내 말이고 잇기가 새것이면 그 잇기('그림 공책' → 내 말 '그림' + 새 낱말 '공책'이 아니라, 둘 다 내 말일 때 '그림 공책').
  3. 다 이미 내 말이면 가장 짧은 것(따라 하기 반응으로는 안 나옴 — 154).
"""
import pathlib
import random
import tempfile

import language_learning as ll


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name, flush=True)
    return bool(ok)


def main():
    results = []
    import baby
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(65)
        bb = baby.Baby()
        bb.live(3)
        m, f = bb._language()
        words = ["공책", "같은", "것", "그림"]
        real_segments = m.segments
        m.segments = lambda text, _r=real_segments: (text.split() if text and all(w in words for w in text.split())
                                                     else _r(text))
        bb.said_units, bb.own_units, bb.own_said_max = {}, {}, 0
        bb._said_units().update(["공책", "것", "그림"])     # '같은'은 말해 본 적 없음
        bb._note_said("것")                                 # 내 말로 '것'(물음 칸에 친 것 같은)
        bb._note_said("그림 것")                            # 내 말로 두 낱말
        one = bb._say_content(ll.SAY_ECHO, "공책", "공책 같은 것")[0]
        results.append(check(f"새 낱말은 그 낱말 하나(옆의 '것'을 붙이지 않음): '{one}'", one == "공책"))

        bb._note_said("공책")
        bb._note_said("그림")
        pair = bb._say_content(ll.SAY_ECHO, "공책", "그림 공책")[0]
        results.append(check(f"낱말은 다 내 말이고 잇기가 새것이면 그 잇기: '{pair}' (새것인가 {bb._in_progress(pair)})",
                             pair == "그림 공책" and bb._in_progress(pair)))

        bb._note_said("그림 공책")
        known = bb._say_content(ll.SAY_ECHO, "공책", "그림 공책")[0]
        offered = ll.SAY_ECHO in bb._responses_for("공책", "그림 _", "그림 공책")
        results.append(check(f"다 이미 내 말이면 가장 짧은 것 '{known}', 따라 하기 반응 없음({not offered})",
                             known == "공책" and not offered))
        m.segments = real_segments
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
