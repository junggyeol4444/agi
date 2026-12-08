"""머릿속 지도로 길 찾기 시험 (baby._map_note, _map_route).

  근거: 사람(과 쥐)은 다녀 본 곳의 '머릿속 지도'를 만들고, 늘 다니던 길이 막히면 그 지도로 다른 길을 찾아간다
  (Tolman 1948). 아이도 무엇을 어디서 봤는지 기억해 두었다가 찾아간다.

  1. 다니며 적기: 처음 화면 → 내파일 → 폴더 → 파일을 누르고 가면 '거기서 이걸 누르면 여기로' 길이 적힘.
  2. 매번 있던 것과 가끔 있던 것: 처음 화면의 '내파일'은 올 때마다 보고(1.0), 처음 화면의 다른 글은 가끔.
  3. 찾는 게 안 보이면 지도에서 길을 찾아 첫걸음: 다른 페이지에 있으면 처음 화면으로, 거기서 내파일 → 폴더 → 파일.
  4. 엔진: 찾기가 막힌 세상(결과 없음)에서 그 파일을 찾는 일을 하면, 가는 길(계획)이 안 떠오르자 지도로 찾아감.
  5. 저장 후에도 그대로, 성장 보기에 '머릿속 지도'.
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
        random.seed(21)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.pending = None
        bb.current_goal, bb.pending_utterance = {}, {}

        def act(action, focus=None):
            bb._node_before = bb._node_of(env.screen)
            bb._names_before = [n for n in (env.screen.resolve(t) for t in env.screen.visible()) if n]
            if focus:
                env.focus = focus
            env.step(action)
            bb._after_computer_step(env, action)

        def names():
            return [env.screen.resolve(t) for t in env.screen.visible()]

        def open_name(name):
            for _ in range(12):
                if name in names():
                    act("follow", name)
                    return True
                act("read")
            return False

        fpath = sorted(p for p in env.files.files if "/" in p)[0]
        folder, fname = fpath.split("/")[0], fpath.split("/")[-1]
        stem = fname.rsplit(".", 1)[0]
        act("home")
        ok_walk = open_name(cw.FILES_LINK) and open_name(folder) and open_name(fname)
        mp = bb._maps()
        e = mp["edges"]
        results.append(check("다니며 적기: 처음 화면 → 내파일 → 폴더 → 파일 길이 적힘",
                             ok_walk and e.get("home:", {}).get(cw.FILES_LINK) == f"folder:{cw.FILES_LINK}"
                             and e.get(f"folder:{cw.FILES_LINK}", {}).get(folder) == f"folder:{folder}"
                             and e.get(f"folder:{folder}", {}).get(fname) == f"file:{stem}"))

        for _ in range(6):
            act("home")
        home_seen = mp["seen"].get("home:", {})
        v = mp["visits"]["home:"]
        others = [n for n in home_seen if n != cw.FILES_LINK]
        results.append(check("처음 화면의 '내파일'은 올 때마다 보고, 다른 글은 가끔",
                             home_seen.get(cw.FILES_LINK, [0])[0] == v
                             and others and min(home_seen[n][0] for n in others) < v))

        page = next(n for n in names() if n and n != cw.FILES_LINK and n != stem)
        act("follow", page)                                     # 아무 페이지에 가 있음
        firsts, path = [], []
        for _ in range(25):
            if env.screen.kind == "file" and env.screen.title == stem:
                break
            a = bb._map_route(env, stem)
            if a is None:
                break
            firsts.append(a)
            path.append(env.focus if a == "follow" else a)
            act(a)
        follows = [p for p in path if p not in ("home", "read")]
        results.append(check("안 보이면 지도로: 처음 화면 → 내파일 → 폴더 → 파일 차례로 감",
                             firsts[:1] == ["home"] and env.screen.kind == "file" and env.screen.title == stem
                             and follows == [cw.FILES_LINK, folder, fname]))

        # 엔진: 찾기가 막힌 세상
        env.source.search = lambda target: []
        env.files.find = lambda query, limit=3: []
        act("home")
        act("follow", next(n for n in names() if n and n != cw.FILES_LINK and n != stem))
        baby.SELF_GOAL_PROB = 0.0
        baby.REVISIT_PROB = 0.0
        bb.HYPO_TEST_PROB = 0.0
        bb.IMITATE_PROB = 0.0
        routes0 = mp.get("routes", 0)
        used = []                                   # 이 일을 하는 동안 한 행동(찾기를 썼나 보려고)
        _step = env.step
        env.step = lambda action, *a, **k: (used.append(action), _step(action, *a, **k))[1]
        bb.current_goal = {"word": stem, "since": bb.lived, "from": "self", "methods": {}}
        done = None
        for _ in range(80):
            bb.live_one()
            last = bb.goal_history[-1] if bb.goal_history else {}
            if last.get("word") == stem and last.get("done") == bb.lived:
                done = last
                break
        del env.step
        results.append(check("엔진: 찾기가 막힌 세상에서 가는 길이 안 떠오르자 지도로 찾아감(찾기 안 쓰고)",
                             done is not None and done.get("found") and bb._maps().get("routes", 0) > routes0
                             and "search" not in used))

        bb.save()
        bb._close_long_memory()
        c2 = baby.Baby()
        c2.load_recovering()
        gv = c2.growth_view()
        results.append(check("엔진: 저장 후에도 그대로, 성장 보기에 '머릿속 지도'",
                             c2.map_state == bb.map_state and "머릿속 지도" in str(gv)))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
