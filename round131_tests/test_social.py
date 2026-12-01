"""사람이 있을 때 더 배우기 시험 (baby._social_boost, _person_here, _with_person).

  근거: 아기는 사람과 함께일 때 더 배운다 — 같은 말소리도 사람이 직접 들려주면 배우고, 녹화·소리로만은 못 배움
  (Kuhl, Tsao & Liu 2003). 사람이 말하거나 가리킨 것을 같이 볼 때 그 이름을 더 잘 배운다(같이 보기).

  1. 혼자 읽으면 그대로(처음 세기).
  2. 방금 사람이 말했으면(다른 것 얘기라도) 더 세게.
  3. 사람이 말한 바로 그것을 보면 더(같이 보기).
  4. 사람이 말한 지 오래됐고 사람 일도 안 하는 중이면 혼자와 같음.
  5. 사람이 부탁한 일을 하며 반응을 기다리는 중이면(사람이 한동안 말이 없어도) 사람과 함께.
  6. 진짜 PC: 사람이 컴퓨터를 만지면(누른 것) 곁에 있는 것, 누른 그것을 보면 같이 본 것.
  7. 저장 후에도 그대로, 성장 보기에 '사람과 함께 배운 것'.
"""
import pathlib
import random
import tempfile
import types


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


def main():
    results = []
    import baby
    import computer_world as cw
    import recall_practice as rp
    S0 = rp.START_STRENGTH
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        baby.set_setting("world", "computer")
        random.seed(3)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.pending = None
        bb.RECALL_PROB = 0.0
        src = env.source
        rc = bb._recall()

        def add(word, text):
            src.entries[word] = {"definition": text, "category": None}
            src.vocab.add(word)
            src._pages[word] = (cw.split_words(text), set())
            src._index.setdefault(word, set()).add(word)

        def read(word):
            env.step("search", query=word)
            bb._after_computer_step(env, "search")
            env.focus = word
            env.step("follow")
            bb._after_computer_step(env, "follow")
            return rc.items.get(word, {}).get("S")

        def quiet(n=30):
            bb.lived += n
            bb.current_goal, bb.pending_utterance, bb._step = {}, {}, None

        for w, t in (("고래", "고래는 바다에 사는 포유류이다."), ("상어", "상어는 바다에 사는 물고기이다."),
                     ("문어", "문어는 다리가 여덟 개인 연체동물이다."), ("해파리", "해파리는 몸이 말랑하다."),
                     ("오징어", "오징어는 다리가 열 개이다."), ("거북", "거북은 등딱지가 단단하다."),
                     ("가오리", "가오리는 몸이 납작한 물고기이다.")):
            add(w, t)

        quiet()
        s_alone = read("고래")
        results.append(check("혼자 읽으면 그대로", s_alone == S0))

        quiet()
        bb._hear_utterance("상어 좋다", "simulation", env)       # 사람이 상어 얘기를 했다
        s_with = read("문어")                                    # 그때 문어를 읽음
        s_joint = read("상어")                                   # 사람이 말한 그것을 읽음
        results.append(check("방금 사람이 말했으면 더 세게(다른 것이라도)", s_with == S0 * (1 + bb.SOCIAL_GAIN)))
        results.append(check("사람이 말한 바로 그것을 보면 더(같이 보기)",
                             s_joint == S0 * (1 + bb.SOCIAL_GAIN + bb.JOINT_GAIN) and s_joint > s_with))

        quiet()
        s_late = read("해파리")
        results.append(check("사람이 말한 지 오래됐고 사람 일도 안 하면 혼자와 같음", s_late == S0))

        quiet()
        m, f = bb._language()
        frame = f.frame_of(m.segments("오징어 찾아줘"), "오징어")
        bb.current_goal = {"word": "오징어", "since": bb.lived, "from": "simulation", "frame": frame}
        bb.pending_utterance = {"frame": frame, "word": "오징어", "option": "find", "tick": bb.lived,
                                "text": "오징어 찾아줘", "source": "simulation"}
        bb._person_here(bb.lived, ["오징어"])                    # 사람이 오징어를 찾아 달라고 했다
        bb.lived += bb.SOCIAL_WINDOW + 10                       # 사람은 기다리며 한동안 말이 없다
        s_task = read("오징어")
        results.append(check("사람이 부탁한 일을 하며 기다리는 중이면 사람과 함께(그것이면 같이 보기)",
                             s_task == S0 * (1 + bb.SOCIAL_GAIN + bb.JOINT_GAIN)))

        quiet()
        fake = types.SimpleNamespace(person_steps=[{"do": "click", "as": "follow", "word": "가오리", "app": "탐색기"}])
        bb._see_person(fake, bb.lived)                           # 진짜 PC에서 사람이 '가오리'를 눌렀다
        s_pc_joint = read("가오리")
        s_pc_with = read("거북")
        results.append(check("진짜 PC: 사람이 누른 그것을 보면 같이 본 것, 다른 것도 사람과 함께",
                             s_pc_joint == S0 * (1 + bb.SOCIAL_GAIN + bb.JOINT_GAIN)
                             and s_pc_with == S0 * (1 + bb.SOCIAL_GAIN)))

        view = bb._social_view()
        bb.save()
        bb._close_long_memory()
        c2 = baby.Baby()
        c2.load_recovering()
        gv = c2.growth_view()
        results.append(check("저장 후에도 그대로, 성장 보기에 '사람과 함께 배운 것'(혼자 2·함께 2·같이 봄 3)",
                             c2.social_state == bb.social_state and "사람과 함께 배운 것" in str(gv)
                             and (view["혼자 익힘"], view["사람과 함께 익힘"], view["사람이 말한 그것을 같이 보며 익힘"]) == (2, 2, 3)))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
