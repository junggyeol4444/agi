"""주고받는 동안 여러 번 말하기 시험(2026-12-08 사용자: "니들같은 ai나 한번 말하는거지 얘는 인간 처럼 만드는거니까
그러면 안된다고"). 다시 짜기 ③(2026-12-14)에서 '알게 되면 한 번 더 말할 차례(_take_turn)'를 빼고, 차례는 주고받는 데서
오게 바꿈 — 사람이 아기가 한 것을 곧바로 받아 말하면 아기에게 다음 차례가 온다(재설계안 3-1).

  1. 사람이 물은 걸 아기가 찾아 보이면 사람이 곧바로 받아 줌("X 찾았네") → 찾아보기는 받아 준 것(좋음) → 아기에게 다음
     차례 → 읽은 것을 말하면 사람이 맞다고 하고 뜻을 말해 줌 → 그 차례도 좋음.
  2. 물은 그것을 아기가 되물으면('X?') 사람은 채점하지 않고 알려 줌 → 되물은 차례는 받아 준 것(좋음), 알려 준 말은 남음.
  3. 사람이 말하지 않으면 아기가 혼자 또 말할 차례는 없음(찾아 읽기만 해도 말 안 함 — 주고받는 중으로 남아 기다림).
  4. 사람 쪽: 물은 걸 아기가 찾아보는 게 보이면 오래 기다려 줌(안 찾아보면 전처럼 금방 그만둠).
"""
import pathlib
import random
import tempfile

import language_learning as ll


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


def read_page(bb, env, cw, word, step_on=True):
    """아기가 그 글을 처음 읽은 걸음을 꾸민다(화면·읽은 것)."""
    page = env.source.page(word)
    env.screen = cw.Screen("page", word, page["words"], page["links"], source=page["source"], text=page["text"])
    env.last_read = {"title": word, "kind": "page", "words": env.screen.visible(), "text": page["text"],
                     "source": page["source"], "first_chunk": True}
    env.last_effect, env.last_event, env.last_demo, env.friend_event = "new", None, None, None
    if step_on:
        bb.lived += 1                                  # 한 걸음 지남
    bb._after_computer_step(env, "follow")
    return page


def main():
    results = []
    import baby
    import computer_world as cw
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(23)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        person = env.person
        person.talk_rate = 0.0
        person.AWAY_RATE = 0.0
        if getattr(env, "friend", None) is not None:
            env.friend.VISIT_RATE = 0.0
        m, fl = bb._language()
        titles = sorted(t for t in env.source.titles() if len(t) >= 2 and (env.source.page(t) or {}).get("text")
                        and t not in bb.read_pages)
        w1, w2, w3, w4 = titles[:4]
        m.add_names(titles[:4])
        # 아기가 사전에서 본 적 있는 낱말로 함 — 가리킨 것·같이 보는 것·아는 것이 아닌 말은 붙잡지 않음(진행기록 143)
        bb._maps()["seen"].setdefault("사전:결과", {}).update({t: [1, 0] for t in titles[:4]})
        picks = []
        real_choose = fl.choose
        fl.choose = lambda frame, allowed=None, **kw: picks.pop(0) if picks else real_choose(frame, allowed=allowed, **kw)

        # 1. 물음 → 찾아보기 → 찾아 보임 → 사람이 곧바로 받음 → 다음 차례에 읽은 것 말함 → 맞아 + 뜻
        person.pending = {"intent": "question", "word": w1, "age": 0}
        picks[:] = [ll.SEEK]
        bb._hear_utterance(f"{w1} 뭐야?", "simulation", env)
        fr = bb.pending_utterance["frame"]
        seek0 = list(fl.values[fr].get(ll.SEEK, ll._PRIOR[ll.SEEK]))
        page = read_page(bb, env, cw, w1)
        spoke_alone = person._heard                          # 사람이 말하기 전엔 아기가 혼자 또 말하지 않음
        ev1 = person.maybe_talk(env.screen) or {}            # 사람: 아기가 찾아 보인 걸 곧바로 받음
        # 읽은 글의 말들을 전에 말해 본 적이 있는 아기로(입으로는 말해 본 만큼만 냄 — 진행기록 148)
        bb._said_units().update(m.segments(page["text"]))
        # 그만큼 긴 말도 내 말로 해 본 아기로(기억에서 꺼내 하는 내 말은 해 본 것보다 한 낱말 더까지 — 진행기록 160)
        bb.own_said_max = max(int(getattr(bb, "own_said_max", 0) or 0), len(m.segments(page["text"])))
        picks[:] = [ll.SAY_READ]
        bb._hear_utterance(ev1.get("text", ""), "simulation", env)
        fr2 = bb.pending_utterance["frame"]
        seek1 = list(fl.values[fr].get(ll.SEEK, ll._PRIOR[ll.SEEK]))
        read0 = list(fl.values[fr2].get(ll.SAY_READ, ll._PRIOR[ll.SAY_READ]))
        said = person._heard
        bb.lived += 1
        ev2 = person.maybe_talk(env.screen) or {}
        if ev2.get("type") == "tone":
            bb._hear_tone(ev2.get("text", ""), bool(ev2.get("good")))
        read1 = list(fl.values[fr2].get(ll.SAY_READ, ll._PRIOR[ll.SAY_READ]))
        results.append(check(f"찾아 보임 → 사람 '{ev1.get('text')}' → 찾아보기 {seek0}→{seek1}(받아 줌) → 다음 차례에 읽은 것 말함 → "
                             f"'{ev2.get('text')}'+뜻 → 읽은 것 {read0}→{read1}",
                             spoke_alone is None and ev1.get("type") == "utter" and w1 in ev1.get("text", "")
                             and seek1[0] == seek0[0] + 1 and said == bb._reproduce(page["text"], w1)
                             and ev2.get("type") == "tone" and ev2.get("good") and ev2.get("expand") == page["text"]
                             and read1[0] == read0[0] + 1
                             and not bb.pending_utterance and not (bb.current_goal or {}).get("word")))

        # 2. 물은 걸 되물음('X?') → 사람이 알려 줌(채점 안 함) → 되물은 차례는 받아 준 것
        env.screen = env._home()
        person.pending = {"intent": "question", "word": w2, "age": 0}
        person._heard = None
        picks[:] = [ll.SAY_ASK]
        real_compose = bb._compose_question
        bb._compose_question = lambda word, frame=None: (f"{word}?", None)   # 낱말을 올려 되묻는 시기(틀 고르기는 따로 시험함)
        bb._hear_utterance(f"{w2} 뭐야?", "simulation", env)
        bb._compose_question = real_compose
        fr_2 = bb.pending_utterance["frame"]
        ask0 = list(fl.values[fr_2].get(ll.SAY_ASK, ll._PRIOR[ll.SAY_ASK]))
        asked = person._heard
        bb.lived += 1
        ev3 = person.maybe_talk(env.screen) or {}
        if ev3.get("type") == "teach":
            # 알려 주는 말도 그냥 사람 말로 들음(진행기록 142): 바로 뒤에 이어 준 말이라 하던 이야기(w2)의 그것
            bb._hear_utterance(ev3.get("text", ""), "simulation", env)
        ask1 = list(fl.values[fr_2].get(ll.SAY_ASK, ll._PRIOR[ll.SAY_ASK]))
        text2 = env.source.page(w2)["text"]
        heard2 = [r.get("text") for r in bb.heard_answers.get(w2, [])]
        results.append(check(f"되물음 '{asked}' → 사람 {ev3.get('type')}(채점 안 함) → 되물은 차례 {ask0}→{ask1}, 알려 준 말을 "
                             f"'{w2}'에 대해 들은 것으로 남김, 주고받음은 이어짐",
                             asked and w2 in asked and ev3.get("type") == "teach" and ev3.get("text") == text2
                             and ask1[0] == ask0[0] + 1 and ask1[1] == ask0[1] and text2 in heard2
                             and (bb.pending_utterance or {}).get("word") == w2))
        bb._end_exchange(None, neutral=True)                 # (다음 확인과 섞이지 않게 이 주고받음은 끝냄)
        person.pending = None

        # 3. 사람이 말하지 않으면 혼자 또 말할 차례는 없음(찾아 읽어도) — 주고받는 중으로 남아 기다림
        env.screen = env._home()
        person._heard = None
        picks[:] = [ll.SEEK]
        bb._hear_utterance(f"{w3} 뭐야?", "simulation", env)
        read_page(bb, env, cw, w3)
        still = dict(bb.pending_utterance or {})
        results.append(check(f"사람이 말하지 않으면 혼자 또 말하지 않음(한 말 {person._heard}), 주고받는 중으로 남음({bool(still)})",
                             person._heard is None and still.get("word") == w3 and not hasattr(bb, "_take_turn")))
        bb._end_exchange(None, neutral=True)
        picks[:] = []

        # 4. 사람 쪽: 아기가 찾아보는 게 보이면 기다려 줌
        def waits(looking):
            p_ = cw.SimPerson(env.source, random.Random(5), talk_rate=0.0)
            p_.AWAY_RATE = 0.0
            p_.pending = {"intent": "question", "word": w1, "age": 0}
            scr = (cw.Screen("results", w1, [w1], {w1}, source="search") if looking else env._home())
            for n in range(1, p_.PATIENCE + 2):
                ev_ = p_.maybe_talk(scr)
                if ev_ is not None or p_.pending is None:
                    return n
            return None
        quick, patient = waits(False), waits(True)
        results.append(check(f"안 찾아보면 {quick}걸음 만에 그만둠, 찾아보는 게 보이면 {patient}걸음까지 기다림",
                             quick is not None and patient is not None
                             and quick <= cw.SimPerson.QUESTION_PATIENCE + 1 < patient))
        fl.choose = real_choose
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
