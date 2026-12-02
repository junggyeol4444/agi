"""시키지 않아도 먼저 돕기 시험 (computer_world SimPerson.act·seeking, baby._watch_seeking·_thanked).

  근거: 18개월 아이도 남이 목표를 이루지 못하고 헤매면 시키지 않아도 돕는다(Warneken & Tomasello 2006),
  남이 찾는 것을 가리켜 알려 주기도 한다.

  (세상 쪽: 시뮬 사람)
  1. 부탁이 없고 사람이 곁에 있으면 가끔 스스로 무언가를 찾는데, 한 글자를 잘못 쳐서 헤맴(아기는 친 것만 봄).
     오래 못 찾으면 그만두고, 가끔 스스로 찾음. 사람이 조용하면(talk_rate 0) 안 찾음.
  2. 찾는 동안 아기가 그걸 말해 주거나 화면에 보여 주면 고마워하고 그침.
  (아기 쪽)
  3. 사람이 친 말과 한 글자만 다른 아는 이름을 알아봄(모르는 건 아님).
  4. 같은 걸 2번 넘게 헤매면 시키지 않아도 먼저 알려 줌(어디서 봤는지 알면 곳도). 사람 부탁을 하는 중이면 안 함.
     사람이 지금도 헤맬 때만(이번 걸음에 또 쳤을 때), 이번 걸음에 이미 다른 말을 했으면 안 함.
  5. 고마워하면 좋았다(다음엔 조금 더 일찍), 반응이 없으면 다음엔 좀 더 기다렸다 도움.
  6. 엔진: 살면서 사람이 헤매면 아기가 알려 주고 사람이 고마워함. 저장 후에도 그대로, 성장 보기에 '먼저 돕기'.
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
        bb.RECALL_PROB = 0.0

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

        # 3. 한 글자 다른 아는 이름
        target = sorted(t for t in env.source.titles() if len(t) >= 2 and all("가" <= c <= "힣" for c in t))[0]
        bb.read_pages[target] = {"text": "읽은 글", "times": 2}
        typo = target[:-1] + ("가" if target[-1] != "가" else "나")
        results.append(check("사람이 친 말과 한 글자만 다른 아는 이름을 알아봄(모르는 건 아님)",
                             bb._similar_known(typo) == target and bb._similar_known("뷁뷁뷁뷁") is None))

        # 4. 2번 넘게 헤매면 먼저 알려 줌 / 사람 부탁 중이면 안 함
        bb.help_state = {}
        said = []
        env.agent_say = lambda text: said.append(text)
        for i in range(3):
            env.person_seen = [{"do": "type", "as": "search", "word": typo}]
            bb._watch_seeking(env, bb.lived + i)
        told_after_three = list(said)
        bb.help_state = {}
        said.clear()
        bb.current_goal = {"word": "고래", "from": "simulation", "frame": "_ 찾아줘", "since": bb.lived}
        for i in range(4):
            env.person_seen = [{"do": "type", "as": "search", "word": typo}]
            bb._watch_seeking(env, bb.lived + i)
        busy_said = list(said)
        bb.current_goal = {}
        results.append(check("같은 걸 2번 넘게 헤매면 먼저 알려 줌, 사람 부탁을 하는 중이면 안 함",
                             len(told_after_three) == 1 and target in told_after_three[0] and busy_said == []))

        # 4-2. 이번 걸음에 이미 다른 말을 했거나 사람이 이제 안 치면 끼어들지 않음(물음에 한 대답을 덮지 않게)
        bb.help_state = {}
        said.clear()
        for i in range(3):
            env.person_seen = [{"do": "type", "as": "search", "word": typo}]
            bb.lived = 50 + i
            if i == 2:
                bb._spoke_tick = bb.lived
            bb._watch_seeking(env, bb.lived)
        blocked = list(said)
        env.person_seen = []
        bb.lived = 53
        bb._watch_seeking(env, bb.lived)
        after_stop = list(said)
        env.person_seen = [{"do": "type", "as": "search", "word": typo}]
        bb.lived = 54
        bb._watch_seeking(env, bb.lived)
        results.append(check("이번 걸음에 이미 말했거나 사람이 안 칠 땐 끼어들지 않고, 다시 헤매면 알려 줌",
                             blocked == [] and after_stop == [] and len(said) == 1))

        # 5. 고마워하면 조금 더 일찍, 반응 없으면 더 기다림
        bb.help_state = {}
        hs = bb._helps()
        hs["wait"] = 3
        for i in range(5):
            env.person_seen = [{"do": "type", "as": "search", "word": typo}]
            bb.lived = 100 + i
            bb._watch_seeking(env, bb.lived)
        bb._thanked("고마워")
        after_thanks = hs["wait"]
        hs["watch"] = None
        for i in range(5):
            env.person_seen = [{"do": "type", "as": "search", "word": typo}]
            bb.lived = 200 + i
            bb._watch_seeking(env, bb.lived)
        env.person_seen = []
        for i in range(5):
            bb.lived = 210 + i
            bb._watch_seeking(env, bb.lived)
        results.append(check("고마워하면 다음엔 조금 더 일찍(3 → 2), 반응 없으면 더 기다림(2 → 3)",
                             after_thanks == 2 and hs["wait"] == 3 and hs["thanked"] == 1 and hs["ignored"] == 1))
        del env.agent_say

        # 6. 엔진
        bb.help_state = {}
        env.person_seen = []
        person.talk_rate = 0.2
        person.seek_log = []
        person.seeking = {"word": target, "tries": 0, "typos": [typo]}
        baby.SELF_GOAL_PROB = 0.0
        for _ in range(12):
            bb.live_one()
            if person.seek_log:
                break
        results.append(check("엔진: 사람이 헤매면 아기가 알려 주고 사람이 고마워함",
                             person.seek_log and person.seek_log[-1][2] == "아기가 도움" and bb._helps()["thanked"] >= 1))

        bb.save()
        bb._close_long_memory()
        c2 = baby.Baby()
        c2.load_recovering()
        gv = c2.growth_view()
        results.append(check("저장 후에도 그대로, 성장 보기에 '먼저 돕기'",
                             c2.help_state == bb.help_state and "먼저 돕기" in str(gv)))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
