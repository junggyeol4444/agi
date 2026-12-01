"""이것저것 넘어지며 연습하기(여러 길 연습) 시험 (baby._vary_way, _goal_plan(avoid), _note_way).

  근거: 아기는 걸음마를 늘 같은 길로 익히지 않는다 — 하루에 수천 걸음을 여러 곳·여러 방향으로 걷고 수십 번 넘어지며
  익히고, 그래서 처음 보는 바닥에서도 걷는다(Adolph et al. 2012). 같은 것만 되풀이하기보다 여러 가지로 해 본 연습이
  새 상황에 더 잘 옮겨 간다.

  1. 해낸 길 알아보기: 찾기를 썼으면 '찾기', 처음 화면을 썼으면 '처음 화면', 아니면 '이어진 글 누르기'.
  2. 늘 하던 길: 두 번 넘게 해낸 길 중 가장 많이 해낸 것(그 전엔 없음).
  3. 스스로 정한 일은 가끔 늘 하던 길을 안 쓰고 해 봄. 사람이 부탁한 일은 늘 하던 대로.
  4. 계획을 세울 때도 안 쓰기로 한 행동은 빼고 세움(첫걸음이든 중간이든).
  5. 엔진: 다른 길로 해 보는 동안 그 행동(찾기)을 한 번도 안 씀. 끝나면 '다른 길로 해 봄'에 적힘.
  6. 저장 후에도 그대로, 성장 보기에 '여러 길 연습'.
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
        random.seed(9)
        bb = baby.Baby()
        bb.live(150)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.pending = None
        bb.RECALL_PROB = 0.0

        results.append(check("해낸 길 알아보기(찾기 / 처음 화면 / 이어진 글 누르기)",
                             (bb._way_of({"search": 2, "follow": 3}), bb._way_of({"home": 1, "follow": 2}),
                              bb._way_of({"follow": 2, "read": 1})) == ("search", "home", "links")))

        bb.practice_state = {}
        before = bb._habit()
        for found, methods in ((True, {"search": 1, "follow": 1}), (True, {"home": 1, "follow": 2}),
                               (True, {"search": 2, "follow": 1}), (True, {"search": 1, "follow": 1})):
            bb._note_way({"word": "x", "from": "self", "methods": methods}, found)
        results.append(check("늘 하던 길: 두 번 넘게 해낸 길 중 가장 많이 해낸 것", before is None and bb._habit() == "search"))

        bb.VARY_PROB = 1.0
        mine = {"word": "고래", "since": bb.lived, "from": "self", "methods": {}}
        theirs = {"word": "상어", "since": bb.lived, "from": "simulation", "frame": "_ 찾아줘", "methods": {}}
        a1, a2 = bb._vary_way(mine), bb._vary_way(theirs)
        results.append(check("스스로 정한 일은 늘 하던 길을 안 쓰고 해 봄, 사람 부탁은 늘 하던 대로",
                             a1 == ("search",) and mine.get("vary") is True and a2 == () and theirs.get("vary") is False
                             and any("늘 하던 길(찾기) 말고" in line for line in bb.computer_log[-3:])))

        bb.current_goal = dict(mine)

        def fake_paths(depth=2, width=8, first_action=None):      # 상상한 길(배운 전이 대신 정해 둔 것)
            done_ = ["scr:page", "match:yes"]
            if first_action == "search":
                return [{"weight": 1.0, "steps": [{"action": "search", "after": ["scr:results"]},
                                                  {"action": "follow", "after": done_}]}]
            if first_action == "home":
                return [{"weight": 0.5, "steps": [{"action": "home", "after": ["scr:home"]},
                                                  {"action": "follow", "after": done_}]},
                        {"weight": 0.5, "steps": [{"action": "home", "after": ["scr:home"]},
                                                  {"action": "search", "after": done_}]}]
            return []
        bb.imagine_action_sequences = fake_paths
        bb.plan_reliability = lambda steps: 1.0
        free = [[st.get("action") for st in p] for p in (bb._goal_plan(()) for _ in range(30)) if p]
        plans = [[st.get("action") for st in p] for p in (bb._goal_plan(("search",)) for _ in range(30)) if p]
        del bb.imagine_action_sequences, bb.plan_reliability
        results.append(check("계획을 세울 때도 안 쓰기로 한 행동은 뺌(찾기가 든 길은 첫걸음이든 둘째 걸음이든 빼고)",
                             any("search" in acts for acts in free)
                             and plans and all(acts == ["home", "follow"] for acts in plans)))

        # 엔진: 스스로 정한 일을 다른 길로
        word = sorted(env.source.titles())[0]
        bb.current_goal = {"word": word, "since": bb.lived, "from": "self", "methods": {}}
        baby.SELF_GOAL_PROB = 0.0
        baby.REVISIT_PROB = 0.0
        bb.HYPO_TEST_PROB = 0.0
        bb.IMITATE_PROB = 0.0
        varied_before = list(bb._practice()["varied"])
        used_search = 0
        for _ in range(baby.SELF_PATIENCE + 5):
            g = bb.current_goal or {}
            if g.get("word") != word:
                break
            bb.live_one()
            g2 = bb.current_goal or {}
            if g2.get("word") == word:
                used_search = g2.get("methods", {}).get("search", 0)
        st = bb._practice()
        last = (st["log"] or [{}])[-1]
        results.append(check("엔진: 다른 길로 해 보는 동안 찾기를 한 번도 안 씀, 끝나면 '다른 길로 해 봄'에 적힘",
                             used_search == 0 and st["varied"][1] == varied_before[1] + 1
                             and last.get("목표") == word and last.get("안 쓴 길") == ["찾기"]
                             and last.get("간 길") != "찾기"))

        bb.save()
        bb._close_long_memory()
        c2 = baby.Baby()
        c2.load_recovering()
        gv = c2.growth_view()
        results.append(check("엔진: 저장 후에도 그대로, 성장 보기에 '여러 길 연습'",
                             c2.practice_state == bb.practice_state and "여러 길 연습" in str(gv)))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
