"""생각 그릇이 자라기 시험 (baby._plan_reach, _plan_result, _goal_plan 깊이).

  근거: 아이는 자랄수록 머릿속으로 더 여러 걸음 앞을 내다본다(Tower of London 연구), 작업 기억도 자란다(Cowan).
  여기서는 나이가 아니라 '지금 깊이의 계획이 잘 맞게 되면' 한 걸음 더 — 정해 둔 끝은 없다.

  1. 처음엔 두 걸음 앞까지, 갈래 8개(전과 같음). 계획을 세울 때 그 깊이로 상상함.
  2. 두 걸음 끝까지 내다본 계획이 10번 중 대부분 내다본 대로 되면 세 걸음으로 자람(갈래도 9개로).
  3. 잘 안 맞으면 그대로, 10번이 안 되면 그대로. 계획대로 했는데 화면이 다르면 '아님', 계획과 다르게 하면 안 셈.
  4. 세 걸음이 된 뒤엔 세 걸음 계획으로 다시 겪어야 네 걸음으로(앞 깊이 경험은 안 셈).
  5. 상상은 네 걸음 넘게도 할 수 있음(전에는 세 걸음에서 막혔음), 한 번에 하는 양이 지나치면 막음.
  6. 엔진: 살면서 계획이 내다본 대로 됐나가 적힘. 저장 후에도 그대로, 성장 보기에 '생각 그릇'.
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
        random.seed(6)
        bb = baby.Baby()
        bb.live(30)
        seen = []
        real = bb.imagine_action_sequences

        def spy(*a, **k):
            seen.append((k.get("depth"), k.get("width")))
            return []
        bb.imagine_action_sequences = spy
        bb.current_goal = {"word": "고래", "since": bb.lived, "from": "self"}
        bb._goal_plan(())
        del bb.imagine_action_sequences
        results.append(check("처음엔 두 걸음 앞까지·갈래 8개, 계획도 그 깊이로", bb._plan_reach() == (2, 8)
                             and seen and all(x == (2, 8) for x in seen)))

        bb.plan_state = {}                               # 살며 쌓인 것과 섞이지 않게 새로
        for _ in range(9):
            bb._plan_note(2, True)
        nine = bb._plan_reach()[0]
        bb._plan_note(2, True)
        results.append(check("두 걸음 끝까지 내다본 대로 된 게 10번 중 대부분이면 세 걸음으로(갈래 9개), 9번까진 그대로",
                             nine == 2 and bb._plan_reach() == (3, 9)
                             and any("3걸음 앞까지" in line for line in bb.computer_log[-3:])))

        b2 = baby.Baby()
        b2.plan_state = {}
        for i in range(12):
            b2._plan_note(2, i % 3 == 0)                 # 3번에 1번만 내다본 대로
        results.append(check("내다본 대로 잘 안 되면 그대로", b2._plan_reach()[0] == 2))

        for _ in range(12):
            bb._plan_note(2, True)                       # 앞 깊이 경험은 더 쌓여도
        still3 = bb._plan_reach()[0]
        for _ in range(10):
            bb._plan_note(3, True)
        results.append(check("세 걸음이 된 뒤엔 세 걸음 계획으로 다시 겪어야 네 걸음으로",
                             still3 == 3 and bb._plan_reach() == (4, 10)))

        plan = [{"action": "search", "after": ["scr:results", "match:no"]},
                {"action": "follow", "after": ["scr:page", "match:yes"]}]
        uses = bb._plans()["uses"]

        def run(seq):
            bb._plan_watch = {"tick": bb.lived, "steps": plan, "i": 0}
            for act, sig in seq:
                bb.last_signal = tuple(sig)
                bb._plan_check(act)
                if not bb._plan_watch:
                    break
            return list(uses.get("2", [0, 0]))

        r0 = list(uses.get("2", [0, 0]))
        r1 = run([("search", ["scr:results", "match:no", "who:spoke"]), ("follow", ["scr:page", "match:yes"])])
        r2 = run([("search", ["scr:results", "match:no"]), ("back", ["scr:home", "match:no"])])
        r3 = run([("search", ["scr:error", "match:no"])])
        results.append(check("계획대로 해서 내다본 화면이 되면 맞음(사람 말소리 등은 안 봄), 계획과 다르게 하면 안 셈, "
                             "화면이 다르면 아님", r1 == [r0[0] + 1, r0[1] + 1] and r2 == r1
                             and r3 == [r1[0], r1[1] + 1]))

        bb.current_goal = {}
        deep_ok = True
        try:
            real(depth=5, width=8)
        except ValueError:
            deep_ok = False
        too_much = False
        try:
            real(depth=200, width=8)
        except ValueError:
            too_much = True
        results.append(check("상상은 네 걸음 넘게도(전엔 세 걸음에서 막힘), 지나친 양은 막음", deep_ok and too_much))

        bb._close_long_memory()
        b2._close_long_memory()

    with tempfile.TemporaryDirectory() as td2:                 # 엔진: 다른 아기와 섞이지 않게 새 기억 자리에서
        baby.MEMORY_FILE = str(pathlib.Path(td2) / "memory.json")
        random.seed(13)
        b3 = baby.Baby()
        b3.live(400)
        uses = b3._plans()["uses"]
        b3.save()
        b3._close_long_memory()
        c3 = baby.Baby()
        c3.load_recovering()
        gv = c3.growth_view()
        results.append(check(f"엔진: 살면서 계획이 내다본 대로 됐나가 적힘 {uses}, 저장 후에도 그대로, 성장 보기에 '생각 그릇'",
                             sum(v[1] for v in uses.values()) > 0 and c3.plan_state == b3.plan_state
                             and "생각 그릇" in str(gv)))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
