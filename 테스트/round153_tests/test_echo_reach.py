"""바로 따라 하는 말의 길이 시험(진행기록 153).

  1. 내 말로 해 본 게 아직 없으면 들은 말을 바로 따라 할 때 눈길 간 낱말 하나만(말해 본 조각이 많아도).
  2. 내 말로 세 낱말('가지 나무 다리')을 해 봤으면 따라 하는 말도 세 낱말까지 — 전에 한 내 말에서 한 군데만 바뀐, 들은
     차례에서 이어진 마디 중 새것이 든 가장 짧은 것('다리 라면' — 165). 내 말과 이어지지 않는 낱말은 그 낱말 하나('바다' — 163).
  3. 바로 따라 한 말은 '내 말로 해 본 길이'에 안 들어감, 내 말(물음·읽은 것 말하기)은 들어감.
  4. 부모가 아기 말을 받아 하나씩 늘려 말해도 따라 하는 말은 내 말 길이를 넘지 않음.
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
        random.seed(53)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.AWAY_RATE = 0.0
        m, f = bb._language()
        heard = "가지 나무 다리 라면 마루 바다"
        segs = ["가지", "나무", "다리", "라면", "마루", "바다"]
        real_segments = m.segments
        m.segments = lambda text, _r=real_segments: (text.split() if text and all(w in segs for w in text.split())
                                                     else _r(text))
        bb.said_units = {}
        bb.own_said_max = 0
        bb._said_units().update(segs)                       # 다 말해 본 조각
        one, _ = bb._say_content(ll.SAY_ECHO, "다리", heard)
        results.append(check(f"내 말로 해 본 게 없으면 바로 따라 할 때 낱말 하나: '{one}'", one == "다리"))

        bb._note_said("가지 나무 다리")                      # 내 말로 세 낱말(물음·읽은 것 말하기 같은 것)
        mid, _ = bb._say_content(ll.SAY_ECHO, "다리", heard)
        end, _ = bb._say_content(ll.SAY_ECHO, "바다", heard)
        results.append(check(f"내 말로 세 낱말을 해 봤으면 세 낱말까지, 전에 한 내 말에서 한 군데만 바뀐 새것이 든 가장 짧은 마디: "
                             f"'{mid}' / '{end}'", mid == "다리 라면" and end == "바다" and bb._own_reach() == 3))

        before = bb.own_said_max
        bb._say(env, "가지 나무 다리 라면 마루", why=ll.SAY_ECHO)    # 바로 따라 한 말
        after_echo = bb.own_said_max
        bb._say(env, "가지 나무 다리 라면", why=ll.SAY_READ)          # 내 말(읽은 것 말하기)
        after_own = bb.own_said_max
        kept = "own_said_max" in baby.Baby._SIMPLE_STATE
        results.append(check(f"바로 따라 한 말은 내 말 길이로 안 침({before} → {after_echo}), 내 말은 침(→ {after_own}), "
                             f"저장함({kept})", before == 3 and after_echo == 3 and after_own == 4 and kept))

        m.segments = real_segments
        bb.own_said_max = 2
        bb._said_units().update(["게", "메모장"])
        grow, said = "게 게", []
        for i in range(6):
            grow = grow + " 게"
            text = f"{grow} 메모장에 그림 그리자"
            out, _ = bb._say_content(ll.SAY_ECHO, "게", text)
            said.append(out)
        results.append(check(f"부모가 하나씩 늘려 말해도 따라 하는 말은 두 낱말까지: {said}",
                             all(len(x.split()) <= 2 for x in said) and all("게" in x.split() for x in said)))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
