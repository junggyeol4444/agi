"""해 보니 실행되는 것 시험 — 이름이 같은 글 파일과 프로그램('시계.txt'·'시계.exe') 중, 두 번 눌러 봐서 안 켜지는 건 다시 하지
않고 같은 이름의 다른 것을 해 보며, 어떤 끝 이름(.exe·.txt)이 켜지는지를 겪어서 배운다.

  근거: 아이는 이것저것 해 보면서 무엇으로 무엇을 할 수 있는지 배우고(Gibson 1988), 한 번 본 물건의 쓰임을 오래 기억한다
  (Casler·Kelemen 2005). 전에는 사전 세상에 '시계'라는 글 파일이 있어, '시계 켜줘'에 글 파일을 열어 놓고 실행을 되풀이하다
  시간이 다 되는 일이 있었다. 집이 윈도우처럼 바뀐 뒤(2026-12-09): 아이콘을 두 번 누르면 프로그램은 켜지고 글은 메모장으로 열린다.

  1. 폴더에서 '시계.txt'를 두 번 눌러 봤는데 켜지지 않고 메모장이 열리면 그 끝 이름(.txt)은 '안 됨', 하던 일의 그 파일은
     '실행 안 된 것'. 그 메모장 앞에서는 실행하는 계획을 안 세움.
  2. 실행해야 하는 부탁이면 폴더에서 실행 안 된 것은 빼고, 켜지던 끝 이름일수록 먼저 마음에 둠.
  3. 엔진: 돌아가 '시계.exe'를 두 번 누르면 켜짐(결과 화면) — '됨'으로 셈. 저장했다 다시 켜도 그대로.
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
        random.seed(17)
        bb = baby.Baby()
        bb.live(10)
        env = bb._env
        env.person.talk_rate = 0.0
        env.person.pending = None
        if getattr(env, "friend", None) is not None:
            env.friend.VISIT_RATE = 0.0
        files = env.files
        _progs = files.tree["프로그램"]
        _progs.insert(_progs.index("시계.exe") + 1, "시계.txt")   # 프로그램 바로 옆(한 화면에 함께 보이게 — 사전.exe가 늘어 끝에 두면 안 보임)               # 같은 이름의 글 파일이 프로그램 옆에 있는 PC
        files.files["프로그램/시계.txt"] = "시간을 나타내는 기계"
        m, fl = bb._language()
        fr = "_ 켜줘"
        fl.learn_target(fr, "output")                          # 이 말투엔 실행 결과를 보여 줘야 한다는 걸 앎
        bb.current_goal = {"word": "시계", "since": bb.lived, "from": "simulation", "frame": fr}
        bb.pending_utterance = {"frame": fr, "word": "시계", "option": "find", "tick": bb.lived,
                                "text": "시계 켜줘", "source": "simulation"}

        def do(action, focus=None):
            if focus is not None:
                env.focus = focus
            bb._source_before = getattr(env.screen, "source", None)
            bb._node_before = bb._node_of(env.screen)
            bb._pressed_before = env.focus
            env.step(action)
            bb._run_note(env, action)

        env.screen = env._open_folder("프로그램")
        names = [env.screen.resolve(t) for t in env.screen.visible()]
        do("run", "시계.txt")
        after_run = (env.screen.kind, bb._file_name(env.screen.source))
        st = bb._runs()
        results.append(check(f"폴더에서 '시계.txt'를 두 번 누름 → {after_run}: 끝 이름마다 {st['tails']}, "
                             f"이번 일에 실행 안 된 것 {bb.current_goal.get('no_run')}, 그 메모장 앞({bb._at_no_run_file(env)})",
                             "시계.txt" in names and "시계.exe" in names and after_run == ("file", "시계.txt")
                             and st["tails"].get(".txt") == [0, 1] and bb.current_goal.get("no_run") == ["시계.txt"]
                             and bb._at_no_run_file(env) is True))

        # 2. 폴더에서 고르기
        env.screen = env._open_folder("프로그램")
        picks = []
        for _ in range(40):
            bb._computer_focus(env)
            picks.append(env.focus)
        results.append(check(f"실행해야 하는 부탁: 실행 안 된 것은 빼고 고름 — {dict((p, picks.count(p)) for p in set(picks))}",
                             "시계.txt" not in picks and picks.count("시계.exe") == 40))
        # 겪은 대로(이 말투에서 맞았던 꼬리를 아직 모를 때): 켜지던 끝 이름일수록 먼저
        st["tails"] = {".exe": [3, 0], ".txt": [0, 3]}
        bb._maps()["edges"].pop(bb._node_of(env.screen), None)   # 눌러 보니 어디로 갔는지는 아직 모를 때
        fr2 = "_ 실행해줘"
        fl.learn_target(fr2, "output")
        bb.current_goal = {"word": "시계", "since": bb.lived, "from": "simulation", "frame": fr2}
        picks2 = []
        for _ in range(200):
            bb._computer_focus(env)
            picks2.append(env.focus)
        # 겪은 게 거꾸로면(.txt가 켜지고 .exe가 안 켜졌으면) 글 파일 쪽 — 겪은 대로 고른다는 것(운으로 뽑지 않아 늘 같음, 진행기록 136.
        # 전에는 켜지는지 겪은 걸 안 쓰는 전 방식이 반쯤만 프로그램을 고르는 것과 견줬다)
        st["tails"] = {".exe": [0, 3], ".txt": [3, 0]}
        picks3 = []
        for _ in range(200):
            bb._computer_focus(env)
            picks3.append(env.focus)
        st["tails"] = {".exe": [3, 0], ".txt": [0, 3]}
        results.append(check(f"켜지던 끝 이름일수록 먼저: .exe 3번 됨·.txt 3번 안 됨이면 프로그램 {picks2.count('시계.exe')}/200, "
                             f"거꾸로 겪었으면 글 {picks3.count('시계.txt')}/200",
                             picks2.count("시계.exe") == 200 and picks3.count("시계.txt") == 200))

        # 3. 엔진: 프로그램을 두 번 눌러 켬
        bb.current_goal = {"word": "시계", "since": bb.lived, "from": "simulation", "frame": fr, "no_run": ["시계.txt"]}
        env.screen = env._open_folder("프로그램")
        bb._computer_focus(env)
        do("run")
        st = bb._runs()
        results.append(check(f"엔진: '{bb._pressed_before}'를 두 번 누름 → {env.screen.kind}, 끝 이름마다 {st['tails']}",
                             bb._pressed_before == "시계.exe" and env.screen.kind == "output"
                             and st["tails"].get(".exe", [0, 0])[0] >= 4))
        gv = bb.growth_view().get("해 보니 실행되는 것") or {}
        bb.save()
        bb._close_long_memory()
        b2 = baby.Baby()
        b2.load_recovering()
        results.append(check(f"성장 보기에 나옴 {gv.get('끝 이름마다 [실행됨, 안 됨]')}, 저장했다 다시 켜도 그대로 {b2._runs()['tails']}",
                             gv.get("끝 이름마다 [실행됨, 안 됨]", {}).get(".exe") and b2._runs()["tails"] == st["tails"]))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
