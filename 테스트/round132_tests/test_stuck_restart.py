"""막히면 늘 하던 길로 다시 시작하기 시험 — 사람이 시킨 걸 찾는데 계획도 안 떠오르고 눈앞에도 머릿속 지도에도 없는 채로
몇 걸음째 화면이 하나도 안 바뀌면, 늘 해내던 길(대개 찾기)로 다시 시작한다.

  근거: 사람도 따져 볼 수 없을 땐 손에 익은 대로 한다(계획과 습관 — Daw·Niv·Dayan 2005). 전에는 대답 화면에 머문 채
  읽기·실행·기다리기만 23걸음 하다가 시간이 다 됐다(사전 세상 따라가 보기).

  1. 몇 걸음째(4) 아무것도 안 바뀌었으면 늘 하던 길(찾기)로 — 찾을 것을 마음에 두고 찾음.
  2. 아직 덜 막혔거나(3걸음), 늘 하던 길이 없거나, 이번엔 그 길을 안 쓰기로 했으면 그렇게 하지 않음.
  3. 한 걸음마다 화면이 안 바뀐 걸음을 이어서 세고, 바뀌면 다시 0. 여러 길 연습 보기에 다시 시작한 수가 나옴.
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
        random.seed(23)
        bb = baby.Baby()
        bb.live(10)
        env = bb._env
        env.person.talk_rate = 0.0
        env.person.pending = None
        if getattr(env, "friend", None) is not None:
            env.friend.VISIT_RATE = 0.0
        bb._goal_plan = lambda avoid=(): None
        bb._map_route = lambda env_, target: None
        bb._sees_what_it_seeks = lambda env_: False
        bb._chunk_next = lambda env_, g: None
        word = sorted(env.source.titles())[0]
        fr = "_ 찾아줘"

        def setup(still, ways=None, avoid=None):
            bb.current_goal = {"word": word, "since": bb.lived, "from": "simulation", "frame": fr, "methods": {},
                               "still": still}
            if avoid:
                bb.current_goal["vary"], bb.current_goal["avoid"] = True, list(avoid)
            else:
                bb.current_goal["vary"] = False
            bb.pending_utterance = {"frame": fr, "word": word, "option": "find", "tick": bb.lived,
                                    "text": f"{word} 찾아줘", "source": "simulation"}
            bb._step = None
            bb._practice()["ways"] = dict(ways if ways is not None else {"search": [6, 8], "home": [1, 3]})
            env.focus = None

        setup(4)
        before = bb._practice().get("restarts", 0)
        bb.live_one()
        a1, s1 = bb.last_action, (env.screen.kind, env.screen.title)
        results.append(check(f"4걸음째 그대로 → 늘 하던 길로 다시: {a1} → {s1}, 다시 시작한 수 "
                             f"{bb._practice().get('restarts', 0) - before}, 로그 "
                             f"{[l for l in bb.computer_log if '다시 시작' in l][-1:]}",
                             a1 == "search" and s1 == ("results", word)
                             and bb._practice().get("restarts", 0) == before + 1))
        picks = []
        for still, ways, avoid in ((3, None, None), (4, {}, None), (4, None, ["search"])):
            forced = 0
            for _ in range(20):
                setup(still, ways, avoid)
                r0 = bb._practice().get("restarts", 0)
                bb.live_one()
                forced += bb._practice().get("restarts", 0) - r0
            picks.append(forced)
        results.append(check(f"덜 막혔을 때(3걸음) {picks[0]}번, 늘 하던 길이 없을 때 {picks[1]}번, 이번엔 찾기를 안 쓰기로 했을 때 "
                             f"{picks[2]}번 — 다시 시작 안 함", picks == [0, 0, 0]))

        # 3. 엔진: 화면이 안 바뀐 걸음을 이어서 셈
        setup(0)
        env.screen.cursor = max(0, len(env.screen.words))      # 끝까지 내려 봄: 더 읽어도 안 바뀜
        counts = []
        for act in ("wait", "wait", "home", "wait"):
            bb._source_before = getattr(env.screen, "source", None)
            bb._node_before = bb._node_of(env.screen)
            env.step(act)
            bb._after_computer_step(env, act)
            counts.append((bb.current_goal or {}).get("still"))
        results.append(check(f"화면이 안 바뀐 걸음 이어서 셈(기다림·기다림·처음 화면·기다림): {counts}",
                             counts[0] == 1 and counts[1] == 2 and counts[3] in (0, 1)))
        view = bb._practice_view()
        results.append(check(f"여러 길 연습 보기: 다시 시작한 수 {view.get('막혀서 늘 하던 길로 다시 시작한 수')}",
                             (view.get("막혀서 늘 하던 길로 다시 시작한 수") or 0) >= 1))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
