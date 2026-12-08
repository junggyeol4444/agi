"""주고받는 동안 여러 번 말하기 시험(2026-12-08 사용자: "니들같은 ai나 한번 말하는거지 얘는 인간 처럼 만드는거니까
그러면 안된다고").

  1. 사람이 물은 걸 아기가 찾아 읽으면(처음 앎) 한 번 더 할 차례가 옴 — 무엇을 할지는 그 말투에서 겪은 대로.
     읽은 것을 말하면 사람이 맞다고 함 → 그 주고받음에서 한 것(찾아보기·말:읽은 것) 모두 좋았던 것으로 배움.
  2. 사람에게 물어서 들은 것도 새로 안 것 → 또 할 차례(들은 것을 말할 수 있음).
  3. 그 걸음에 사람이 또 말해서 이미 반응했으면 같은 걸음에 또 하지 않음. 주고받는 중이 아니면 차례 없음.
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
        baby.set_setting("world", "computer")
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
        picks = []
        real_choose = fl.choose
        fl.choose = lambda frame, allowed=None: picks.pop(0) if picks else real_choose(frame, allowed=allowed)

        # 1. 물음 → 찾아보기 → 처음 읽음 → 또 할 차례 → 읽은 것 말함 → 사람이 맞다고 함
        person.pending = {"intent": "question", "word": w1, "age": 0}
        picks[:] = [ll.SEEK, ll.SAY_READ]
        bb._hear_utterance(f"{w1} 뭐야?", "simulation", env)
        fr = bb.pending_utterance["frame"]
        before = {o: list(fl.values[fr].get(o, ll._PRIOR[o])) for o in (ll.SEEK, ll.SAY_READ)}
        page = read_page(bb, env, cw, w1)
        did = [list(d) for d in bb.pending_utterance.get("did") or []]
        said = person._heard
        ev = person.maybe_talk(env.screen)
        if ev and ev.get("type") == "tone":
            bb._hear_tone(ev.get("text", ""), bool(ev.get("good")))
        after = {o: list(fl.values[fr].get(o, ll._PRIOR[o])) for o in (ll.SEEK, ll.SAY_READ)}
        results.append(check(f"찾아 읽은 뒤 또 말함({did}), 사람 반응 {ev and ev.get('text')}, "
                             f"찾아보기 {before[ll.SEEK]}→{after[ll.SEEK]}, 읽은 것 {before[ll.SAY_READ]}→{after[ll.SAY_READ]}",
                             did == [[fr, ll.SEEK], [fr, ll.SAY_READ]] and said == page["text"]
                             and ev and ev.get("type") == "tone" and ev.get("good")
                             and after[ll.SEEK][0] == before[ll.SEEK][0] + 1
                             and after[ll.SAY_READ][0] == before[ll.SAY_READ][0] + 1
                             and not bb.pending_utterance and not (bb.current_goal or {}).get("word")))

        # 2. 물어서 들은 것도 새로 안 것 → 또 할 차례
        env.screen = env._home()
        person.pending = {"intent": "question", "word": w2, "age": 0}
        picks[:] = [ll.SAY_ASK, ll.SAY_HEARD]
        fl.heard_how["대답"] = [50.0, 1.0]                  # 물어서 들은 말을 말해 좋았던 걸 많이 겪은 아기
        bb._hear_utterance(f"{w2} 뭐야?", "simulation", env)
        text2 = env.source.page(w2)["text"]
        env.screen = cw.Screen("answer", w2, [w2], set(), source="person", text=text2)
        env.last_read = {"title": w2, "kind": "answer", "words": [w2], "text": text2, "source": "person",
                         "first_chunk": True}
        env.last_answer = {"type": "answer", "word": w2, "text": text2, "truth": True, "understood": True,
                           "asked": f"{w2}?", "who": "simulation"}
        env.last_effect, env.last_event, env.last_demo, env.friend_event = "new", None, None, None
        person._heard = None
        bb.lived += 1
        bb._after_computer_step(env, "ask")
        did2 = [d[1] for d in bb.pending_utterance.get("did") or []]
        results.append(check(f"물어서 들은 뒤 또 말함: {did2}, 한 말 {str(person._heard)[:20]}",
                             did2 == [ll.SAY_ASK, ll.SAY_HEARD] and person._heard == text2))
        bb._end_exchange(None, neutral=True)
        person.pending = None

        # 3. 그 걸음에 이미 반응했으면 또 안 함 / 주고받는 중이 아니면 차례 없음
        env.screen = env._home()
        picks[:] = [ll.JUST]
        bb._hear_utterance(f"{w3} 뭐야?", "simulation", env)
        read_page(bb, env, cw, w3, step_on=False)           # 들은 그 걸음에 읽음
        same_step = [d[1] for d in bb.pending_utterance.get("did") or []]
        bb._end_exchange(None, neutral=True)
        person._heard = None
        picks[:] = []
        read_page(bb, env, cw, w4)                           # 아무도 묻지 않았는데 읽음
        results.append(check(f"들은 걸음엔 또 안 함({same_step}), 주고받는 중이 아니면 차례 없음(한 말 {person._heard})",
                             same_step == [ll.JUST] and person._heard is None and not bb.pending_utterance))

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
