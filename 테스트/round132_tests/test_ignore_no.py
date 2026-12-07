"""그냥 둔 뒤 반응으로 배우기 시험 — 사람 말에 아무것도 안 하고 그냥 두었는데 그 사람이 '아니야' 하면 그냥 두기가 틀렸다고
배운다(좋다고 하면 맞았다고). 반응이 없거나 새 말이 온 건 지금처럼 맞았는지 모르는 것으로 둔다.

  근거: 어린아이는 어른 말에 행동으로 응하는 쪽으로 자란다(Shatz 1978 — 1;7~2;4 아이들은 돌려 말한 부탁에도 행동으로 응함).
  전에는 그냥 두기는 반응을 받아도 늘 모름으로 셈해서, 찾기·대답이 한 번씩 안 된 말투('_ 켜줘')는 그 뒤로 그냥 두기만
  고르게 되어 실행 부탁을 계속 놓쳤다(132차 씨앗 13 따라가 보기). 1300eb7 네 판: 사람 부탁·물음을 그냥 둔 19번 중
  16번이 '아니야'로 끝났는데 아무것도 못 배움.

  1. 그냥 둔 말에 '아니야' → 그 말투의 그냥 두기가 틀렸다고 배움(비슷한 말투 몫도), 그 말투에서 마지막으로 해 본 게 틀림.
  2. 반응 없이 끝나거나(기다리다 끝) 새 말이 오면 그냥 두기는 모름 그대로.
  3. 그냥 둔 말에 👍(좋다) → 그냥 두기가 맞았다고 배우고 다음에도 그냥 둠(이긴 건 또 함).
  4. 세상: 물음을 그냥 두면 사람이 기다리다 '아니야' → 아기가 그걸 듣고 배움. 자라는 모습에 센 수가 보임.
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
        random.seed(37)
        bb = baby.Baby()
        bb.live(20)
        env = bb._env
        person = env.person
        person.talk_rate = 0.0
        person.AWAY_RATE = 0.0
        if getattr(env, "friend", None) is not None:
            env.friend.VISIT_RATE = 0.0
        m, fl = bb._language()
        titles = sorted(t for t in env.source.titles() if (env.source.page(t) or {}).get("text"))

        def listen(word, text, src="simulation"):
            frame = fl.frame_of(m.segments(text), word)
            bb.current_goal = {}
            bb.pending_utterance = {"frame": frame, "word": word, "option": "ignore", "tick": bb.lived,
                                    "text": text, "source": src}
            return frame

        def ign(frame):
            return list(fl.values[fl.current(frame)]["ignore"])

        # 1. 그냥 둔 말에 '아니야'
        w1 = titles[0]
        f1 = listen(w1, f"{w1} 켜줘")
        b1 = fl._backoff(f1)
        before, before_b = ign(f1), list(fl.values[b1]["ignore"]) if b1 else None
        bb._hear_tone("아니야", False)
        after, after_b = ign(f1), list(fl.values[b1]["ignore"]) if b1 else None
        results.append(check(f"그냥 둔 '{w1} 켜줘'에 '아니야' → 그냥 두기 틀림 {before} → {after}, 비슷한 말투 몫 {before_b} → {after_b}, "
                             f"마지막 {fl.last.get(fl.current(f1))}, 셈 {bb._steps().get('ignore_told')}",
                             after[1] == before[1] + 1 and after[0] == before[0] and fl.last.get(fl.current(f1)) == ["ignore", False]
                             and (b1 is None or after_b[1] == before_b[1] + 1) and bb._steps().get("ignore_told") == 1
                             and not bb.pending_utterance))

        # 2. 반응 없이 끝나거나 새 말이 오면 모름 그대로
        w2 = titles[1]
        f2 = listen(w2, f"{w2} 얘기 들었어")
        before2 = ign(f2)
        fl.update(f2, "ignore", False, bb.lived)               # 기다려도 반응이 없을 때 하는 셈(엔진이 이렇게 부름)
        mid2 = ign(f2)
        f3 = listen(w2, f"{w2} 봤어")
        before3 = ign(f3)
        bb._hear_utterance(f"{titles[2]} 찾아줘", "simulation", env)
        after3 = ign(f3)
        results.append(check(f"반응 없이 끝남 {before2} → {mid2}, "
                             f"새 말이 옴 {before3} → {after3}: 그냥 두기는 모름 그대로",
                             mid2 == before2 and after3 == before3))

        # 3. 그냥 둔 말에 👍
        w4 = titles[3]
        f4 = listen(w4, f"{w4} 좋다", src="human")
        before4 = ign(f4)
        r = bb.feedback(True)
        after4 = ign(f4)
        pick = fl.choose(f4)
        results.append(check(f"그냥 둔 '{w4} 좋다'에 👍 {r.get('applied')} → 그냥 두기 맞음 {before4} → {after4}, 다음에도 '{pick}'",
                             after4[0] == before4[0] + 1 and pick == "ignore"))

        # 4. 세상: 물음을 그냥 두면 사람이 기다리다 '아니야' → 배움
        w5 = titles[4]
        q5 = f"{w5} 알아?"
        f5 = listen(w5, q5)
        person.pending = {"intent": "question", "word": w5, "age": person.QUESTION_PATIENCE - 1}
        person.seeking = None
        person.away = 0
        before5 = ign(f5)
        told_before = bb._steps().get("ignore_told", 0)
        for _ in range(3):
            if person.pending is None:
                break
            bb.live(1)
        after5 = ign(f5)
        view = bb._step_view()
        key = "그냥 뒀는데 '아니'라고 함(그냥 두기가 틀림)"
        results.append(check(f"세상: 물음을 그냥 둠 → 사람이 기다리다 '아니야' → 그냥 두기 틀림 {before5} → {after5}, "
                             f"자라는 모습 {view.get(key)}",
                             after5[1] == before5[1] + 1 and bb._steps().get("ignore_told", 0) == told_before + 1
                             and view.get(key) == told_before + 1))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
