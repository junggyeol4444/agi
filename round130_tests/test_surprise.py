"""놀란 것 더 시험하기 — 시뮬 세상, 임시 기억, 인터넷 없음.

  1. 자신 있던 예측이 크게 틀리면 '놀람'으로 적고, 그 일을 더 세게 배운다(겪은 횟수에 더함).
  2. 조금 틀린 것(덜 자신 있었던 것)은 놀람이 아니다.
  3. 놀란 곳으로 돌아가 그때 한 걸 다시 해 본다(또 그럴까?) → 결과를 적는다.
  4. 사람이 부탁한 걸 하는 중이면 그 부탁을 버리지 않는다.
  5. 살면서 저절로도 놀라고 시험해 본다(오래 살아도 문제없이). 저장 후에도 기록 그대로.
"""
import pathlib
import random
import tempfile
from collections import Counter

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
        random.seed(17)
        b = baby.Baby()
        b.live(5)
        env = b._active_world()
        env.person.talk_rate = 0.0
        env.person.pending = None
        src = env.source
        for title, text, links in [("고래", "포유류 고래는 바다에 산다", {"포유류"}), ("포유류", "젖을 먹이는 동물", set())]:
            src.entries[title] = {"definition": text, "category": None}
            src.vocab.add(title)
            src._pages[title] = (cw.split_words(text), links)
            src._index.setdefault(title, set()).add(title)

        key = ("k",)
        b.memory[key] = Counter()
        fc = {"alternatives": [{"weight": 0.9, "signal": ("scr:page", "chg:new")}]}
        b._where_before = ("고래", "포유류")
        b.current_goal = {}
        small = b._notice_surprise(env, "follow", {"alternatives": [{"weight": 0.3, "signal": ("x",)}]}, 0.2, ("y",), key)
        results.append(check("덜 자신 있던 예측이 틀린 건 놀람이 아님", small is None and not b.memory[key]))
        actual = ("scr:error", "chg:new")
        rec = b._notice_surprise(env, "follow", fc, 0.0, actual, key)
        results.append(check("자신 있던 예측이 크게 틀리면 놀람으로 적음", rec is not None and rec["어디서"] == "고래"
                             and rec["무엇에"] == "포유류" and b.surprise_state["count"] == 1))
        results.append(check("놀란 일은 더 세게 배움", b.memory[key][actual] == b.SURPRISE_EXTRA))
        g = b.current_goal
        results.append(check("놀란 곳으로 돌아가 다시 해 보려 함", g.get("from") == "surprise" and g.get("word") == "고래"
                             and g.get("redo") == "follow" and g.get("focus") == "포유류"))

        # 놀란 곳에 와 있음 → 그때 한 걸(포유류 누르기) 다시 해 봄
        g["armed"] = True
        env.history.append(env.screen)
        env.screen = env._open("고래")
        n_log = len(b.computer_log)
        b.live(1)
        retest = [line for line in b.computer_log[n_log:] if "놀란 것 다시 해 봄" in line]
        results.append(check("놀란 곳에서 그때 한 걸 다시 해 보고 결과를 적음", retest
                             and b.surprise_state["log"][0]["다시 해 봄"] in ("또 그랬음", "이번엔 달랐음")
                             and not (b.current_goal or {}).get("word")))

        # 사람 부탁 중이면 부탁을 버리지 않음
        b.current_goal = {"word": "바다", "since": b.lived, "from": "human"}
        b._notice_surprise(env, "follow", fc, 0.0, actual, key)
        results.append(check("사람이 부탁한 걸 하는 중이면 부탁을 그대로 둠", b.current_goal.get("from") == "human"))
        b.current_goal = {}

        # 살면서 저절로
        for _ in range(40):
            b.live(10)
        results.append(check("살면서 저절로 놀라고 시험해 봄(오래 살아도 문제없이)", b.surprise_state["count"] >= 2))
        b.save()
        b._close_long_memory()
        c = baby.Baby()
        c.load_recovering()
        results.append(check("저장 후에도 기록 그대로, 성장 보기에 '놀란 것'",
                             c.surprise_state["count"] == b.surprise_state["count"] and "놀란 것" in c.growth_view()))
        print("놀람 횟수:", b.surprise_state["count"], "다시 해 봄:",
              Counter(r.get("다시 해 봄") for r in b.surprise_state["log"]))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
