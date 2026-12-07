"""아기가 나에게 스스로 한 말 시험 — 채팅하는 사람(나)이 시킨 일을 하다가 막혀 'X?' 하고 도와 달라고 물은 것, 내가 물은 걸
찾아서 보여 줬는데 반응이 없어 말로 알려 준 것은 화면 채팅 칸에 보여야 한다(전에는 그 말이 시뮬 사람에게만 가서 나는 못 봤다 —
내가 시킨 일에서 도와 달라고 물어도 내가 몰라서 대답을 못 함).

  1. 내가 시킨 일에서 막혀 물은 'X?'는 /view의 '아기가 나에게 한 말'(said)에 보임(왜 했는지와 함께).
  2. 채팅에 바로 한 대답은 채팅 칸에 이미 보이니 said에 안 넣음. 시뮬 사람에게 한 말도 안 넣음.
  3. 내가 물은 걸 찾아 보여 줬는데 반응이 없어 말로 알려 준 것은 said에 보임.
  4. 화면(index.html)이 said를 채팅 칸에 붙임(물음엔 어떻게 알려 주면 되는지 덧붙이고, 알려 준 말엔 👍/👎).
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
        random.seed(61)
        bb = baby.Baby()
        bb.live(20)
        env = bb._env
        person = env.person
        person.talk_rate = 0.0
        person.AWAY_RATE = 0.0
        if getattr(env, "friend", None) is not None:
            env.friend.VISIT_RATE = 0.0
        titles = sorted(t for t in env.source.titles() if (env.source.page(t) or {}).get("text"))
        w1, w2, w3 = titles[:3]

        # 1. 내가 시킨 일에서 도와 달라고 물음
        sg = {"word": w1, "since": bb.lived, "from": "human", "frame": "_ 찾아 ~줘"}
        bb.current_goal = sg
        bb._ask_help(env, sg)
        said = (bb.site_view().get("said") or [])
        results.append(check(f"내가 시킨 일에서 막혀 물은 말이 채팅 칸에 보임: {said}",
                             len(said) == 1 and said[0]["text"] == f"{w1}?" and "도와 달라고" in (said[0].get("why") or "")))

        # 2. 채팅에 바로 한 대답·시뮬 사람에게 한 말은 안 넣음
        bb.current_goal = {}
        bb.pending_utterance = {}
        bb.chat(f"{w2} 뭐야?")
        sg2 = {"word": w2, "since": bb.lived, "from": "simulation", "frame": "_ 찾아 ~줘"}
        bb._ask_help(env, sg2)
        said2 = bb.site_view().get("said") or []
        results.append(check(f"채팅에 바로 한 대답·시뮬 사람에게 한 말은 안 넣음: {len(said2)}개",
                             len(said2) == 1))

        # 3. 내가 물은 걸 찾아 보여 줬는데 반응이 없어 말로 알려 줌
        page = env.source.page(w3)
        bb.read_pages[w3] = {"text": page["text"], "times": 1, "first_tick": bb.lived, "last_tick": bb.lived}
        m, fl = bb._language()
        qf = fl.frame_of(m.segments(f"{w3} 뭐야?"), w3)          # 이 사람이 묻던 말투(지금 알아듣는 대로)
        fl.values[qf]["answer"] = [6.0, 1.0]
        fl.values[qf]["find"] = [1.0, 3.0]
        fl.last.pop(qf, None)
        bb._mind()["present"] = True
        bb._people_row("human")["react"] = [0, 1, 0]
        bb.current_goal = {"word": w3, "since": bb.lived, "from": "human", "frame": qf}
        bb.pending_utterance = {"frame": qf, "word": w3, "option": "find", "tick": bb.lived,
                                "text": f"{w3} 뭐야?", "source": "human"}
        env.screen = cw.Screen("page", w3, ["뜻"], source=f"page:{w3}")
        for _ in range(5):
            bb.lived += 1
            bb._quiet_check(env, None, bb.lived)
        said3 = bb.site_view().get("said") or []
        results.append(check(f"찾아 보여 줬는데 반응이 없어 말로 알려 준 것도 보임: {said3[-1] if said3 else None}",
                             len(said3) == 2 and "말로 알려 줌" in (said3[-1].get("why") or "")
                             and said3[-1]["n"] == said3[0]["n"] + 1))

    # 4. 화면이 said를 채팅 칸에 붙임
    html = (pathlib.Path(__file__).resolve().parent / "index.html").read_text(encoding="utf-8")
    results.append(check("화면이 '아기가 나에게 한 말'을 채팅 칸에 붙임(물음엔 알려 주는 법, 알려 준 말엔 👍/👎)",
                         "drawSaid(v.said" in html and "function drawSaid" in html and "appendFeedback(el)" in html
                         and "눌러 봐" in html))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
