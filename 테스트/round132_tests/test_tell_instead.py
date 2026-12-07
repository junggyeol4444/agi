"""보여 줬는데 반응이 없으면 말로 알려 주기 시험 — 사람이 한 말을 '찾아 달라'로 알아듣고 찾아서 보여 줬는데, 그 사람이
곁에 있으면서 반응이 없으면 그 말투에 겪은 대로 다시 골라 보고, 말하기로 하면 그것에 대해 아는 걸 말로 알려 준다.

  근거: 아이는 보여 준 게 통하지 않으면 다른 신호로 바꿔 다시 알린다(Golinkoff 1986, Grosse·Behne·Carpenter·Tomasello 2010).
  전에는(390e91a, 네 판 따라가 보기) 세상 쪽 사람이 '사자가 뭐야?' 하고 물었을 때 찾으러 간 21번 중 11번은 그 글을 찾아
  열어 놓고도 아무 말 없이 기다리다 '아니야'를 들었다.

  1. 읽은 걸 찾아 보여 줬는데 조용하고, 그 말투에 말로 대답하는 게 맞았던 적이 많으면: 읽은 걸 말로 알려 줌(한 번), 사람이
     기다리던 말에 대한 내 행동은 '말로 대답'으로 바뀜, 그 사람이 들음.
  2. 세상 쪽 사람이 그 말을 듣고 반응함 → 아기가 그 반응을 들으면 그 말투에 말로 대답한 게 맞았다고 배우고(다음엔 바로
     대답), 하던 일(찾기)도 끝.
  3. 그 말투가 찾아 달라는 말로 겪어 온 것이면(찾기가 맞았던 말투) 말하지 않고 예전처럼 다른 걸 보여 줘 봄.
  4. 읽은 적도 들은 적도 없는 것이면 말할 게 없어서 안 말함. 한 일에서 한 번만 말함.
  5. 그런 말(비슷한 말투 포함)에 말로 대답해서 통한 적이 없으면 안 말함(파일을 보여 달라는 말·그냥 한 말 — 먼저 해 본
     판은 파일 부탁에 같은 이름의 글을 보여 주고 말로 알려 줘서 부탁이 끝나 버렸다).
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
        random.seed(83)
        bb = baby.Baby()
        bb.live(20)
        env = bb._env
        person = env.person
        person.talk_rate = 0.0
        person.AWAY_RATE = 0.0
        if getattr(env, "friend", None) is not None:
            env.friend.VISIT_RATE = 0.0
        m, fl = bb._language()
        bb._mind()["present"] = True
        bb._people_row("simulation")["react"] = [0, 1, 0]          # 맞는 걸 보여 주면 곧 반응하는 사람(기다림 3걸음)
        titles = sorted(t for t in env.source.titles() if (env.source.page(t) or {}).get("text"))
        qf = "_ ~가 뭐 ~야"
        for o, v in (("answer", [6.0, 1.0]), ("find", [1.0, 3.0])):
            fl.values[qf][o] = list(v)                              # 이 말투엔 말로 대답하는 게 맞았던 적이 많음
        fl.last.pop(qf, None)

        def read(word):
            page = env.source.page(word)
            bb.read_pages[word] = {"text": page["text"], "times": 1, "first_tick": bb.lived, "last_tick": bb.lived}

        def start(word, frame=qf, intent="question"):
            bb.current_goal = {"word": word, "since": bb.lived, "from": "simulation", "frame": frame}
            bb.pending_utterance = {"frame": frame, "word": word, "option": "find", "tick": bb.lived,
                                    "text": f"{word}가 뭐야?", "source": "simulation"}
            person.pending = {"intent": intent, "word": word, "age": 0}
            person.seeking = None

        def show(word):
            env.screen = cw.Screen("page", word, ["뜻", "풀이"], source=f"page:{word}")

        def quiet_steps(n):
            said = []
            for _ in range(n):
                bb.lived += 1
                env.last_said = None
                bb._quiet_check(env, None, bb.lived)
                if env.last_said:
                    said.append(env.last_said)
            return said

        # 1. 읽은 걸 보여 줬는데 조용함 → 말로 알려 줌
        w1 = titles[0]
        read(w1)
        start(w1)
        show(w1)
        said = quiet_steps(5)
        g = bb.current_goal
        pend = bb.pending_utterance
        results.append(check(f"읽은 '{w1}'을 보여 줬는데 조용 → 말로 알려 줌 {said}, 내 행동 '{pend.get('option')}', 한 번만",
                             len(said) == 1 and pend.get("option") == "answer" and g.get("told") is not None
                             and person._heard == said[0]))

        # 2. 사람이 그 말에 반응 → 말로 대답한 게 맞았다고 배우고 하던 일도 끝
        before = list(fl.values[qf]["answer"])
        ev = person.maybe_talk(env.screen) or {}
        if ev.get("type") == "tone":
            bb._hear_tone(ev.get("text", ""), bool(ev.get("good")))
        after = list(fl.values[qf]["answer"])
        last_goal = bb.goal_history[-1] if bb.goal_history else {}
        results.append(check(f"사람 반응 {ev.get('type')}/{ev.get('good')}({ev.get('text')}) → 말로 대답 맞음 {before} → {after}, "
                             f"다음엔 바로 대답 {fl.last.get(qf)}, 하던 일 끝 ({last_goal.get('word')}, {last_goal.get('how')})",
                             ev.get("type") == "tone" and ev.get("good") and after[0] == before[0] + 1
                             and fl.last.get(qf) == ["answer", True] and fl.choose(qf) == "answer"
                             and not bb.current_goal and last_goal.get("word") == w1
                             and last_goal.get("how") == "사람 반응"))

        # 3. 찾아 달라는 말로 겪어 온 말투면 말하지 않고 다른 걸 보여 줘 봄
        rf = "_ 찾아 ~줘"
        fl.update(rf, "find", True, bb.lived)                      # 이 말투엔 찾아 보여 준 게 맞았다(이긴 건 또 함)
        w2 = titles[1]
        read(w2)
        start(w2, frame=rf, intent="request")
        bb.pending_utterance["text"] = f"{w2} 찾아줘"
        show(w2)
        said2 = quiet_steps(5)
        out2 = list((bb.current_goal.get("quiet") or {}).get("out") or [])
        results.append(check(f"찾아 달라는 말투면 말하지 않고 그 화면을 빼고 다른 걸 봄: 말한 것 {said2}, 뺀 것 {out2}, "
                             f"내 행동 '{bb.pending_utterance.get('option')}'",
                             not said2 and out2 == ["page"] and bb.pending_utterance.get("option") == "find"))

        # 4. 읽은 적도 들은 적도 없으면 말할 게 없음
        w3 = next(t for t in titles[2:] if t not in bb.read_pages and not bb.heard_answers.get(t))
        start(w3)
        show(w3)
        said3 = quiet_steps(5)
        out3 = list((bb.current_goal.get("quiet") or {}).get("out") or [])
        results.append(check(f"모르는 것('{w3}')은 말할 게 없어 안 말하고 다른 걸 봄: 말한 것 {said3}, 뺀 것 {out3}",
                             not said3 and out3 == ["page"]))
        # 5. 말로 대답해서 통한 적이 없는 말투면 안 말함
        ff = "_ 파일 좀 보여 ~줘"
        fl.values.pop(ff, None)
        fl.last.pop(ff, None)
        b_ = fl._backoff(ff)
        if b_ is not None:
            fl.values.pop(b_, None)
        w5 = titles[4]
        read(w5)
        start(w5, frame=ff, intent="file_request")
        bb.pending_utterance["text"] = f"{w5} 파일 좀 보여줘"
        show(w5)
        said5 = quiet_steps(5)
        out5 = list((bb.current_goal.get("quiet") or {}).get("out") or [])
        results.append(check(f"말로 대답해서 통한 적이 없는 말투('{ff}', 대답 {fl.evidence(ff, 'answer')})면 안 말하고 "
                             f"다른 걸 봄: 말한 것 {said5}, 뺀 것 {out5}",
                             not said5 and out5 == ["page"] and bb.pending_utterance.get("option") == "find"))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
