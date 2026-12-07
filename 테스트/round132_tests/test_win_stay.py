"""할 일에 말로 대답하지 않기 시험 — 맞았던 건 또 하고, 찾다가 못 끝낸 걸 '찾기가 틀렸다'로 배우지 않는다.

  근거: 아이는 맞았던 생각은 그대로 두고 틀렸을 때만 다른 걸 골라 본다(win-stay, lose-sample — Bonawitz 외 2014).
  전에는 '찾아 줘'에 찾기가 여러 번 맞았어도 해 본 적 없는 '말로 대답'을 가끔 골라 봤고(부탁 267번 중 16번),
  찾다가 시간이 다 돼 사람이 그만둔 것도 '찾기를 고른 게 틀렸다'로 배웠다.

  1. 그 말투에서 마지막으로 한 찾기가 맞았으면 200번 다 찾기(전 방식은 같은 셈으로도 가끔 다른 걸 고름).
  2. 마지막 게 틀렸으면 겪은 만큼 골라 봄(다른 것도 나옴).
  3. 저장했다 다시 켜도 그대로, 예전 기억(마지막 것 없음)은 겪은 기록에서 찾아 채움.
  4. 엔진: 찾기가 맞다는 걸 여러 번 겪은 말투에서 오래 찾다가 '아니'를 들으면 못 끝낸 것으로 봄(그 말투의 셈은 그대로,
     목표는 끝남). 금방 '아니'면, 그 사이 내가 말을 했으면, 찾기를 아직 잘 모르면 전처럼 '틀림'으로 셈.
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

    # 1. 이긴 건 또 함
    f = ll.FrameLearner(random.Random(5))
    frame = "_ 파일 열어줘"
    for _ in range(4):
        f.update(frame, "find", True, 1)
    picks = [f.choose(frame) for _ in range(200)]
    old = ll.FrameLearner(random.Random(5))
    old.values[frame] = {o: list(v) for o, v in f.values[frame].items()}
    old_picks = []
    for _ in range(200):
        c = old._counts(frame)
        s = {o: old.rng.betavariate(c[o][0], c[o][1]) for o in ll.OPTIONS}
        old_picks.append(max(s, key=s.get))
    results.append(check(f"마지막 찾기가 맞았으면 200번 다 찾기({picks.count('find')}), "
                         f"전 방식(같은 셈)은 다른 것도 고름({200 - old_picks.count('find')}번)",
                         picks.count("find") == 200 and old_picks.count("find") < 200))

    # 2. 진 뒤엔 골라 봄
    f.update(frame, "find", False, 2)
    after_loss = [f.choose(frame) for _ in range(200)]
    results.append(check(f"마지막 게 틀렸으면 겪은 만큼 골라 봄(찾기 {after_loss.count('find')}, "
                         f"다른 것 {200 - after_loss.count('find')})",
                         0 < after_loss.count("find") < 200))

    # 3. 저장·다시 켜기
    f.update(frame, "find", True, 3)
    g = ll.FrameLearner(random.Random(1))
    g.restore(f.snapshot())
    snap = f.snapshot()
    snap.pop("last")
    h = ll.FrameLearner(random.Random(1))
    h.restore(snap)
    results.append(check(f"다시 켜도 그대로 {g.last.get(frame)}, 예전 기억은 기록에서 채움 {h.last.get(frame)}",
                         g.last.get(frame) == ["find", True] and h.last.get(frame) == ["find", True]))

    # 4. 엔진: 찾다가 못 끝냄
    import baby
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        baby.set_setting("world", "computer")
        random.seed(61)
        bb = baby.Baby()
        bb.live(30)
        m, fl = bb._language()
        fr = "_ 좀 보여줘"
        fl.values[fr] = {"find": [6.0, 2.0], "answer": [1.0, 1.0], "ignore": [1.0, 2.0]}   # 찾기 맞음 5, 틀림 1

        def try_once(age, spoke=False, counts=None):
            if counts:
                fl.values[fr] = {o: list(v) for o, v in counts.items()}
            before = [list(fl.values[fr]["find"])]
            bb.pending_utterance = {"frame": fr, "word": "동물", "option": "find", "tick": bb.lived - age,
                                    "text": "동물 좀 보여줘", "source": "simulation"}
            bb.current_goal = {"word": "동물", "since": bb.lived - age, "from": "simulation", "frame": fr}
            bb._spoke_tick = (bb.lived - 1) if spoke else -100
            bb._hear_tone("됐어", False)
            return before[0], list(fl.values[fr]["find"]), bb.current_goal

        base = {"find": [6.0, 2.0], "answer": [1.0, 1.0], "ignore": [1.0, 2.0]}
        b1, a1, goal1 = try_once(20, counts=base)
        b2, a2, _ = try_once(4, counts=base)
        b3, a3, _ = try_once(20, spoke=True, counts=base)
        weak = {"find": [2.0, 2.0], "answer": [1.0, 1.0], "ignore": [1.0, 2.0]}
        b4, a4, _ = try_once(20, counts=weak)
        scr = bb._env.screen                          # 그걸 열어 보여 주고 있던 중
        keep = (scr.kind, scr.title, getattr(scr, "source", None))
        scr.kind, scr.title, scr.source = "file", "동물.txt", "file:내파일/동물.txt"
        # 앞서 산 30걸음 동안 같은 말투로 '아님'을 겪었을 수 있어서(파이썬 판마다 걸음이 달라짐) 늘어난 수로 본다
        nt_before = dict(fl.not_targets.get(fr) or {})
        b5, a5, _ = try_once(20, counts=base)
        nt = {k: v - nt_before.get(k, 0) for k, v in (fl.not_targets.get(fr) or {}).items() if v != nt_before.get(k, 0)}
        scr.kind, scr.title, scr.source = keep
        view = bb._step_view()
        results.append(check(f"엔진: 그걸 열어 보여 주던 중의 '아니'는 못 끝낸 게 아님 {b5}→{a5}, 그 화면이 아니라고 배움 {nt}",
                             a5[1] == b5[1] + 1 and nt.get("file") == 1))
        results.append(check(f"엔진: 오래 찾다 '아니' → 셈 그대로 {b1}→{a1}·목표 끝남({not goal1}), "
                             f"금방 '아니' {b2}→{a2}, 말한 뒤 {b3}→{a3}, 찾기를 아직 모름 {b4}→{a4}, "
                             f"성장 보기 {view.get('찾다가 못 끝냄(찾기를 고른 건 맞음)')}",
                             a1 == b1 and not goal1 and a2[1] == b2[1] + 1 and a3[1] == b3[1] + 1
                             and a4[1] == b4[1] + 1 and view.get("찾다가 못 끝냄(찾기를 고른 건 맞음)") == 1))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
