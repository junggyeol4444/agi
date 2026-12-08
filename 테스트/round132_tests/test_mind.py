"""남의 마음이 있는 세상 시험 — 사람은 자기가 본 대로 안다(틀린 믿음).

  근거: 네 살 무렵 아이는 남이 사실과 다르게(틀리게) 믿을 수 있음을 안다 — 자리를 비운 사이 물건이 옮겨지면
  그 사람은 옛 자리를 찾을 것을 안다(Wellman, Cross & Watson 2001, '샐리-앤' 과제). 세상에는 그런 일이 일어날
  거리(자리를 비우는 사람, 옮겨지는 파일)를 둔다.

  (세상 쪽: 시뮬 사람)
  1. 사람이 가끔 자리를 비우고(away) 돌아옴(back). 없는 동안 누군가 파일을 옮기면 사람은 모름 → 돌아와서 옛 폴더를 열어 찾음.
  2. 보는 앞에서 옮겨지면 사람도 앎 → 아기가 말해 주면 '응 알아'. 옛 자리에서 찾는 사람에게 새 자리를 말해 주면 고마워함
     (이름만 말하면 아님).
  (아기 쪽에 정해 둔 '사람이 본 것 따지기·옮겨진 걸 먼저 말해 주기' 규칙은 2026-12-08에 뺌 — 아기처럼_바꾸기_목록.txt 라.
   세상 쪽은 그대로)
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
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        baby.set_setting("world", "computer")
        random.seed(41)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        person = env.person
        person.pending = None
        person.talk_rate = 0.2
        person.SEEK_RATE = 0.0

        # 1. 자리 비움 → 그 사이 옮김 → 돌아와 옛 폴더에서 찾음
        person.AWAY_RATE = 1.0
        ev = person.maybe_talk(env.screen)
        person.AWAY_RATE = 0.0
        env.MOVE_AWAY, env.MOVE_PRESENT = 1.0, 0.0
        moved = env._maybe_move()
        env.MOVE_AWAY = 0.0
        evs = [person.maybe_talk(env.screen) for _ in range(person.AWAY_STEPS)]
        back = [e for e in evs if e]
        sk = dict(person.seeking or {})
        look = person.act(env.screen)
        stem = moved[0]["moved"].rsplit(".", 1)[0] if moved else ""
        results.append(check("자리를 비운 사이 옮겨지면 사람은 모름 → 돌아와서 옛 폴더를 열어 찾음",
                             (ev or {}).get("type") == "away" and moved and back and back[-1]["type"] == "back"
                             and sk.get("word") == stem and sk.get("believed") == moved[0]["from"]
                             and look and look[0]["word"] == moved[0]["from"]))

        # 2. 이름만 말하면 아님, 새 자리를 말하면 고마워함
        person.hear(stem)
        none_ = person.maybe_talk(env.screen)
        person.hear(f"{stem} {moved[0]['to']}")
        thanks = person.maybe_talk(env.screen)
        env.MOVE_PRESENT = 1.0
        seen = env._maybe_move()
        env.MOVE_PRESENT = 0.0
        s2 = seen[0]["moved"].rsplit(".", 1)[0]
        person.hear(f"{s2} {seen[0]['to']}")
        knew = person.maybe_talk(env.screen)
        results.append(check("옛 자리에서 찾는 사람에게 새 자리를 말하면 고마워함(이름만은 아님), 보는 앞에서 옮긴 건 '알아'",
                             none_ is None and (thanks or {}).get("type") == "thanks"
                             and person.beliefs[stem] == moved[0]["to"] and (knew or {}).get("type") == "knew"))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
