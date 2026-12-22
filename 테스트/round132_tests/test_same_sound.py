"""같은 말을 새로 나눠 들어도 겪은 걸 이어받기 시험 — 아이는 통째로 익힌 말('찾아줘')을 '찾아 + 줘'로 알게 된 뒤에도
그 말에 무엇을 해야 하는지 그대로 안다.

  전에는 아기가 끝부분('~줘'·'~어' 등)을 새로 알게 되어 같은 소리를 다르게 나누는 순간 그 말투를 처음 듣는 말투로 여겨
  해 오던 일을 다시 헤맸다(사전 세상 12판을 따라가 보니 새 말투 286개 중 65개가 사실은 들어 본 소리를 다르게 나눈 것,
  그렇게 들은 부탁은 절반만 해냄 — 아는 말투는 89%).

  1. 같은 소리를 새로 나누면 그 말투로 겪은 것(무엇을 했고 맞았나, 보여 준 화면, 누른 이름 꼬리, 마지막에 한 것)을 새 말투가
     이어받음 — 옮기는 것이지 베끼는 게 아님(옛 말투엔 안 남음). 비슷한 말투 묶음(빈자리 뒤 말)에 빌려주던 몫도 옮겨 감.
  2. 다시 옛날처럼 나눠 들어도 두 번 세지 않음. 예전 말투로 적힌 것(기다리던 말)이 와도 지금 말투로 알아봄.
  3. 저장했다 다시 켜도 그대로. 예전 기억(같은 소리를 여러 말투로 따로 겪은 것)은 한 번만 모음.
  4. 엔진: 같은 말을 새로 나눠 듣자 전에 하던 대로(찾기) 하고, 기다리던 말·하던 일도 새 말투로 알아봄, 성장 보기에 나옴.
"""
import pathlib
import random
import tempfile


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


def main():
    results = []
    import language_learning as ll

    # 1. 이어받기
    f = ll.FrameLearner(random.Random(3))
    a = f.frame_of(["사과", "찾아줘"], "사과")
    for t in range(3):
        f.update(a, "찾아보기", True, t)
    f.update(a, "말:읽은 것", False, 4)
    f.update(a, "찾아보기", True, 5)
    f.learn_target(a, "page")
    f.learn_form(a, "")
    before = {o: list(v) for o, v in f.values[a].items()}
    tail_old = list(f.values[("tail", "찾아줘")]["찾아보기"])
    b = f.frame_of(["배", "찾아", "~줘"], "배")
    moved = f.values[b]
    picks = [f.choose(b) for _ in range(100)]
    # (전에는 처음 듣는 말투면 찾기가 100번보다 적게 나오는 것과 견줬다. 운으로 뽑지 않게 된 뒤(진행기록 136)엔 처음 듣는
    #  말투도 차례상 찾기가 먼저라 견줄 수 없어, 마지막에 한 것(이긴 건 또 함)까지 이어받았나를 본다.)
    results.append(check(f"새로 나눈 말투 '{b}'가 겪은 걸 이어받음: 찾기 {before['찾아보기']} → {moved['찾아보기']}, 대답 {moved['말:읽은 것']}, "
                         f"옛 말투엔 안 남음({a in f.values}), 100번 다 찾기({picks.count('찾아보기')}), "
                         f"마지막에 한 것도 이어받음({f.last.get(b)})",
                         b == "_ 찾아 ~줘" and moved["찾아보기"] == before["찾아보기"] and moved["말:읽은 것"] == before["말:읽은 것"]
                         and a not in f.values and picks.count("찾아보기") == 100 and f.last.get(b) == ["찾아보기", True]))
    results.append(check(f"보여 준 화면·누른 꼬리도 이어받음: 화면 {f.target_kind(b)}, 꼬리 {dict(f.form_counts(b))}, "
                         f"비슷한 말투 몫도 옮겨 감(빈자리 뒤 '찾아줘' 묶음 찾기 {tail_old} → {f.values[('tail', '찾아줘')]['찾아보기']}, "
                         f"'찾아' 묶음 {f.values[('tail', '찾아')]['찾아보기']})",
                         f.target_kind(b) == "page" and dict(f.form_counts(b)) == {"": 1}
                         and f.values[("tail", "찾아줘")]["찾아보기"] == [1.0, 1.0] and f.values[("tail", "찾아")]["찾아보기"] == [5.0, 1.0]))

    # 2. 다시 옛날처럼 나눠도 두 번 안 셈, 예전 말투로 적힌 것도 지금 말투로
    c = f.frame_of(["귤", "찾아줘"], "귤")
    back = list(f.values[c]["찾아보기"])
    f.update(a, "찾아보기", True, 6)                 # 예전 말투로 적힌 기다리던 말
    after = list(f.values[c]["찾아보기"])
    results.append(check(f"다시 옛날처럼 나눠 들으면 그대로 돌아감(찾기 {back}, 두 번 안 셈), 예전 말투로 적힌 것도 지금 말투에 셈 "
                         f"{after}, 지금 말투 {f.current(b)}",
                         c == a and back == before["찾아보기"] and after == [before["찾아보기"][0] + 1, before["찾아보기"][1]]
                         and f.current(b) == a and b not in f.values))

    # 3. 저장·다시 켜기, 예전 기억 모으기
    g = ll.FrameLearner(random.Random(1))
    g.restore(f.snapshot())
    old = ll.FrameLearner(random.Random(1))
    for t in range(2):
        old.update("_ 파일 열어줘", "찾아보기", True, t)
    for t in range(3):
        old.update("_ 파 ~일 열어줘", "찾아보기", True, 10 + t)
    snap = old.snapshot()
    snap.pop("sounds")
    snap.pop("carries")
    snap.pop("carried")
    h = ll.FrameLearner(random.Random(1))
    h.restore(snap)
    joined = h.current("_ 파일 열어줘")
    h2 = ll.FrameLearner(random.Random(1))
    h2.restore(h.snapshot())
    results.append(check(f"다시 켜도 그대로({g.current(b) == a and g.values[a]['찾아보기'] == f.values[a]['찾아보기']}), 예전 기억의 두 말투를 "
                         f"한 번만 모음: '{joined}' 찾기 {h.values[joined]['찾아보기']}, 또 켜도 {h2.values[joined]['찾아보기']}",
                         g.current(b) == a and g.values[a]["찾아보기"] == f.values[a]["찾아보기"]
                         and joined == "_ 파 ~일 열어줘" and h.values[joined]["찾아보기"] == [6.0, 1.0]
                         and h2.values[joined]["찾아보기"] == [6.0, 1.0] and "_ 파일 열어줘" not in h.values))

    # 4. 엔진
    import baby
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(5)
        bb = baby.Baby()
        bb.live(20)
        env = bb._env
        m, fl = bb._language()
        fr = fl.frame_of(m.segments("사과 찾아줘"), "사과")
        for t in range(3):
            fl.update(fr, "찾아보기", True, t)
        bb.pending_utterance = {"frame": fr, "word": "사과", "option": "찾아보기", "tick": bb.lived,
                                "text": "사과 찾아줘", "source": "simulation"}
        bb.current_goal = {"word": "사과", "since": bb.lived, "from": "simulation", "frame": fr}
        for w in ("찾아", "켜", "열어", "말해", "보여"):           # 끝부분 '줘'를 알게 됨(여러 말 뒤에 붙어 봄)
            m.observe(w)
            m.observe(w + "줘")
        new_split = m.segments("배 찾아줘")
        # '배'는 사전에서 본 적 있는 것(아는 것) — 가리킨 것·같이 보는 것·아는 것이 아닌 말은 붙잡지 않으므로(진행기록 143)
        bb._maps()["seen"].setdefault("사전:결과", {})["배"] = [1, 0]
        pend_frame = None
        got = bb._hear_utterance("배 찾아줘", "친구", env)      # 다른 사람(친구)이 같은 말을 함
        pend_frame = bb.pending_utterance.get("frame")
        goal_frame = (bb.current_goal or {}).get("frame")
        opt = bb.pending_utterance.get("option")
        gv = bb.growth_view()["말"]["같은 말을 새로 나눠 들었을 때 겪은 것 이어받음"]
        results.append(check(f"엔진: '찾아줘'를 {new_split[1:]}로 나눠 듣자 전에 하던 대로 {opt}, 기다리던 말·하던 일도 새 말투 "
                             f"'{pend_frame}'·'{goal_frame}', 성장 보기 {gv['이어받은 수']}번, 로그 "
                             f"{[l for l in bb.computer_log if '새로 나눠' in l][-1:]}",
                             new_split[1:] == ["찾아", "~줘"] and opt == "찾아보기" and pend_frame == "_ 찾아 ~줘"
                             and goal_frame == "_ 찾아 ~줘" and gv["이어받은 수"] >= 1
                             and any("새로 나눠" in l for l in bb.computer_log)))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
