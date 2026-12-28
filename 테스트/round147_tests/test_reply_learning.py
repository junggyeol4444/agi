"""들은 말에 한 대답을 배우는 길 시험(진행기록 145·146·147).

  1. '덜 해 본 것'(같을 때 가르기)엔 들은 말에 아기가 한 대답만 셈 — 스스로 물음칸에 친 것('(스스로 말함)')은 안 셈.
     저장 이름 'tries_heard', 그 전 기억('tries')은 남은 겪은 기록에서 다시 셈(스스로 말 건 자리는 뺌).
  2. 눈길 간 낱말 바로 앞뒤의 짧은 말투: 짧은 말에서 겪은 것을 긴 말 속에서 알아듣고 빌려 와 대답을 고름.
  3. 들은 말에 대체로 통했던 것: 처음 듣는 말투에선 반반 대신 그 기대로 고름(heard=True일 때만). 스스로 말 건 것은 안 셈.
     그 말투에서 통한 게 있으면 그걸 또 함(이긴 건 또 함). 저장했다 다시 불러와도 남음.
  4. 주고받는 중에 같은 사람이 다시 말했는데 내 차례를 받아 준 게 아니면, 그 차례는 다음 대답을 고르기 전에 안 통한
     것으로 배움 — 그래서 같은 몸 동작을 되풀이하지 않고 다른 것을 해 봄.
"""
import json
import pathlib
import random
import tempfile

import language_learning as ll


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name, flush=True)
    return bool(ok)


def part_learner():
    out = []
    # 1. 덜 해 본 것
    f = ll.FrameLearner(random.Random(1))
    f.update("_ 찾아 ~줘", "몸:읽기", False, 1)
    f.update("(스스로 말함)", ll.SAY_ECHO, True, 2, count_try=False)
    f.update("_ 찾아 ~줘", ll.SAY_ECHO, True, 3)
    snap = json.loads(json.dumps(f.snapshot(), ensure_ascii=False))
    old = dict(snap)
    old.pop("tries_heard")
    old["tries"] = {ll.SAY_ECHO: 99}
    old["history"] = [list(h[:4]) for h in snap["history"]]          # 145 전 기록 모양(들은 말에 한 대답인지 안 적힘)
    g = ll.FrameLearner(random.Random(2))
    g.restore(old)
    out.append(check(f"덜 해 본 것엔 들은 말에 한 대답만: {dict(f.tries)} / 저장 'tries_heard' {'tries_heard' in snap} / "
                     f"그 전 기억은 기록에서 다시 셈 {dict(g.tries)}",
                     f.tries == {"몸:읽기": 1, ll.SAY_ECHO: 1} and "tries_heard" in snap and "tries" not in snap
                     and g.tries == {"몸:읽기": 1, ll.SAY_ECHO: 1}))

    # 2. 바로 앞뒤 짧은 말투
    f = ll.FrameLearner(random.Random(3))
    allowed = [ll.JUST, "몸:읽기", "몸:뒤로", ll.SAY_ECHO]
    for i in range(2):
        f.update("아 _ 같이 보자", ll.SAY_ECHO, True, i)
    long_ = "음 그래 아 _ 같이 놀까 우리 재미있게"
    near = f._near(long_)
    pick_long = f.choose(long_, allowed)
    other = "전혀 다른 말 _ 하나 둘"
    pick_other = f.choose(other, allowed)
    out.append(check(f"긴 말 속 바로 앞뒤 {near} → {pick_long}, 상관없는 긴 말 → {pick_other}",
                     near == [("near", "아 _"), ("near", "_ 같이")] and pick_long == ll.SAY_ECHO
                     and pick_other != ll.SAY_ECHO and f._near("_") == [] and f._near("(스스로 말함)") == []))

    # 3. 들은 말에 대체로 통했던 것
    f = ll.FrameLearner(random.Random(4))
    allowed = [ll.JUST, "몸:읽기", "몸:누르기", "몸:뒤로", ll.SAY_HEARD, ll.SAY_ECHO]
    for i in range(3):
        f.update(f"말 하나 {i} _ 이네", "몸:읽기", False, i)
        f.update(f"말 둘 {i} _ 이야", "몸:누르기", False, i)
        f.update(f"말 셋 {i} _ 구나", "몸:뒤로", False, i)
        f.update(f"말 넷 {i} _ 같아", ll.SAY_ECHO, True, i)
    f.update("(스스로 말함)", ll.SAY_HEARD, True, 9, count_try=False)
    new = "처음 듣는 아주 긴 _ 문장"
    heard_pick = f.choose(new, allowed, heard=True)
    plain_pick = f.choose(new, allowed)
    gen = f.values[f.GENERAL]
    spec = "시계 _ 찾아줘"
    f.update(spec, "몸:읽기", True, 20)
    stay = f.choose(spec, allowed, heard=True)
    r = ll.FrameLearner(random.Random(5))
    r.restore(json.loads(json.dumps(f.snapshot(), ensure_ascii=False)))
    out.append(check(f"처음 듣는 말투: 들은 말이면 {heard_pick}(대체로 통함 {gen[ll.SAY_ECHO]}), 아니면 {plain_pick} / "
                     f"스스로 말 건 것은 안 셈 {gen.get(ll.SAY_HEARD)} / 그 말투에서 통한 건 또 함 {stay} / "
                     f"다시 불러와도 {r.choose(new, allowed, heard=True)}",
                     heard_pick == ll.SAY_ECHO and plain_pick != ll.SAY_ECHO and gen[ll.SAY_ECHO] == [4.0, 1.0]
                     and gen.get(ll.SAY_HEARD, list(ll._PRIOR[ll.SAY_HEARD])) == list(ll._PRIOR[ll.SAY_HEARD])
                     and stay == "몸:읽기" and r.choose(new, allowed, heard=True) == ll.SAY_ECHO))
    return out


def part_baby():
    out = []
    import baby
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(23)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        person = env.person
        person.talk_rate = 0.0
        person.AWAY_RATE = 0.0
        if getattr(env, "friend", None) is not None:
            env.friend.VISIT_RATE = 0.0
        m, fl = bb._language()
        titles = sorted(t for t in env.source.titles() if len(t) >= 2 and (env.source.page(t) or {}).get("text"))
        w, w2 = titles[:2]
        m.add_names([w, w2])
        bb._maps()["seen"].setdefault("사전:결과", {}).update({w: [1, 0], w2: [1, 0]})   # 본 적 있는 낱말(진행기록 143)
        bb.pending_utterance = {}
        bb._hear_utterance(f"{w} 좀 봐 봐", "simulation", env)
        first = list(bb.pending_utterance["did"][0])
        before = list(fl.values[first[0]].get(first[1], ll._PRIOR[first[1]]))
        seen_at_choice = {}
        real_choose = fl.choose

        def spy(frame, allowed=ll.OPTIONS, **kw):
            seen_at_choice["v"] = list(fl.values[first[0]].get(first[1], ll._PRIOR[first[1]]))
            return real_choose(frame, allowed, **kw)

        fl.choose = spy
        bb.lived += bb.UPTAKE_STEPS + 3                 # 같은 사람이 조금 뒤에 다른 말을 함(받아 준 게 아님)
        bb._hear_utterance(f"여기 {w2} 있네", "simulation", env)
        fl.choose = real_choose
        did = [list(d) for d in bb.pending_utterance.get("did") or []]
        after = list(fl.values[first[0]].get(first[1], ll._PRIOR[first[1]]))
        judged = first[1] == ll.JUST or after == [before[0], before[1] + 1]
        out.append(check(f"같은 사람이 다시 말함(받아 준 게 아님): 앞 차례 {first[1]} {before} → 고르기 전에 이미 "
                         f"{seen_at_choice.get('v')} → {after}, 받은 표시 {bb.pending_utterance.get('credited')}, 다음 대답 {did[-1][1]}",
                         len(did) == 2 and judged and seen_at_choice.get("v") == after
                         and bb.pending_utterance.get("credited") == 1
                         and (first[1] == ll.JUST or did[-1][1] != first[1] or did[-1][0] != first[0])))
    return out


def main():
    results = part_learner() + part_baby()
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
