"""프로그램 실행 부탁 해내기 — 막히던 곳을 고친 것 시험(시뮬 세상, 임시 기억, 인터넷 없음).

  2. 그 말로 시작하는 게 하나뿐('시계.exe')이면 그걸 마음에 둔다.
  3. 찾기 결과 화면 제목이 찾는 말이어도 '이미 열었다'로 착각하지 않고 손을 뻗는다.
  4. 찾는 걸 물어봐도 두 번 넘게 소용없으면 더 묻지 않고 직접 찾는다.
  5. 실행 결과를 보여 줘야 하는 부탁이면, 열어 놓은 프로그램을 실행한다 → 사람이 좋아한다.
  6. 말 속에 내가 아는 '것'의 이름이 있으면 그게 말하려는 것이다('나무에 대해 말해줘' → '나무', '대해'가 아님).
"""
import pathlib
import random
import tempfile

import baby
import computer_world as cw


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


def main():
    results = []
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        baby.set_setting("world", "computer")
        random.seed(29)
        b = baby.Baby()
        b.live(3)
        env = b._active_world()
        env.person.talk_rate = 0.0
        env.person.pending = None
        m, fl = b._language()
        fl.learn_target("_ 실행해줘", "output")
        b.current_goal = {"word": "시계", "since": b.lived, "from": "simulation", "frame": "_ 실행해줘"}
        env.step("search", query="시계.exe")
        b._computer_focus(env)
        results.append(check("그 말로 시작하는 게 하나뿐이면 그걸 마음에 둠", env.focus == "시계.exe"))
        results.append(check("찾기 결과 제목이 찾는 말이어도 손을 뻗음", env.screen.kind == "results"
                             and env.screen.title == "시계.exe" and b._sees_what_it_seeks(env)))

        b.current_goal["ask_fail"] = 2
        b.current_goal["methods"] = {}
        orig = b.select_experiential_plan
        b.select_experiential_plan = lambda: ("ask", [], "unplanned")
        b.live(1)
        b.select_experiential_plan = orig
        results.append(check("물어봐도 소용없던 걸 또 묻지 않고 직접 찾음", env.screen.kind != "answer"))

        # 열어 놓은 프로그램을 실행 → 사람이 좋아함
        env.person.pending = {"intent": "run_request", "word": "시계", "age": 0}
        b.current_goal = {"word": "시계", "since": b.lived, "from": "simulation", "frame": "_ 실행해줘"}
        b.pending_utterance = {}
        env.history.append(env.screen)
        env.screen = env._open_file("프로그램/시계.exe")
        results.append(check("(준비) 시계 프로그램을 열어 놓음", b._at_target_file(env) and b._wants_output()))
        good = False
        for _ in range(4):
            b.live(1)
            if env.screen.kind == "output":
                good = True
                break
        results.append(check("실행 결과를 보여 줘야 하는 부탁이면 연 프로그램을 실행함", good
                             and any("😊" in line or "찾음" in line for line in b.computer_log[-4:])))

    import language_learning as ll
    fl2 = ll.FrameLearner(random.Random(2))
    segs = ["나무", "~에", "대해", "말해줘"]
    results.append(check("아는 '것'의 이름을 말하려는 것으로 봄", fl2.content_word(segs, {"나무", "대해"}, {"나무", "사과"}) == "나무"
                         and fl2.content_word(segs, {"대해"}, None) == "대해"))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
