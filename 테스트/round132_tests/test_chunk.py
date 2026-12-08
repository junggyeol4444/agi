"""몸에 밴 동작(덩어리) 시험 (baby._chunk_end, _chunk_start, _chunk_next).

  근거: 여러 동작으로 된 순서를 되풀이해 익히면 그 동작들이 한 덩어리(하나의 단위)로 묶여 생각 없이 나온다
  (Graybiel — 습관·덩어리 만들기).

  1. 같은 상황(시작 화면·목표 종류)에서 같은 순서(찾기 → 누르기)로 목표를 5번 해내면 한 덩어리(4번까진 아님).
  2. 못 이룬 목표, 기다리기·같은 동작만·화면이 안 바뀐 동작이 낀 순서는 덩어리가 안 됨.
  3. 그 상황에서 첫 동작(찾기)을 하면 다음 동작(누르기)이 생각 없이 이어짐. 늘 되던 화면이 아니거나 누를 것이
     안 보이면 멈춤(안 된 것으로 셈).
  4. 사람이 말을 걸면 멈춤(셈 안 함). 다른 화면에선 시작 안 함. 덩어리로 해서 자꾸 안 됐으면 지금은 안 씀.
  5. 엔진: 처음 화면에서 찾기를 하면 다음 걸음에 덩어리로 눌러서 목표를 이룸.
  6. 저장 후에도 그대로, 성장 보기에 '몸에 밴 동작'.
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
        random.seed(12)
        bb = baby.Baby()
        bb.live(5)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.pending = None
        bb.chunk_state = {}

        def E(a, kb, ka, ch=True):
            return [a, kb, ka, ch]

        def finish(acts, found=True, word="고래"):
            g = {"word": word, "from": "self", "since": bb.lived, "acts": [list(x) for x in acts]}
            bb._chunk_end(g, found)

        walk = [E("home", "page", "home"), E("search", "home", "results"), E("follow", "results", "page")]
        for _ in range(4):
            finish(walk)
        four = dict(bb._chunks()["chunks"])
        finish(walk)
        ch = bb._chunks()["chunks"]
        GK = "page,file,output"
        k2, k3 = f"home|{GK}|search>follow", f"page|{GK}|home>search>follow"
        results.append(check("같은 상황·같은 순서로 5번 해내면 덩어리(4번까진 아님), 세 동작 순서도",
                             four == {} and k2 in ch and k3 in ch and ch[k2]["after"] == ["results", "page"]
                             and any("몸에 뱀" in line for line in bb.computer_log[-3:])))

        for _ in range(6):
            finish([E("read", "page", "page"), E("back", "page", "home")], found=False)
            finish([E("wait", "home", "home"), E("search", "home", "results")])
            finish([E("read", "page", "page"), E("read", "page", "page")])
            finish([E("ask", "page", "answer", False), E("search", "answer", "results")])
        names = {"|".join(k.split("|")[::2]) for k in bb._chunks()["chunks"]}
        results.append(check("못 이룬 목표·기다리기·같은 동작만·화면이 안 바뀐 동작이 낀 순서는 덩어리 안 됨",
                             names == {"home|search>follow", "page|home>search>follow"}))

        word = sorted(env.source.titles())[0]
        g = {"word": word, "from": "self", "since": bb.lived}
        bb.current_goal = g
        env.screen = env._home()
        bb._chunk_run = None
        bb._chunk_start(g, "search")
        started = dict(bb._chunk_run or {})
        env.step("search", query=word)
        bb._computer_focus(env)
        nxt = bb._chunk_next(env, g)
        runs = bb._chunks()["chunks"][k2]["runs"]
        before = list(runs)
        bb._chunk_run = None
        env.screen = env._home()
        bb._chunk_start(g, "search")
        env.screen = cw.Screen("results", word, ["다른것"], {"다른것"}, source="search")
        bb._computer_focus(env)
        hidden = bb._chunk_next(env, g)
        after_hidden = list(runs)
        env.screen = env._home()
        bb._chunk_start(g, "search")
        env.screen = cw.Screen("error", word, [word], set(), source="search")
        wrong = bb._chunk_next(env, g)
        results.append(check("그 상황에서 첫 동작을 하면 다음 동작이 이어짐, 찾는 게 안 보이거나 늘 되던 화면이 아니면 멈추고 안 된 것으로 셈",
                             started.get("acts", [None])[0] == "search" and nxt == "follow"
                             and hidden is None and after_hidden == [before[0], before[1] + 1]
                             and wrong is None and list(runs) == [before[0], before[1] + 2]))

        env.screen = env._home()
        bb._chunk_start(g, "search")
        runs_before = list(runs)
        env.last_event = {"type": "utter", "text": "고래 봤어"}
        bb._after_computer_step(env, "wait")
        interrupted = bb._chunk_run is None and list(runs) == runs_before
        env.last_event = None
        bb._body_next, bb.pending_utterance = None, {}     # 그 말에 한 반응·주고받음은 여기서 끝(아래 확인과 섞이지 않게)
        page_screen = env.screen
        env.screen = cw.Screen("page", "다른곳", ["다른곳"], set(), source="x")
        bb._chunk_start(g, "search")
        other_place = getattr(bb, "_chunk_run", None) is None       # 덩어리가 시작되던 화면이 아님
        env.screen = env._home()
        saved = list(runs)
        runs[:] = [1, 5]
        bb._chunk_start(g, "search")
        unused = getattr(bb, "_chunk_run", None) is None or bb._chunk_run["key"] != k2
        bb._chunk_run = None
        runs[:] = saved
        results.append(check("사람이 말을 걸면 멈춤(셈 안 함), 다른 화면에선 시작 안 함, 자꾸 안 된 덩어리는 안 씀",
                             interrupted and other_place and unused))

        # 엔진: 처음 화면에서 찾기 → (다음 걸음 덩어리로) 누르기 → 목표 이룸
        baby.SELF_GOAL_PROB = 0.0
        bb.HYPO_TEST_PROB = 0.0
        bb.IMITATE_PROB = 0.0
        env.screen = env._home()
        bb.current_goal = {"word": word, "from": "self", "since": bb.lived, "methods": {}}
        bb._chunk_run = None
        bb._chunk_start(bb.current_goal, "search")
        key = bb._chunk_run["key"]
        bb._node_before = bb._node_of(env.screen)
        bb._names_before = []
        env.focus = word
        env.step("search", query=word)
        bb.lived += 1
        bb._after_computer_step(env, "search")
        r0 = list(bb._chunks()["chunks"][key]["runs"])
        bb.live_one()
        last = bb.goal_history[-1] if bb.goal_history else {}
        results.append(check("엔진: 처음 화면에서 찾기 다음 걸음에 덩어리로 눌러서 목표를 이룸",
                             last.get("word") == word and last.get("found")
                             and bb._chunks()["chunks"][key]["runs"] == [r0[0] + 1, r0[1] + 1]))

        bb.save()
        bb._close_long_memory()
        c2 = baby.Baby()
        c2.load_recovering()
        gv = c2.growth_view()
        results.append(check("저장 후에도 그대로, 성장 보기에 '몸에 밴 동작'",
                             c2.chunk_state == bb.chunk_state and "몸에 밴 동작" in str(gv)))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
