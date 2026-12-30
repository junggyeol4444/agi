"""내 말은 해 본 것보다 한 낱말 더까지 시험(진행기록 160).

  1. 내 말로 해 본 게 없으면 읽은 것을 꺼내 말할 때 낱말 하나(말해 본 조각이 많아도).
  2. 내 말로 두 낱말을 해 봤으면 읽은 것·들은 것을 꺼내 말할 때 세 낱말까지 — 바로 따라 할 땐 두 낱말까지(153 그대로).
  3. 해 볼수록 한 낱말씩: 세 낱말을 말했으면 다음엔 네 낱말까지.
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
        random.seed(60)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.AWAY_RATE = 0.0
        m, f = bb._language()
        words = ["사과", "빨갛다", "둥글다", "과일", "나무", "열매"]
        real_segments = m.segments
        m.segments = lambda text, _r=real_segments: (text.split() if text and all(w in words for w in text.split())
                                                     else _r(text))
        page = "사과 빨갛다 둥글다 과일 나무 열매"
        bb.read_pages["사과"] = {"text": page, "source": "dict", "tick": bb.lived}
        bb.heard_answers["사과"] = [{"text": "빨갛다 둥글다 과일 나무 열매", "tick": bb.lived, "from": "simulation", "how": "알려 줌"}]
        bb.said_units, bb.own_units, bb.own_said_max = {}, {}, 0
        bb._said_units().update(words)
        first = bb._say_content(ll.SAY_READ, "사과")[0]
        results.append(check(f"내 말로 해 본 게 없으면 읽은 것을 꺼내도 낱말 하나: '{first}'", first == "사과"))

        bb._say(env, "사과 과일", why=ll.SAY_READ)            # 내 말로 두 낱말
        read = bb._say_content(ll.SAY_READ, "사과")[0]
        heard = bb._say_content(ll.SAY_HEARD, "사과")[0]
        echo = bb._say_content(ll.SAY_ECHO, "사과", page)[0]
        results.append(check(f"두 낱말을 해 봤으면 꺼내 말하기 세 낱말까지('{read}' / '{heard}'), 바로 따라 하기 두 낱말까지('{echo}')",
                             len(read.split()) == 3 and len(heard.split()) == 3 and len(echo.split()) == 2
                             and "사과" in read.split() and "사과" in echo.split()))

        bb._say(env, read, why=ll.SAY_READ)
        more = bb._say_content(ll.SAY_READ, "사과")[0]
        results.append(check(f"세 낱말을 말한 뒤엔 네 낱말까지: '{more}' (가장 긴 내 말 {bb.own_said_max})",
                             bb.own_said_max == 3 and len(more.split()) == 4))
        m.segments = real_segments
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
