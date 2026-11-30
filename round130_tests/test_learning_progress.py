"""배움이 느는 곳 고르기(learning_progress.py) 시험.

  1. 틀린 정도가 줄고 있는 곳(느는 중)에 가장 끌린다.
  2. 다 아는 곳(뻔함), 해도 안 느는 곳(너무 어려움)에는 끌리지 않는다. 아직 모르는 곳은 조금 끌린다.
  3. 엔진: 예측이 틀린 정도를 그 곳(무리·화면)에 적고, 화면에서 무엇을 볼지 고를 때 느는 곳의 말에 더 끌린다.
  4. 저장 후에도 그대로, 성장 보기에 '배움이 느는 곳'.
"""
import pathlib
import random
import tempfile

import learning_progress as lp


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


def main():
    results = []
    m = lp.LearningProgress()
    for i in range(40):
        m.record("느는 곳", 0.9 - i * 0.02)        # 점점 덜 틀림
        m.record("뻔한 곳", 0.02)                   # 늘 맞힘
        m.record("어려운 곳", 0.95)                 # 늘 틀림
    for i in range(3):
        m.record("새 곳", 0.5)
    results.append(check("느는 곳에 가장 끌림", m.pull("느는 곳") > m.pull("새 곳") > 0
                         and m.pull("느는 곳") > m.pull("뻔한 곳") and m.pull("느는 곳") > m.pull("어려운 곳")))
    results.append(check("뻔한 곳·안 느는 곳은 안 끌림, 아직 모르는 곳은 조금", m.pull("뻔한 곳") == 0.0
                         and m.pull("어려운 곳") == 0.0 and m.pull("새 곳") == lp.NOVEL))
    states = {r["곳"]: r["상태"] for r in m.view(10)}
    results.append(check("보기: 상태 이름", states == {"느는 곳": "느는 중", "뻔한 곳": "다 앎(뻔함)", "어려운 곳": "안 늚",
                                                    "새 곳": "아직 모름"}))
    m2 = lp.LearningProgress()
    m2.restore(m.snapshot())
    results.append(check("저장·되살리기", m2.errors == m.errors))

    import baby
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        baby.set_setting("world", "computer")
        random.seed(19)
        b = baby.Baby()
        b.live(30)
        results.append(check("엔진: 살면서 곳마다 틀린 정도를 적음", sum(len(v) for v in b._lp().errors.values()) >= 10))
        c = b._concepts()
        c.groups = {"무리1": {"members": ["개", "고양이"], "shared": [], "name": "동물"},
                    "무리2": {"members": ["버스", "기차"], "shared": [], "name": "탈것"}}
        c.member_of = {"개": "무리1", "고양이": "무리1", "버스": "무리2", "기차": "무리2"}
        b._lp().errors["무리:동물"] = [0.9 - i * 0.02 for i in range(40)]
        b._lp().errors["무리:탈것"] = [0.02] * 40
        env = b._active_world()
        interest = b._computer_interest(env)
        b.curiosity["고양이"] = 1
        b.curiosity["기차"] = 1
        results.append(check("엔진: 느는 곳(동물)의 말에 더 끌림", interest("고양이") > interest("기차")))
        b.save()
        b._close_long_memory()
        c2 = baby.Baby()
        c2.load_recovering()
        results.append(check("엔진: 저장 후에도 그대로, 성장 보기에 '배움이 느는 곳'",
                             c2._lp().errors == b._lp().errors and "배움이 느는 곳" in c2.growth_view()))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
