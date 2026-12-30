"""말 걸기는 나눌 새것이 있을 때 시험(진행기록 158).

  1. 말 걸기가 가장 끌릴 때: 아직 나눈 게 없으면 말을 걸고, 화면에서 말할 수 있는 것을 그 사람과 다 나눴으면 말 걸기를 고르지
     않음(다른 것을 함). 나눈 지 오래되면(UTTERANCE_PATIENCE) 다시 말을 검.
  2. 아직 말할 줄 아는 게 없는 것(이름 없는 것)에 눈길이 가 있으면 나눈 것이 있어도 막지 않음 — 소리로 부르기.
  3. 그려 둔 길(계획)에 말 걸기가 이어져 있어도 다 나눴으면 걸지 않음.
"""
import pathlib
import random
import tempfile


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name, flush=True)
    return bool(ok)


def main():
    results = []
    import baby
    import computer_world as cw
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(58)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.AWAY_RATE = 0.0
        m, f = bb._language()
        names = ["사전.exe", "메모장.exe", "시계.exe"]
        env.screen = cw.Screen("home", None, names, set(names), source="home")
        for n in names + [x.rsplit(".", 1)[0] for x in names]:
            f.heard_units[n] = 10
        bb._env = env
        real_w = bb.experiential_action_weights
        bb.experiential_action_weights = lambda fc: {a: (10.0 if a == "ask" else 1.0) for a in baby.ACTIONS}
        who = env.person.kind
        bb._talk_shared = None
        env.focus = "사전.exe"
        before = bb.choose_action()
        for n in names:
            bb._note_shared(n, n, who)
        env.focus = "사전.exe"
        after = bb.choose_action()
        bb.lived += bb.UTTERANCE_PATIENCE + 1
        later = bb.choose_action()
        results.append(check(f"말 걸기가 가장 끌려도: 나눈 것 없음 → {before}, 다 나눔 → {after}, 오래 지남 → {later}",
                             before == "ask" and after != "ask" and later == "ask"))

        for n in names:
            bb._note_shared(n, n, who)
        env.screen = cw.Screen("file", "제목 없음", ["제목 없음"], set(), source="file:제목 없음")
        env.focus = "제목 없음"
        nameless = bb.choose_action()
        bb.experiential_action_weights = real_w
        results.append(check(f"이름 없는 것에 눈길이 가 있으면 막지 않음(소리로 부르기): {nameless}", nameless == "ask"))

        # 3. 그려 둔 길(계획)에 말 걸기가 이어져 있어도 나눌 새것이 없으면 걸지 않음
        env.screen = cw.Screen("home", None, names, set(names), source="home")
        for n in names:
            bb._note_shared(n, n, who)
        real_sel = bb.select_experiential_plan
        bb.select_experiential_plan = lambda: ("ask", [], "continued")
        bb.current_goal = {}
        bb.pending_utterance = {}
        n_before = len(bb.episodes)
        bb.live_one()
        bb.select_experiential_plan = real_sel
        did = (bb.episodes[-1] if len(bb.episodes) > n_before else {}).get("action")
        results.append(check(f"계획에 말 걸기가 있어도 다 나눴으면 걸지 않음: {did}", did is not None and did != "ask"))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
