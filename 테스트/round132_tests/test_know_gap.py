"""모르는 걸 배우는 길 시험 — '몰라'라고 한 말은 몰랐던 것으로 남겨, 할 일이 없을 때 스스로 찾아 읽어 알아낸다.

  근거: 모르는 틈이 눈에 띄면 그게 궁금해진다(정보 틈 — Loewenstein 1994). 누가 물어서 내가 모른다는 걸 알게 되면
  그 말이 더 궁금해진다. 전에는 '몰라' 한 말(한 판에 30~40개)을 나중에 찾아본 게 0~1개였다.

  1. 물었는데 '몰라'라고 하면 몰랐던 것으로 남김(누가 물었는지도). 읽은 말엔 '몰라'를 안 하니 안 남김.
  2. 할 일이 없을 때 가장 최근에 몰랐던 것을 알아내러 감(스스로 정한 목표).
  3. 엔진: 알아내러 가서 그 글을 읽으면 몰랐던 것에서 빠지고 '알게 됨'으로 셈, 다음에 물으면 읽은 것으로 대답.
  4. 저장했다 다시 켜도 몰랐던 것·알게 된 수가 그대로, 아는 느낌 보기에 나옴.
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
        random.seed(71)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        titles = [t for t in env.source.titles() if t not in bb.read_pages]
        home = set(bb._in_view(env))
        near = [t for t in titles if t in home] or titles
        target, other = near[0], [t for t in titles if t != near[0]][0]

        # 1. '몰라' → 몰랐던 것. '몰라'는 사람이 하는 걸 되풀이해 들은 뒤에야 말함(진행기록 135) — 두 번 들은 것으로
        for _ in range(2):
            bb._language()[1].hear_units(["몰라"])
        bb.pending_utterance = {"frame": "_ 뭐 ~야", "word": other, "option": "말:몰라", "tick": bb.lived,
                                "text": f"{other} 뭐야?", "source": "친구"}
        r1 = (bb._do_response("말:몰라", other, "_ 뭐 ~야", "친구", env),)
        bb.pending_utterance = {"frame": "_ ~이 뭐 ~야", "word": target, "option": "말:몰라", "tick": bb.lived,
                                "text": f"{target}이 뭐야?", "source": "simulation"}
        r2 = (bb._do_response("말:몰라", target, "_ ~이 뭐 ~야", "simulation", env),)
        gaps = dict(bb._knows().get("gaps") or {})
        known = next(iter(bb.read_pages), None)
        if known:
            bb._do_response("말:읽은 것", known, "_ 뭐 ~야", "simulation", None)
        results.append(check(f"'몰라'라고 한 말은 몰랐던 것으로 남김 {[(w, g['who']) for w, g in gaps.items()]}"
                             f" ({r1[0]}, {r2[0]}), 읽은 말은 안 남김",
                             r1[0] == "몰라" and r2[0] == "몰라" and gaps.get(target, {}).get("who") == "simulation"
                             and gaps.get(other, {}).get("who") == "친구"
                             and (known is None or known not in bb._knows()["gaps"])))

        # 2. 할 일이 없는데 심심해지면 몰랐던 것 중 가장 궁금한 것을 알아내러 감(진행기록 138 — 전엔 10% 확률로 가장
        #    최근 것). 이 시험에선 꺼낼 거리를 몰랐던 둘로만 두고, target을 조금 더 마주친 것으로.
        bb.current_goal = {}
        bb.pending_utterance = {}
        kept_cur = dict(bb.curiosity)
        bb.curiosity = {other: 1, target: 2}
        bb._no_new = [bb.NO_NEW_AFTER, bb._knowing_size()]
        bb._pick_problem()
        goal = dict(bb.current_goal or {})
        bb.curiosity = {**kept_cur, **{w_: max(kept_cur.get(w_, 0), n_) for w_, n_ in bb.curiosity.items()}}
        results.append(check(f"할 일이 없는데 심심해지면 몰랐던 것 중 가장 궁금한 것을 알아내러 감: {goal.get('word')} "
                             f"(스스로 정함 {goal.get('from')}, 몰랐던 것 {goal.get('gap')})",
                             goal.get("word") == target and goal.get("from") == "self" and goal.get("gap") is True))

        # 3. 엔진: 찾아 읽으면 알게 됨
        bb._knows()["gaps"].pop(other, None)              # 이 시험에선 하나만
        env.person.talk_rate = 0.0                        # 사람이 말을 걸지 않는 동안
        if getattr(env, "friend", None) is not None:
            env.friend.VISIT_RATE = 0.0
        for _ in range(400):
            bb.live(1)
            if target in bb.read_pages:
                break
        st = bb._knows()
        ans = bb._say_content("말:읽은 것", target)
        results.append(check(f"엔진: '{target}'을(를) 찾아 읽음({target in bb.read_pages}) → 몰랐던 것에서 빠짐"
                             f"({target not in (st.get('gaps') or {})}), 알게 됨 {st.get('gap_learned', 0)}, "
                             f"다음엔 읽은 것으로 말함({ans[0]} — 입으로는 낼 수 있는 만큼, 진행기록 148)",
                             target in bb.read_pages and target not in (st.get("gaps") or {})
                             and st.get("gap_learned", 0) == 1
                             and ans[0] == bb._reproduce(bb.read_pages[target]["text"], target) and target in ans[0]))

        # 4. 저장·보기
        bb._note_gap("가상의말", "simulation")
        bb.save()
        bb._close_long_memory()
        b2 = baby.Baby()
        b2.load_recovering()
        view = b2._know_view()
        results.append(check(f"다시 켜도 그대로, 보기 {{물었을 때 몰랐던 것: {view.get('물었을 때 몰랐던 것')}, "
                             f"알게 됨: {view.get('몰랐다가 스스로 읽어서 알게 됨')}, 아직: {view.get('아직 못 알아낸 것')}}}",
                             "가상의말" in (b2._knows().get("gaps") or {})
                             and view.get("몰랐다가 스스로 읽어서 알게 됨") == 1 and view.get("아직 못 알아낸 것") == 1
                             and view.get("물었을 때 몰랐던 것", 0) >= 3))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
