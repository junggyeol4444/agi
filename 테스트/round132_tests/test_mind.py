"""남의 마음 알기 시험 — 사람은 자기가 본 대로 안다(틀린 믿음).

  근거: 네 살 무렵 아이는 남이 사실과 다르게(틀리게) 믿을 수 있음을 안다 — 자리를 비운 사이 물건이 옮겨지면
  그 사람은 옛 자리를 찾을 것을 안다(Wellman, Cross & Watson 2001, '샐리-앤' 과제). 더 어린 아이는 자기가 아는 걸
  남도 안다고 여긴다.

  (세상 쪽: 시뮬 사람)
  1. 사람이 가끔 자리를 비우고(away) 돌아옴(back). 없는 동안 누군가 파일을 옮기면 사람은 모름 → 돌아와서 옛 폴더를 열어 찾음.
  2. 보는 앞에서 옮겨지면 사람도 앎 → 아기가 말해 주면 '응 알아'. 옛 자리에서 찾는 사람에게 새 자리를 말해 주면 고마워함
     (이름만 말하면 아님).
  (아기 쪽)
  3. 처음엔 옮겨진 걸 보면 사람이 같이 봤어도 말해 줌(자기가 아는 걸 남도 모를 거라 여김) → '알아'를 겪으면
     같이 본 일은 말 안 함.
  4. 사람이 없을 때 옮겨진 건 돌아오면 먼저 새 자리를 알려 줌 → 고마워함 → 계속 그렇게.
     여러 개면 사람이 막 연 옛 폴더에 있던 것부터(Buttelmann·Carpenter·Tomasello 2009), 두 번 옮겨진 건 지금 자리로.
     말해 줬는데도 그 옛 폴더를 또 열면 찾는 게 그게 아님 → 같은 곳에서 옮겨진 다른 것.
  5. 엔진: 살면서 자리를 비운 사이 옮겨진 걸 돌아온 사람에게 알려 주고 사람이 고마워함.
  6. 저장 후에도 그대로, 성장 보기에 '남의 마음'.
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
        random.seed(41)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        person = env.person
        person.pending = None
        person.talk_rate = 0.2
        person.SEEK_RATE = 0.0
        bb.RECALL_PROB = 0.0
        files = env.files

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

        # 3·4. 아기: 처음엔 같이 본 것도 말함 → '알아' → 다음엔 안 함 / 못 본 건 돌아오면 알려 줌 → 고마워함
        # (여기선 '무엇 어디' 두 낱말로 말할 수 있을 때 — 한 낱말 때는 말하기 시험에서 따로 봄)
        bb.SPEAK_GROWS = False
        said = []
        env.agent_say = lambda text: said.append(text)
        bb.mind_state = {}
        bb.help_state = {}
        bb.current_goal = {}
        env.person_seen = []
        st = bb._mind()

        def step():
            bb.lived += 1
            bb._mind_step(env, bb.lived)

        bb._person_left(False, env, bb.lived)
        bb._see_move({"moved": "가.txt", "from": "A", "to": "B"}, env, bb.lived)
        step()
        first_told = list(said)
        bb._mind_reply(False, "응 알아")
        said.clear()
        bb._see_move({"moved": "나.txt", "from": "A", "to": "C"}, env, bb.lived)
        step()
        second_told = list(said)
        bb._person_left(True, env, bb.lived)
        bb._see_move({"moved": "다.txt", "from": "C", "to": "D"}, env, bb.lived)
        step()
        during = list(said)
        bb._person_left(False, env, bb.lived)
        step()
        on_back = list(said)
        bb._mind_reply(True, "아 그게 거기 있구나, 고마워")
        results.append(check("처음엔 같이 본 것도 말함 → '알아'를 겪으면 같이 본 건 말 안 함",
                             first_told == ["가 B"] and second_told == [] and st["silent"] == 1))
        results.append(check("사람이 없을 때 옮겨진 건(그땐 말 안 하고) 돌아오면 새 자리를 먼저 알려 줌 → 고마워함",
                             during == [] and on_back == ["다 D"] and st["thanked"] == 1 and st["knew"] == 1
                             and st["stats"]["unseen"][0] > st["stats"]["saw"][0]))

        # 4-2. 여러 개가 옮겨졌으면 사람이 막 연 옛 폴더에 있던 것부터, 두 번 옮겨진 건 지금 자리로
        said.clear()
        bb._person_left(True, env, bb.lived)
        for mv in ({"moved": "사.txt", "from": "A", "to": "B"}, {"moved": "사.txt", "from": "B", "to": "C"},
                   {"moved": "바.txt", "from": "Q", "to": "R"}):
            bb._see_move(mv, env, bb.lived)
            step()
        bb._person_left(False, env, bb.lived)
        env.person_seen = [{"do": "click", "as": "follow", "word": "A"}]
        step()
        first = list(said)
        bb._mind_reply(True, "아 거기로 옮겨졌구나, 고마워")
        env.person_seen = []
        step()
        results.append(check(f"사람이 옛 폴더를 열면 거기 있던 것부터(두 번 옮겨진 건 지금 자리로) {said}",
                             first == ["사 C"] and said == ["사 C", "바 R"]))
        bb._mind_reply(True, "아 그게 거기 있구나, 고마워")

        # 4-3. 말해 줬는데도 사람이 그 옛 폴더를 또 열면 찾는 게 그게 아님 → 같은 곳에서 옮겨진 다른 걸 알려 줌
        said.clear()
        env.last_event = None
        bb._person_left(True, env, bb.lived)
        for mv in ({"moved": "아.txt", "from": "K", "to": "L"}, {"moved": "자.txt", "from": "K", "to": "M"}):
            bb._see_move(mv, env, bb.lived)
            step()
        bb._person_left(False, env, bb.lived)
        env.person_seen = [{"do": "click", "as": "follow", "word": "K"}]
        step()
        step()
        results.append(check(f"말해 줬는데 사람이 그 옛 폴더를 또 열면 그게 아님 → 같은 곳에서 옮겨진 다른 걸 알려 줌 {said}",
                             said == ["자 M", "아 L"] and st["moves"][-1].get("miss")))
        bb._mind_reply(True, "아 거기로 옮겨졌구나, 고마워")
        env.person_seen = []
        del env.agent_say

        # 5. 엔진(말하기는 자라는 그대로 — 한 낱말 때는 사람이 옛 자리를 여는 걸 보고 새 자리를 알려 줌)
        bb.SPEAK_GROWS = True
        bb.mind_state = {}
        person.seeking = None
        person.seek_log = []
        person.beliefs = None
        person.AWAY_RATE = 1.0
        env.MOVE_AWAY = 0.5
        baby.SELF_GOAL_PROB = 0.0
        done = None
        for _ in range(40):
            bb.live_one()
            person.AWAY_RATE = 0.0
            if person.seek_log:
                done = person.seek_log[-1]
                break
        env.MOVE_AWAY = 0.0
        results.append(check(f"엔진: 자리를 비운 사이 옮겨진 걸 돌아온 사람에게 알려 주고 사람이 고마워함 {done}",
                             done is not None and done[2] == "아기가 도움(옮겨진 자리)" and bb._mind()["thanked"] >= 1))

        bb.save()
        bb._close_long_memory()
        c2 = baby.Baby()
        c2.load_recovering()
        gv = c2.growth_view()
        results.append(check("저장 후에도 그대로, 성장 보기에 '남의 마음'",
                             c2.mind_state == bb.mind_state and "남의 마음" in str(gv)))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
