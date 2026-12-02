"""몸에 밴 동작을 계획의 한 걸음으로 시험.

  근거: 익힌 동작 순서는 한 덩어리로 묶여(Graybiel 1998) 계획할 때도 하나의 단위로 골라 쓴다 — 큰 일을 작은 일 묶음으로
  나눠 생각하는 위계 계획(Botvinick 2008). 그래서 내다보는 깊이보다 긴 길도 덩어리 하나로 닿는다.

  1. 지금 상황(처음 화면 + 목표 종류)에서 시작하는 덩어리가 있으면, 상상으로 닿는 길이 없어도 계획 후보로 나옴.
  2. 다른 화면에서 시작하는 덩어리, 자꾸 안 된 덩어리, 이번에 안 쓸 행동이 낀 덩어리는 후보로 안 나옴.
  3. 계획에서 덩어리를 고르면 그 덩어리째 함(상상한 계획으로 적거나 지켜보지 않음), 고른 횟수를 셈.
  4. 엔진: 한 걸음만 내다보는 아기도 두 동작 덩어리로 목표를 이룸.
  5. 저장 후에도 그대로, 성장 보기 '몸에 밴 동작'에 고른 횟수.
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
        bb.live(5)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.pending = None
        bb.RECALL_PROB = 0.0
        baby.SELF_GOAL_PROB = 0.0
        bb.HYPO_TEST_PROB = 0.0
        bb.IMITATE_PROB = 0.0
        word = sorted(t for t in env.source.titles() if len(t) >= 2)[0]
        GK = "page,file,output"
        key = f"home|{GK}|search>follow"
        bb.chunk_state = {}
        st = bb._chunks()
        st["chunks"][key] = {"acts": ["search", "follow"], "after": ["results", "page"], "start": "home", "goal": GK,
                             "made": bb.lived, "runs": [3, 4]}
        real_imagine = bb.imagine_action_sequences
        bb.imagine_action_sequences = lambda *a, **k: []        # 상상으로 닿는 길은 없게

        # 1. 상상으로 닿는 길이 없어도 덩어리가 후보로
        bb.current_goal = {"word": word, "from": "self", "since": bb.lived, "methods": {}}
        bb._env = env
        env.screen = env._home()
        plan = bb._goal_plan()
        results.append(check(f"지금 상황에서 시작하는 덩어리는 상상한 길이 없어도 계획 후보 {plan}",
                             plan and plan[0].get("chunk") == key and plan[0]["action"] == "search"))

        # 2. 다른 화면 / 자꾸 안 됨 / 안 쓸 행동
        env.screen = env._home()
        env.screen.kind = "page"
        other_place = bb._goal_plan()
        env.screen = env._home()
        st["chunks"][key]["runs"] = [1, 5]
        failing = bb._goal_plan()
        st["chunks"][key]["runs"] = [3, 4]
        avoided = bb._goal_plan(avoid=("follow",))
        results.append(check("다른 화면에서 시작하는 덩어리·자꾸 안 된 덩어리·이번에 안 쓸 행동이 낀 덩어리는 안 나옴",
                             other_place is None and failing is None and avoided is None))

        # 3. 엔진 갈래: 계획에서 덩어리를 고르면 덩어리째, 계획으로 적거나 지켜보지 않음
        env.screen = env._home()
        bb._chunk_run = None
        bb._plan_watch = None
        bb._step = None
        bb.live_one()
        ep = bb.episodes[-1]
        run = dict(getattr(bb, "_chunk_run", None) or {})
        results.append(check(f"계획에서 덩어리를 고르면 덩어리째 함(계획으로 안 적고 안 지켜봄), 고른 횟수 셈 — 한 것 {ep['action']}",
                             ep["action"] == "search" and run.get("key") == key and run.get("i") == 1
                             and bb._plan_watch is None and not ep["experiential_plan"]["full_path"]
                             and st.get("planned") == 1))

        # 4. 엔진: 한 걸음만 내다보는 아기도 두 동작 덩어리로 목표를 이룸
        bb._plans()["depth"] = 1
        r0 = list(st["chunks"][key]["runs"])
        for _ in range(3):
            bb.live_one()
            if bb.goal_history and bb.goal_history[-1].get("word") == word:
                break
        last = bb.goal_history[-1] if bb.goal_history else {}
        results.append(check(f"엔진: 한 걸음만 내다보는 아기도 두 동작 덩어리로 목표를 이룸 {last.get('word')} {last.get('found')} {st['chunks'][key]['runs']}",
                             last.get("word") == word and last.get("found")
                             and st["chunks"][key]["runs"] == [r0[0] + 1, r0[1] + 1]))
        bb.imagine_action_sequences = real_imagine

        bb.save()
        bb._close_long_memory()
        c2 = baby.Baby()
        c2.load_recovering()
        gv = c2.growth_view()
        results.append(check("저장 후에도 그대로, 성장 보기에 '계획에서 한 걸음으로 고른 횟수'",
                             c2._chunks().get("planned") == st.get("planned")
                             and "계획에서 한 걸음으로 고른 횟수" in str(gv)))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
