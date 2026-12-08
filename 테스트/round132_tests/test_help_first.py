"""사람이 스스로 무언가를 찾다 헤매는 세상 시험 (computer_world SimPerson.act·seeking).

  근거: 18개월 아이도 남이 목표를 이루지 못하고 헤매면 시키지 않아도 돕는다(Warneken & Tomasello 2006),
  남이 찾는 것을 가리켜 알려 주기도 한다. 세상에는 그런 일이 일어날 거리(헤매는 사람)를 둔다.

  (세상 쪽: 시뮬 사람)
  1. 부탁이 없고 사람이 곁에 있으면 가끔 스스로 무언가를 찾는데, 한 글자를 잘못 쳐서 헤맴(아기는 친 것만 봄).
     오래 못 찾으면 그만두고, 가끔 스스로 찾음. 사람이 조용하면(talk_rate 0) 안 찾음.
  2. 찾는 동안 아기가 그걸 말해 주거나 화면에 보여 주면 고마워하고 그침.
  (아기 쪽에 정해 둔 '헤매는 걸 보면 2번 넘게 헤맬 때 먼저 알려 주기·고마워하면 더 일찍' 규칙은 2026-12-08에 뺌 —
   아기처럼_바꾸기_목록.txt 라. 이제 아기 쪽엔 정해 둔 차례가 없고, 아기가 한 말·보여 준 화면이 마침 그걸 알려 주면
   사람이 고마워함 — 세상 쪽은 그대로)
"""
import pathlib
import random
import tempfile


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


def main():
    results = []
    import baby
    import computer_world as cw
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        baby.set_setting("world", "computer")
        random.seed(31)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        person = env.person
        person.pending = None

        # 1. 사람이 스스로 찾다 헤매기
        person.talk_rate = 0.0
        person.SEEK_RATE = 1.0
        quiet = person.act(env.screen)
        person.talk_rate = 0.2
        first = person.act(env.screen)
        sk = dict(person.seeking or {})
        typed = first[0]["word"] if first else ""
        word = sk.get("word", "")
        one_off = len(typed) == len(word) and sum(a != b for a, b in zip(typed, word)) == 1
        person.SEEK_RATE = 0.0                   # 이번 것이 끝난 뒤 새로 찾기 시작하지 않게
        steps = [person.act(env.screen) for _ in range(person.SEEK_PATIENCE + 2)]
        ended = person.seeking is None and person.seek_log and person.seek_log[-1][2] in ("그만둠", "스스로 찾음")
        results.append(check("사람이 곁에 있으면 스스로 찾다가 한 글자 잘못 쳐서 헤맴, 오래 못 찾으면 그침, 조용하면 안 찾음",
                             quiet == [] and first and first[0]["as"] == "search" and one_off and ended))

        # 2. 아기가 알려 주면 고마워함
        person.SEEK_RATE = 1.0
        person.seeking = {"word": word, "tries": 3, "typos": [typed]}
        person.hear(f"{word} 여기")
        ev = person.maybe_talk(env.screen)
        person.seeking = {"word": word, "tries": 3, "typos": [typed]}
        page = cw.Screen("page", word, [word], set(), source="x")
        ev2 = person.maybe_talk(page)
        results.append(check("찾는 동안 아기가 말해 주거나 보여 주면 고마워하고 그침",
                             (ev or {}).get("type") == "thanks" and (ev2 or {}).get("type") == "thanks"
                             and person.seeking is None and person.seek_log[-1][2] == "아기가 도움"))
        person.SEEK_RATE = 0.0

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
