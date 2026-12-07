"""도움 청하기 시험 — 사람이 시킨 걸 찾다가 어디로 가야 할지 모르겠으면(계획도 안 떠오르고 눈앞에도 머릿속 지도에도
없는데 늘 하던 길로 다시 해 봐도 또 막힘) 부탁한 사람에게 그걸 되물어('시계?') 도와 달라고 한다.

  근거: 아이는 모르는 걸 알 때 곁의 어른에게 도움을 청하고, 그러면 더 잘 해낸다(Goupil·Romand-Monnier·Kouider 2016).
  세상 쪽 사람도 아이가 도와 달라고 하면 돕는다 — 전에는 부탁 중에 아기가 무슨 말이든 하면 '말만 했다'로 부탁을 끝냈다.

  1. 세상: 부탁 중에 그걸 묻는 말투로 되물으면('시계?') 지금 화면에서 할 것 하나를 귀띔하고 부탁은 그대로 기다림.
     묻는 말투가 아니면(그냥 '시계', '몰라') 예전처럼 말만 한 것으로 끝냄.
  2. 세상: 사람의 작은 주사위 씨앗이 파이썬 판과 상관없음(주사위 상태의 숫자들로만 만듦).
  3. 아기: 늘 하던 길이 있으면 먼저 그걸로 다시 해 보고, 그래도 막혔을 때 물음. 부탁한 사람이 곁에 있을 때만, 한 일에
     두 번까지, 물은 뒤 5걸음은 다시 안 물음. 스스로 정한 일은 안 물음.
  4. 엔진: 막혀서 물으면 그 걸음엔 기다리고, 사람이 귀띔하면 하던 일을 돕는 말로 듣고 해 볼 것을 고름. 도와준 수가 셈됨.
  5. 물어도 돕는 말이 없으면 '대답 없음'으로 세고, 그런 일이 쌓이면 덜 물음.
  6. 도와 달라고 한 건 할 일을 말로 대신한 게 아님(찾다가 못 끝낸 것을 가릴 때). 자라는 모습에 '도움 청하기' 칸.
  7. 맴돌기: 이번 일에서 같은 고르는 자리(찾기 결과·폴더)에 또 와 있으면(찾기 → 같은 걸 열기 → 또 찾기) 계획이 있어도
     그 자리에서 묻는다 — 사람은 거기서 어느 것을 누를지 알려 줄 수 있다.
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
        random.seed(29)
        bb = baby.Baby()
        bb.live(10)
        env = bb._env
        person = env.person
        person.talk_rate = 0.0
        person.AWAY_RATE = 0.0
        if getattr(env, "friend", None) is not None:
            env.friend.VISIT_RATE = 0.0
        word = sorted(t for t in env.source.titles() if t != env.screen.title)[0]

        # 1. 세상: 되물으면 귀띔, 아니면 끝
        outs = []
        for said in (f"{word}?", word, "몰라"):
            person.pending = {"intent": "request", "word": word, "age": 0}
            person.seeking = None
            person.hear(said)
            ev = person.maybe_talk(env.screen) or {}
            outs.append((said, ev.get("type"), ev.get("text"), person.pending is not None,
                         (person.pending or {}).get("asked")))
        person.pending = None
        results.append(check(f"세상: 되묻기 → 귀띔하고 부탁은 그대로 {outs[0]}, 그냥 말 → 끝 {outs[1]}, '몰라' → 끝 {outs[2]}",
                             outs[0][1] == "utter" and word in (outs[0][2] or "") and outs[0][3] and outs[0][4] == 1
                             and outs[1][1] == "tone" and not outs[1][3] and outs[2][1] == "tone" and not outs[2][3]))

        # 2. 세상 주사위 씨앗
        r1 = random.Random(77)
        p1 = cw.SimPerson(env.source, r1)
        want = random.Random(hash(random.Random(77).getstate()[1])).random()
        got = p1._seek_rng.random()
        results.append(check(f"세상: 사람의 작은 주사위 씨앗은 상태의 숫자들로만(파이썬 판과 상관없음) {got == want}", got == want))

        # 3. 아기: 언제 묻나
        def goal(**kw):
            g = {"word": word, "since": bb.lived, "from": "simulation", "frame": "_ 찾아줘", "methods": {}, "still": 4}
            g.update(kw)
            return g
        bb._mind()["present"] = True
        bb.ask_help_state = {}
        cases = [bb._may_ask_help(goal(), True), bb._may_ask_help(goal(restarts=1), True), bb._may_ask_help(goal(), False),
                 bb._may_ask_help(goal(restarts=1, asked_help=2), True),
                 bb._may_ask_help(goal(restarts=1, asked_help=1, asked_tick=bb.lived - 2), True),
                 bb._may_ask_help(goal(restarts=1, **{"from": "self"}), True)]
        bb._mind()["present"] = False
        cases.append(bb._may_ask_help(goal(restarts=1), True))
        bb._mind()["present"] = True
        results.append(check(f"아기: 늘 하던 길이 있으면 먼저 다시 해 봄 {cases[0]}, 다시 해 봐도 막힘 {cases[1]}, 그런 길이 없음 "
                             f"{cases[2]}, 두 번 물음 {cases[3]}, 방금 물음 {cases[4]}, 스스로 정한 일 {cases[5]}, 사람이 없음 {cases[6]}",
                             cases == [False, True, True, False, False, False, False]))

        # 4. 엔진: 막혀서 묻고, 귀띔을 듣고 해 볼 것을 고름
        bb._goal_plan = lambda avoid=(): None
        bb._map_route = lambda env_, target: None
        bb._sees_what_it_seeks = lambda env_: False
        bb._chunk_next = lambda env_, g: None
        fr = "_ 찾아줘"
        bb.current_goal = goal(restarts=1, frame=fr, vary=False)
        bb.pending_utterance = {"frame": fr, "word": word, "option": "find", "tick": bb.lived,
                                "text": f"{word} 찾아줘", "source": "simulation"}
        bb._step = None
        bb._practice()["ways"] = {"search": [6, 8], "home": [1, 3]}
        person.pending = {"intent": "request", "word": word, "age": 0}
        person.help = {"request": 0.0}                     # 사람은 스스로는 안 돕는다(물어야 도움)
        bb.live_one()
        st = bb._asks()
        stp = getattr(bb, "_step", None) or {}
        results.append(check(f"엔진: 막혀서 물음 → 그 걸음엔 기다림({bb.last_action}), 사람의 말 '{(env.last_event or {}).get('text')}', "
                             f"하던 일을 돕는 말로 듣고 '{stp.get('word')}' {stp.get('action')} 해 봄, 물은 수 {st['asked']}·도와준 수 {st['helped']}, "
                             f"로그 {[l for l in bb.computer_log if '🙋' in l][-1:]}",
                             bb.last_action == "wait" and (env.last_event or {}).get("type") == "utter"
                             and stp.get("word") == word and st["asked"] == 1 and st["helped"] == 1
                             and (bb.current_goal or {}).get("asked_help") == 1))

        # 5. 대답이 없으면 세고, 쌓이면 덜 물음
        st["pending"] = {"tick": bb.lived - 4, "word": word}
        bb._ask_tick()
        st["helped"], st["unanswered"] = 0, 3
        n = sum(bb._may_ask_help(goal(restarts=1), True) for _ in range(400))
        results.append(check(f"대답이 없으면 셈({bb._asks()['unanswered'] >= 1}), 대답 없던 일이 셋이면 400번 중 {n}번만 물음(처음엔 늘 물음)",
                             60 <= n <= 140))

        # 6. 도와 달라고 한 건 말로 대신한 게 아님 · 자라는 모습
        m, f = bb._language()
        f.values[fr] = {"find": [6.0, 2.0], "answer": [1.0, 1.0], "ignore": [1.0, 2.0]}
        t0 = bb.lived - 20
        pend = {"frame": fr, "word": word, "option": "find", "tick": t0, "text": f"{word} 찾아줘", "source": "simulation"}
        bb._spoke_tick, bb._asked_tick, bb._spoke_before_ask = t0 + 5, t0 + 5, None
        asked_only = bb._find_unfinished(pend, False)
        bb._spoke_tick = t0 + 6
        spoke_too = bb._find_unfinished(pend, False)
        # 7. 맴돌기: 이번 일에서 같은 고르는 자리(찾기 결과)에 두 번째 와 있으면, 계획이 있어도 따르지 않고 묻는다
        st["helped"], st["unanswered"] = 0, 0
        env.focus = word
        env.step("search")                                   # 찾던 이름이 보이는 찾기 결과 화면
        bb._goal_plan = lambda avoid=(): [{"action": "search"}]
        here = bb._node_of(env.screen)
        bb.current_goal = goal(frame=fr, vary=False, still=0, visits={here: 2})
        bb.pending_utterance = {"frame": fr, "word": word, "option": "find", "tick": bb.lived,
                                "text": f"{word} 찾아줘", "source": "simulation"}
        bb._step = None
        person.pending = {"intent": "request", "word": word, "age": 0}
        bb.live_one()
        loop_ask = (bb.last_action, (bb.current_goal or {}).get("asked_help"))
        bb._goal_plan = lambda avoid=(): None
        env.focus = word
        env.step("search")
        bb.current_goal = goal(frame=fr, vary=False, still=0, visits={bb._node_of(env.screen): 1})
        bb._step = None
        person.pending = {"intent": "request", "word": word, "age": 0}
        bb.live_one()
        no_loop = (bb.last_action, (bb.current_goal or {}).get("asked_help"))
        results.append(check(f"맴돌기: 같은 찾기 결과에 두 번째 와 있으면 계획이 있어도 물음 {loop_ask}, 처음이면 안 물음 {no_loop}",
                             loop_ask == ("wait", 1) and not no_loop[1]))
        view = (bb.growth_view() or {}).get("도움 청하기") or {}
        results.append(check(f"도와 달라고만 했으면 못 끝낸 것으로 봄({asked_only}), 다른 말도 했으면 그대로 셈({not spoke_too}), "
                             f"자라는 모습 {view.get('도와 달라고 한 수')}·{view.get('도와준 수')}",
                             asked_only and not spoke_too and (view.get("도와 달라고 한 수") or 0) >= 2))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
