"""내 말은 전에 한 내 말에서 한 군데만 바꿔 시험(진행기록 162).

  1. 전에 내 말로 해 본 낱말이 하나도 없는 말에서 꺼내 말하면 낱말 하나(말해 본 조각이 많고 두 낱말 말을 해 봤어도).
  2. 내 말로 '사과 과일'을 해 봤으면 그 뒤에 낱말 하나 덧붙인 세 낱말까지(사이에 낀 낱말은 건너뜀) — 들은 차례대로.
  3. '사과 과일'이 차례대로 없는 말에서는 두 낱말까지(전엔 가장 긴 말 + 1이라 세 낱말이었음).
  4. 한 자리 바꿔 넣기: '사과 과일 나무'를 해 봤으면 '사과 꽃 나무'(세 낱말).
  5. 가장 긴 말은 전에 한 가장 긴 말에 하나 덧붙일 때만: '사과 과일 나무' 다음엔 네 낱말까지(다섯은 안 됨), 들은 것도 같은 규칙.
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
        random.seed(62)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.AWAY_RATE = 0.0
        m, f = bb._language()
        words = ["사과", "빨갛다", "둥글다", "과일", "나무", "열매", "꽃"]
        real_segments = m.segments
        m.segments = lambda text, _r=real_segments: (text.split() if text and all(w in words for w in text.split())
                                                     else _r(text))
        bb.said_units, bb.own_units, bb.own_said_max = {}, {}, 0
        bb._said_units().update(words)

        bb._say(env, "사과", why=ll.SAY_READ)
        bb._say(env, "사과 과일", why=ll.SAY_READ)              # 내 말로 두 낱말
        bb.read_pages["꽃"] = {"text": "꽃 열매 빨갛다 둥글다", "source": "dict", "tick": bb.lived}
        one = bb._say_content(ll.SAY_READ, "꽃")[0]
        results.append(check(f"내 말로 해 본 낱말이 없는 말에선 낱말 하나(두 낱말 말을 해 봤어도): '{one}'", one == "꽃"))

        bb.read_pages["사과"] = {"text": "사과 빨갛다 과일 나무", "source": "dict", "tick": bb.lived}
        add = bb._say_content(ll.SAY_READ, "사과")[0]
        results.append(check(f"'사과 과일'을 해 봤으면 끝에 하나 덧붙여 세 낱말: '{add}'", add == "사과 과일 나무"))

        bb.read_pages["사과"] = {"text": "사과 나무 열매 빨갛다", "source": "dict", "tick": bb.lived}
        two = bb._say_content(ll.SAY_READ, "사과")[0]
        results.append(check(f"'사과 과일'이 없는 말에선 두 낱말까지: '{two}' (가장 긴 내 말 {bb.own_said_max})",
                             len(two.split()) == 2 and two.split()[0] == "사과"))

        bb._say(env, "사과 과일 나무", why=ll.SAY_READ)
        bb.read_pages["사과"] = {"text": "사과 꽃 나무", "source": "dict", "tick": bb.lived}
        sub = bb._say_content(ll.SAY_READ, "사과")[0]
        results.append(check(f"한 자리 바꿔 넣기: '{sub}'", sub == "사과 꽃 나무"))

        bb.read_pages["사과"] = {"text": "사과 과일 나무 열매 빨갛다", "source": "dict", "tick": bb.lived}
        bb.heard_answers["사과"] = [{"text": "사과 과일 나무 열매 빨갛다", "tick": bb.lived, "from": "simulation", "how": "알려 줌"}]
        grow = bb._say_content(ll.SAY_READ, "사과")[0]
        heard = bb._say_content(ll.SAY_HEARD, "사과")[0]
        results.append(check(f"가장 긴 말에 하나 덧붙여 네 낱말까지: '{grow}' / 들은 것 '{heard}' (가장 긴 내 말 {bb.own_said_max})",
                             bb.own_said_max == 3 and grow == "사과 과일 나무 열매" and heard == grow))
        m.segments = real_segments
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
