"""따라 할 땐 그 낱말이 든 한 마디에서, 같은 낱말은 한 번만 시험(진행기록 159).

  1. 입으로 낼 때 같은 낱말은 한 번만(끝쪽 것을 남김): '물 강 물' → '강 물'.
  2. 바로 따라 할 땐 그 낱말이 든 마지막 마디에서만: '강 다른 것. 물 좋다'에서 '물'을 따라 하면 '물'(앞 마디의 '다른'은 안 붙음).
  3. 그 낱말이 여러 마디에 있으면 마지막 마디: '물 강 좋다. 다른 물 보다' → '다른 물'.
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
        random.seed(59)
        bb = baby.Baby()
        bb.live(3)
        m, f = bb._language()
        known = {"물", "강", "다른", "것", "좋다", "보다"}
        real_segments = m.segments

        def segs(text, _r=real_segments):
            ws = [w.strip(".!?") for w in str(text).split()]
            return [w for w in ws if w] if ws and all(w in known for w in ws if w) else _r(text)
        m.segments = segs
        bb.said_units, bb.own_units, bb.own_said_max = {}, {}, 0
        bb._said_units().update(["강", "다른"])
        once = bb._reproduce("물 강 물", "물")
        results.append(check(f"같은 낱말은 한 번만: '{once}'", once == "강 물"))

        bb.own_said_max = 2
        bb._note_said("물")                                 # 내 말로 '물'을 해 본 아기 — 따라 할 새것은 '물'이 든 잇기(163·165)
        last = bb._say_content(ll.SAY_ECHO, "물", "강 다른 것. 물 좋다")[0]
        results.append(check(f"그 낱말이 든 마디에서만 따라 함: '{last}'", last == "물"))

        twice = bb._say_content(ll.SAY_ECHO, "물", "물 강 좋다. 다른 물 보다")[0]
        results.append(check(f"여러 마디에 있으면 마지막 마디: '{twice}'", twice == "다른 물"))
        m.segments = real_segments
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
