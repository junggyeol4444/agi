"""잠(기억 정리) 시험 — 시뮬 세상, 임시 기억, 인터넷 없음.

  1. 잠은 깨어 있는 동안 겪은 것만 굳힌다(기억이 흐려지지 않으니 그날 겪은 건 같이 굳음 — 2026-12-08부터).
  2. 오래 깨어 있으면 스스로 잔다. 사람이 부탁한 걸 하는 중이면 미룬다.
  3. 자는 동안 다시 묶어 보고(무리), 남겨 둔 수수께끼를 길게 생각해 본다.
  4. 저장 후에도 잠 기록이 그대로, 성장 보기에 '잠'.
"""
import pathlib
import random
import tempfile

import recall_practice as rp


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


def main():
    results = []
    m = rp.RecallPractice(random.Random(1))
    m.learned("어제 것", 0)
    m.learned("약한 것", 900)
    m.learned("또렷한 것", 995)
    out = {w: (a, b) for w, a, b in m.consolidate(800, 1000)}
    results.append(check("깨어 있는 동안 겪은 것만 굳힘", "어제 것" not in out and set(out) == {"약한 것", "또렷한 것"}))
    weak = out["약한 것"][1] / out["약한 것"][0]
    sharp = out["또렷한 것"][1] / out["또렷한 것"][0]
    results.append(check("그날 겪은 건 같이 굳힘(흐려짐 없음)", abs(weak - sharp) < 1e-9 and weak > 1.0))

    import baby
    import computer_world as cw
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        baby.set_setting("world", "computer")
        random.seed(13)
        b = baby.Baby()
        b.live(3)
        env = b._active_world()
        env.person.talk_rate = 0.0
        env.person.pending = None
        src = env.source
        pages = {
            "개": "개는 집에서 기르는 동물이다. 새끼를 낳고 젖을 먹인다.",
            "고양이": "고양이는 집에서 기르는 동물이다. 새끼를 낳고 젖을 먹인다.",
            "소": "소는 풀을 먹는 동물이다. 새끼를 낳고 젖을 먹인다.",
            "게시판": "누군가 적었다 wkh grj udq wr wkh sdun",
            "영어": "the dog ran to the park and the cat sat on the mat. " * 30,
        }
        for t, text in pages.items():
            src.entries[t] = {"definition": text, "category": None}
            src.vocab.add(t)
            src._pages[t] = (cw.split_words(text), set())
            src._index.setdefault(t, set()).add(t)
        b.CONCEPT_REBUILD = 100                      # 깨어 있는 동안에는 다시 묶지 않게(잠에서 묶는지 보려고)
        b.PUZZLE_WORK_PROB = 0.0                     # 깨어 있는 동안에는 수수께끼를 안 풀게
        for t in ["영어", "개", "고양이", "소", "게시판"]:
            env.step("search", query=t)
            b._after_computer_step(env, "search")
            env.focus = t
            env.step("follow")
            b._after_computer_step(env, "follow")
        results.append(check("(준비) 수수께끼를 남김, 아직 무리 없음", b._methods().puzzles and not b._concepts().groups))
        b.sleep_state = {"last": b.lived, "count": 0, "log": []}
        b.SLEEP_AFTER = 30
        b.current_goal = {"word": "고래", "since": b.lived, "from": "human"}
        b.lived += 40
        results.append(check("사람이 부탁한 걸 하는 중이면 잠을 미룸", b._maybe_sleep(b.lived) is None
                             and b.sleep_state["count"] == 0))
        b.current_goal = {}
        before = {w: it["S"] for w, it in b._recall().items.items()}
        rec = b._maybe_sleep(b.lived)
        results.append(check("오래 깨어 있으면 스스로 잠", rec is not None and b.sleep_state["count"] == 1
                             and any("😴 잠" in line for line in b.computer_log)))
        results.append(check("자면서 그날 읽은 것을 굳힘", all(b._recall().items[w]["S"] > before[w] for w in before)))
        results.append(check("자면서 다시 묶어 봄", rec["무리"] >= 1 and rec["새 무리"] >= 1))
        results.append(check("자면서 수수께끼를 길게 생각해 풂", rec["자다가 푼 수수께끼"] >= 1
                             and any("자다가 풂" in line for line in b.computer_log)))
        b.save()
        b._close_long_memory()
        c = baby.Baby()
        c.load_recovering()
        results.append(check("저장 후에도 잠 기록 그대로, 성장 보기에 '잠'", c.sleep_state["count"] == 1
                             and c.growth_view()["잠"]["잔 횟수"] == 1))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
