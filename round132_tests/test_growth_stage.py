"""자라는 단계 시험 (baby._growth_stage) — 할 수 있게 된 것으로, 건너뛰지 않고.

  근거: 아기는 이해가 말보다 먼저고, 낱말은 50개쯤 익힌 뒤 빨리 는다(언어 발달 이정표). 단계는 나이가 아니라
  할 수 있게 된 것으로 본다.

  1. 처음엔 0단계 '보고 듣기'.
  2. 혼자 글만 많이 읽어서는 단계가 오르지 않음(전에는 글 두 개면 0 → 3단계로 건너뜀).
  3. 사람 부탁을 처음 해내면 1단계, 여러 말투를 알아들으면 2단계.
  4. 뒤 이정표(묻는 말에 답하기)를 먼저 넘어도 앞(낱말 50개)을 넘기 전엔 단계가 그대로, 이정표는 그때 걸음으로 적힘.
     낱말 50개를 넘으면 두 단계를 한꺼번에 올라 4단계.
  5. 이정표는 처음 넘은 걸음 한 번만 적힘.
  6. 상태(stats)에 새 단계 이름과 아는 낱말 수.
  7. 저장 후에도 그대로, 성장 보기에 '자라는 단계'. 살면서 단계가 내려가지 않음.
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
        random.seed(4)
        bb = baby.Baby()
        results.append(check("처음엔 0단계 '보고 듣기'", baby.stage_for_learning(bb)["id"] == 0
                             and baby.stage_for_learning(bb)["name"] == baby.GROWTH_START))

        for i in range(30):
            bb.read_pages[f"낱말{i}"] = {"text": "혼자 읽은 글", "times": 1}
        results.append(check("혼자 글만 많이 읽어서는 단계가 오르지 않음", baby.stage_for_learning(bb)["id"] == 0))

        bb.current_goal = {"word": "고래", "since": bb.lived, "from": "simulation", "frame": "_ 찾아줘"}
        bb._finish_goal(True, "시험")
        s1 = baby.stage_for_learning(bb)
        m, f = bb._language()
        for fr in ("_ 찾아줘", "_ 보여줘", "_ 열어줘"):
            for _ in range(4):
                f.update(fr, "find", True, bb.lived)
        s2 = baby.stage_for_learning(bb)
        results.append(check("사람 부탁을 처음 해내면 1단계, 여러 말투를 알아들으면 2단계",
                             s1["id"] == 1 and s2["id"] == 2 and s2["name"] == "말 알아듣기"))

        bb.lived += 10
        bb._growth()["counts"]["answer_right"] = 3
        s3 = baby.stage_for_learning(bb)
        answered_at = bb._growth()["reached"].get("묻는 말에 답하기")
        bb.lived += 10
        for i in range(30, 50):
            bb.read_pages[f"낱말{i}"] = {"text": "혼자 읽은 글", "times": 1}
        s4 = baby.stage_for_learning(bb)
        results.append(check("뒤 이정표를 먼저 넘어도 앞을 넘기 전엔 그대로, 앞을 넘으면 한꺼번에 4단계",
                             s3["id"] == 2 and answered_at == bb.lived - 10 and s4["id"] == 4
                             and s4["name"] == "묻고 답하기" and bb._growth()["reached"].get("낱말 50개") == bb.lived))

        before = dict(bb._growth()["reached"])
        bb.lived += 50
        baby.stage_for_learning(bb)
        results.append(check("이정표는 처음 넘은 걸음 한 번만 적힘", bb._growth()["reached"] == before))

        stt = bb.stats()
        results.append(check("상태에 새 단계 이름과 아는 낱말 수",
                             stt["stage_name"] == "묻고 답하기" and stt["words_known"] == 50 and stt["stage_id"] == 4))

        bb.save()
        bb._close_long_memory()
        c2 = baby.Baby()
        c2.load_recovering()
        gv = c2.growth_view()
        same = c2.milestone_state["reached"] == bb.milestone_state["reached"] and "자라는 단계" in str(gv)

        random.seed(8)
        b3 = baby.Baby()
        stages, low = [], True
        for _ in range(10):
            b3.live(40)
            stages.append(baby.stage_for_learning(b3)["id"])
        low = all(a <= b for a, b in zip(stages, stages[1:]))
        results.append(check(f"저장 후에도 그대로, 성장 보기에 '자라는 단계', 살면서 단계가 내려가지 않음 {stages}",
                             same and low))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
