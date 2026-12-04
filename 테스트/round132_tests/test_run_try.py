"""해 보니 실행되는 것 시험 — 이름이 같은 글 파일과 프로그램('시계.txt'·'시계.exe') 중, 실행해 봐서 안 되는 건 다시 실행하지
않고 같은 이름의 다른 것을 해 보며, 어떤 끝 이름(.exe·.txt)이 실행되는지를 겪어서 배운다.

  근거: 아이는 이것저것 해 보면서 무엇으로 무엇을 할 수 있는지 배우고(Gibson 1988), 한 번 본 물건의 쓰임을 오래 기억한다
  (Casler·Kelemen 2005). 전에는 사전 세상에 '시계'라는 글 파일이 있어, '시계 켜줘'에 글 파일을 열어 놓고 실행을 되풀이하다
  시간이 다 되는 일이 있었다(실행 부탁 중 '시계'만 해낸 비율이 낮음 — 31/39, '주사위'는 34/35).

  1. 연 파일을 실행해 봤는데 안 되면 그 끝 이름(.txt)은 '안 됨', 되면(결과 화면) '됨'으로 셈. 하던 일의 그 파일은 '실행 안 된 것'.
  2. 실행 안 된 파일을 열어 놓은 화면은 '찾던 걸 연 화면'으로 안 봄(또 실행하지 않음). 계획에서도 실행을 뺌.
  3. 실행해야 하는 부탁이면 찾기 결과에서 실행 안 된 것은 빼고, 실행되던 끝 이름일수록 먼저 마음에 둠.
  4. 엔진: 글 파일을 실행해 보고 안 되자 돌아가 프로그램을 열어 실행 — 결과 화면이 뜸. 저장했다 다시 켜도 그대로.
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
        random.seed(17)
        bb = baby.Baby()
        bb.live(10)
        env = bb._env
        env.person.talk_rate = 0.0
        env.person.pending = None
        if getattr(env, "friend", None) is not None:
            env.friend.VISIT_RATE = 0.0
        files = env.files
        files.tree.setdefault("생활", [])
        if "생활" not in files.tree[""]:
            files.tree[""].append("생활")
        files.tree["생활"].append("시계.txt")                  # 사전에 '시계'라는 말이 있는 세상처럼
        files.files["생활/시계.txt"] = "시간을 나타내는 기계"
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
            env.step(action)
            bb._run_note(env, action)

        env.focus = "시계"
        env.step("search")
        names = [env.screen.resolve(t) for t in env.screen.visible()]
        do("follow", "시계.txt")
        opened = bb._file_name(env.screen.source)
        at_before = bb._at_target_file(env)
        do("run")
        after_run = (env.screen.kind, env.last_effect)
        st = bb._runs()
        results.append(check(f"글 파일을 열고({opened}, 찾던 걸 연 화면 {at_before}) 실행해 봄 → 안 됨{after_run}: "
                             f"끝 이름마다 {st['tails']}, 이번 일에 실행 안 된 것 {bb.current_goal.get('no_run')}",
                             "시계.txt" in names and "시계.exe" in names and opened == "시계.txt" and at_before
                             and after_run[0] == "file" and st["tails"].get(".txt") == [0, 1]
                             and bb.current_goal.get("no_run") == ["시계.txt"]))
        results.append(check(f"실행 안 된 파일을 연 화면은 찾던 걸 연 화면이 아님({bb._at_target_file(env)}), "
                             f"실행 안 된 파일 앞({bb._at_no_run_file(env)})",
                             bb._at_target_file(env) is False and bb._at_no_run_file(env) is True))

        # 엔진: 실행 안 된 파일 앞에서 몇 걸음 — 또 실행하지 않음
        ran_again = 0
        for _ in range(6):
            src = getattr(env.screen, "source", None)
            bb.live_one()
            if bb.last_action == "run" and src == "file:생활/시계.txt":
                ran_again += 1
            if (bb.current_goal or {}).get("word") != "시계":
                break
        results.append(check(f"엔진: 실행 안 된 글 파일 앞에서 또 실행한 수 {ran_again}", ran_again == 0))

        # 3. 찾기 결과에서 고르기
        bb.current_goal = {"word": "시계", "since": bb.lived, "from": "simulation", "frame": fr, "no_run": ["시계.txt"]}
        env.focus = "시계"
        env.step("search")
        picks = []
        for _ in range(40):
            bb._computer_focus(env)
            picks.append(env.focus)
        results.append(check(f"실행해야 하는 부탁: 실행 안 된 것은 빼고 고름 — {dict((p, picks.count(p)) for p in set(picks))}",
                             "시계.txt" not in picks and picks.count("시계.exe") == 40))
        # 겪은 대로(이 말투에서 맞았던 꼬리를 아직 모를 때): 실행되던 끝 이름일수록 먼저
        st["tails"] = {".exe": [3, 0], ".txt": [0, 3]}
        bb._maps()["edges"].pop(bb._node_of(env.screen), None)   # 눌러 보니 어디로 갔는지는 아직 모를 때
        fr2 = "_ 실행해줘"
        fl.learn_target(fr2, "output")
        bb.current_goal = {"word": "시계", "since": bb.lived, "from": "simulation", "frame": fr2}
        picks2 = []
        for _ in range(200):
            bb._computer_focus(env)
            picks2.append(env.focus)
        old = bb._runs_ok
        bb._runs_ok = lambda tail: 0.5                         # 전 방식(실행되는지 겪은 걸 안 씀)
        picks3 = []
        for _ in range(200):
            bb._computer_focus(env)
            picks3.append(env.focus)
        bb._runs_ok = old
        results.append(check(f"실행되던 끝 이름(.exe 3번 됨, .txt 3번 안 됨)일수록 먼저: 프로그램 {picks2.count('시계.exe')}/200 "
                             f"(전 방식 {picks3.count('시계.exe')}/200)",
                             picks2.count("시계.exe") > picks3.count("시계.exe") + 30))

        # 4. 엔진: 돌아가 프로그램을 열어 실행
        bb.current_goal = {"word": "시계", "since": bb.lived, "from": "simulation", "frame": fr, "no_run": ["시계.txt"]}
        env.focus = "시계"
        env.step("search")
        bb._computer_focus(env)
        do("follow")
        at_prog = bb._at_target_file(env)
        do("run")
        st = bb._runs()
        results.append(check(f"엔진: 돌아가 '{bb._file_name(bb._source_before)}'를 열고(찾던 걸 연 화면 {at_prog}) 실행 → "
                             f"{env.screen.kind}, 끝 이름마다 {st['tails']}",
                             at_prog and env.screen.kind == "output" and st["tails"].get(".exe", [0, 0])[0] >= 4))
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
