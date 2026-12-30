"""따라 하는 말도 내 말을 내는 길로 시험(진행기록 163).

  1. 내 말은 한두 낱말인데(가장 긴 말은 오래전 세 낱말) 따라만 해 본 낱말이 많아도, 바로 따라 하는 말은 전에 한 내 말에서
     한 군데만 바뀐 것까지: 내 말 '감'에 이어진 '감 네'(두 낱말), 내 말과 이어지지 않는 '이야기'는 그 낱말 하나.
     (162까지는 가장 긴 내 말 길이만큼 따라만 해 본 낱말을 다 내서 '감 네 모든'·'모든 것 이야기'.)
  2. 바로 따라 할 땐 들은 차례에서 이어진 마디만: 내 말 '사과 과일'이 있어도 '사과 빨갛다 과일'에서는 '사과 빨갛다'
     (사이를 건너뛴 '사과 과일'이 아님). 기억에서 꺼내 하는 내 말은 건너뛰어도 됨('사과 과일' — 162).
  3. 바로 따라 한 말은 내 말보다 길지 않음: 들은 말이 길어도 내 말로 해 본 가장 긴 말까지.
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
        random.seed(63)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.AWAY_RATE = 0.0
        m, f = bb._language()
        words = ["가지", "나무", "다리", "감", "네", "모든", "것", "이야기", "사과", "빨갛다", "과일"]
        real_segments = m.segments
        m.segments = lambda text, _r=real_segments: (text.split() if text and all(w in words for w in text.split())
                                                     else _r(text))
        bb.said_units, bb.own_units, bb.own_said_max = {}, {}, 0
        bb._said_units().update(words)                      # 따라 해 본 것까지 다 말해 본 조각
        bb._note_said("가지 나무 다리")                      # 오래전 내 말 세 낱말
        bb._note_said("감")                                 # 요즘 내 말은 낱말 하나
        a = bb._say_content(ll.SAY_ECHO, "감", "감 네 모든 것")[0]
        b = bb._say_content(ll.SAY_ECHO, "이야기", "네 모든 것 이야기")[0]
        results.append(check(f"따라 하는 말도 전에 한 내 말에서 한 군데만: '{a}' / '{b}' (가장 긴 내 말 {bb.own_said_max})",
                             a == "감 네" and b == "이야기" and bb.own_said_max == 3))

        bb._note_said("사과 과일")
        echo = bb._say_content(ll.SAY_ECHO, "사과", "사과 빨갛다 과일")[0]
        bb.read_pages["사과"] = {"text": "사과 빨갛다 과일", "source": "dict", "tick": bb.lived}
        read = bb._say_content(ll.SAY_READ, "사과")[0]
        results.append(check(f"바로 따라 할 땐 이어진 마디만: '{echo}', 기억에서 꺼낼 땐 건너뛰어도: '{read}'",
                             echo == "사과 빨갛다" and read == "사과 과일"))

        bb.own_said_max = 2
        long_ = bb._say_content(ll.SAY_ECHO, "나무", "가지 나무 다리")[0]
        results.append(check(f"바로 따라 한 말은 내 말로 해 본 가장 긴 말까지(2): '{long_}'",
                             len(long_.split()) <= 2 and "나무" in long_.split()))
        m.segments = real_segments
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
