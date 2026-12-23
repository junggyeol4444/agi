"""들은 말에 반응하기 시험(2026-12-08 사용자가 정한 방향 — 정해 둔 '찾기·대답·그냥 듣기' 없이 겪은 결과로).

  1. 반응은 몸 동작·말·찾아보기·그냥이고 정해 둔 셋은 없음. 예전 기억(찾기·대답·그냥 듣기)은 옮김.
  2. 처음엔 '찾아보기'를 고를 수 없음. 좋아할 때 그 낱말이 화면에 떠 있었으면 그 말투에 '찾아보기'가 생김(알아챔).
  3. 한 사람과 주고받는 동안 한 반응들에 반응(좋다·아니다)을 나눠 줌 — 다시 짜기 ③(12-14)부터는 사람이 곧바로 이야기를
     이어 받아 준 차례는 그때 좋음으로 셈하고, 끝의 좋다·아니다는 아직 결과를 못 받은 차례에만. 반응이 없으면 '그냥'만
     빼고 아님으로.
  4. 알려 줌은 좋다·아니다가 아님 — ③부터 내 차례 바로 뒤에 알려 준 건 받아 준 것(그 차례만 좋음 하나), 남은 건 셈 안 함.
     들은 말은 모두 그 낱말에 대해 들은 것으로 남음('말:들은 것'이 생김).
  5. 할 일 부탁에 '몰라' → 시뮬 사람이 직접 해 보임(찾기·누르기) → 아기는 보고 그 말투에 그 동작·찾아보기를 배움.
  6. 그냥 한 말을 되물으면 뜻을 알려 줌. 물음에 '몰라'면 (정해 둔 비율로) 같이 찾아서 그 글을 보여 주며 알려 줌.
  7. 스스로 말 걸 때 무엇을 칠지도 대답이 왔나로 배움.
"""
import pathlib
import random
import tempfile

import language_learning as ll


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


def main():
    results = []
    # 1
    f = ll.FrameLearner(random.Random(1))
    results.append(check(f"반응 {len(ll.OPTIONS)}가지(몸 {len(ll.BODY)}·말 {len(ll.SAYS)}·찾아보기·그냥), 정해 둔 셋 없음",
                         set(ll.BODY) | set(ll.SAYS) | {ll.SEEK, ll.JUST} == set(ll.OPTIONS)
                         and not {"find", "answer", "ignore"} & set(ll.OPTIONS)))
    old = {"values": {"_ 찾아 ~줘": {"find": [5.0, 1.0], "answer": [1.0, 3.0], "ignore": [1.0, 2.0]}},
           "last": {"_ 찾아 ~줘": ["find", True]}}
    g = ll.FrameLearner(random.Random(2))
    g.restore(old)
    results.append(check("예전 기억 옮김: 찾기 → 찾아보기, 대답 → 말:읽은 것, 마지막 것도",
                         g.values["_ 찾아 ~줘"][ll.SEEK] == [5.0, 1.0] and g.values["_ 찾아 ~줘"][ll.SAY_READ] == [1.0, 3.0]
                         and g.last["_ 찾아 ~줘"] == [ll.SEEK, True]))

    import baby
    import computer_world as cw
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(17)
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
        w1, w2, w3, w4 = titles[:4]
        m.add_names(titles[:4])
        # 아기가 사전에서 본 적 있는 낱말로 함 — 가리킨 것·같이 보는 것·아는 것이 아닌 말은 붙잡지 않음(진행기록 143)
        bb._maps()["seen"].setdefault("사전:결과", {}).update({t: [1, 0] for t in titles[:4]})

        # 2. 처음엔 찾아보기 없음 → 화면에 그 낱말이 떠 있을 때 좋아함 → 생김
        bb._hear_utterance(f"{w1} 찾아줘", "simulation", env)
        fr = bb.pending_utterance["frame"]
        first_allowed = bb._responses_for(w1, fr)
        env.screen = cw.Screen("page", w1, [w1], set(), source=f"page:{w1}")
        bb._hear_tone("잘했어", True)
        results.append(check(f"처음엔 찾아보기 없음({ll.SEEK in first_allowed}) → 그 낱말이 떠 있을 때 좋아함 → 생김"
                             f"({ll.SEEK in bb._responses_for(w2, fr)}), 보여 줄 화면 '{fl.target_kind(fr)}'",
                             ll.SEEK not in first_allowed and ll.SEEK in bb._responses_for(w2, fr)
                             and fl.target_kind(fr) == "page" and not bb.pending_utterance))

        # 3. 주고받는 동안 한 반응에 다 나눠 줌 / 반응 없으면 그냥 빼고 아님
        env.screen = env._home()
        fl.last.clear()
        bb._hear_utterance(f"{w2} 뭐야?", "simulation", env)
        bb._hear_utterance(f"{w2} 몰라?", "simulation", env)
        did = [list(d) for d in bb.pending_utterance.get("did") or []]
        before = {(a, o): list(fl.values[a].get(o, ll._PRIOR[o])) for a, o in did}
        credited = bb.pending_utterance.get("credited")
        bb._hear_tone("아니야", False)
        after = {(a, o): list(fl.values[a].get(o, ll._PRIOR[o])) for a, o in did}
        k1, k2 = tuple(did[0]), tuple(did[1])
        # 첫 차례: 사람이 곧바로 이야기를 이어 받아 줌(③) → 이미 좋음으로 셈, 끝의 '아니야'는 안 받음.
        # 둘째 차례: 결과를 못 받은 채 '아니야'로 끝남 → 아님 하나. (같은 말투·반응이면 둘 다 그 칸에 들어감)
        ok3 = (len(did) == 2 and credited == 1
               and (after[k2][1] == before[k2][1] + 1)
               and (k1 == k2 or (after[k1][0] == before[k1][0] and after[k1][1] == before[k1][1])))
        results.append(check(f"주고받은 반응 {len(did)}개 {did}: 곧바로 받아 준 첫 차례는 끝의 '아님'을 안 받고(받은 표시 {credited}), "
                             f"못 받은 둘째만 '아님' 하나", ok3))
        bb._hear_utterance(f"{w3} 있잖아", "simulation", env)
        d3 = list(bb.pending_utterance["did"][0])
        b3 = list(fl.values[d3[0]].get(d3[1], ll._PRIOR[d3[1]]))
        bb.lived += bb.UTTERANCE_PATIENCE + 1
        bb._after_computer_step(env, "wait")
        a3 = list(fl.values[d3[0]].get(d3[1], ll._PRIOR[d3[1]]))
        results.append(check(f"반응이 없으면 '그냥'은 모름, 다른 반응은 아님: {d3[1]} {b3} → {a3}",
                             not bb.pending_utterance
                             and ((a3 == b3) if d3[1] == ll.JUST else (a3[1] == b3[1] + 1))))

        # 4. 늦게 알려 주면 받아 준 게 아님(그 자리에서 안 통한 것으로 셈 — 진행기록 146, 전엔 주고받음이 끝날 때까지 셈 안 함),
        #    바로 뒤에 알려 주면 받아 줌, 들은 말은 모두 남음. 알려 주는 말도 그냥
        #    사람 말로 들음(진행기록 142 — 전엔 세상이 붙인 '알려 줌' 표시로 따로 들었다)
        bb._hear_utterance(f"{w4} 뭐야?", "simulation", env)
        bb.pending_utterance["did"][-1][1] = ll.SAY_DUNNO   # 아기가 '몰라'라고 함 — 가짜 부모는 그 뒤에 알려 줌
        d4 = [list(d) for d in bb.pending_utterance["did"]]
        v4 = {tuple(d): list(fl.values[d[0]].get(d[1], ll._PRIOR[d[1]])) for d in d4}
        bb.lived += bb.UPTAKE_STEPS + 1                     # 늦게 알려 줌: 받아 준 게 아님 → 그 자리에서 아님 하나
        bb._hear_utterance(f"{w4}는 이런 거야", "simulation", env)
        same = all((list(fl.values[a].get(o, ll._PRIOR[o])) == v) if o == ll.JUST
                   else list(fl.values[a].get(o, ll._PRIOR[o])) == [v[0], v[1] + 1] for (a, o), v in v4.items())
        kept_late = any(r.get("text") == f"{w4}는 이런 거야" for recs in bb.heard_answers.values() for r in recs)
        bb.pending_utterance = {}                           # 한참 뒤 새로 주고받음
        bb.lived += bb.UTTERANCE_PATIENCE
        bb._hear_utterance(f"{w4} 뭐야?", "simulation", env)
        bb.pending_utterance["did"][-1][1] = ll.SAY_DUNNO
        d4b = list(bb.pending_utterance["did"][0])
        v4b = list(fl.values[d4b[0]].get(d4b[1], ll._PRIOR[d4b[1]]))
        bb._hear_utterance(f"{w4}는 이런 거야", "simulation", env)     # 내 차례 바로 뒤에 알려 줌
        a4b = list(fl.values[d4b[0]].get(d4b[1], ll._PRIOR[d4b[1]]))
        quick = (a4b == v4b) if d4b[1] == ll.JUST else (a4b[0] == v4b[0] + 1 and a4b[1] == v4b[1])
        heard = [r.get("text") for r in bb.heard_answers.get(w4, [])]
        results.append(check(f"늦게 알려 줌은 받아 준 게 아님 — 그 자리에서 아님 하나({same}), 바로 뒤에 알려 줌은 받아 줌({d4b[1]} {v4b} → {a4b}), "
                             f"들은 말 모두 남음({kept_late}) {heard[:3]}, '말:들은 것' 생김",
                             same and quick and kept_late and f"{w4} 뭐야?" in heard and f"{w4}는 이런 거야" in heard
                             and ll.SAY_HEARD in bb._responses_for(w4, fr)))
        bb._end_exchange(None, neutral=True)                 # (다음 확인과 섞이지 않게 이 주고받음은 끝냄)

        # 5. 할 일 부탁에 '몰라' → 해 보임 → 보고 배움('몰라'는 사람이 하는 걸 되풀이해 들은 뒤에야 말함 — 진행기록 135)
        for _ in range(2):
            fl.hear_units(["몰라"])
        fl.last.clear()
        env.screen = env._home()
        person.pending = {"intent": "request", "word": w2, "age": 0}
        bb._hear_utterance(f"{w2} 열어줘", "simulation", env)
        frd = bb.pending_utterance["frame"]
        bb._do_response(ll.SAY_DUNNO, w2, frd, "simulation", env)
        seen, done = [], False
        for _ in range(8):
            bb.live(1)
            if getattr(env, "last_demo", None):
                seen.append(env.last_demo["as"])
            if (env.last_event or {}).get("demo_done"):
                done = True
                break
        ev_ = fl.evidence(frd, ll.SEEK)
        results.append(check(f"'몰라' → 사람이 해 보임 {seen} → 끝({done}), 그 말투에 찾아보기 {ev_}, "
                             f"찾기 칸 {fl.evidence(frd, '몸:찾기 칸')}",
                             done and "search" in seen and ev_[0] >= 1 and fl.evidence(frd, "몸:찾기 칸")[0] >= 1))

        # 6. 그냥 한 말 되묻기 → 뜻 / 물음에 '몰라' → 같이 찾아봄
        sp = cw.SimPerson(env.source, random.Random(3))
        sp.pending = {"intent": "mention", "word": w3, "age": 0}
        sp.hear(f"{w3}?")
        ev = sp.maybe_talk(env._home())
        sp2 = cw.SimPerson(env.source, random.Random(4))
        sp2.DEMO_QUESTION_RATE = 1.0
        sp2.pending = {"intent": "question", "word": w1, "age": 0}
        sp2.hear("몰라")
        ev2 = sp2.maybe_talk(env._home())
        nxt = sp2.demo_next(env._home())
        page_scr = cw.Screen("page", w1, [w1], set(), source=f"page:{w1}")
        ev3 = sp2.maybe_talk(page_scr)
        results.append(check(f"그냥 한 말 되물음 → {ev.get('type')}, 물음에 몰라 → '{ev2.get('text')}' → 사람이 {nxt.get('as')} "
                             f"→ 그 글에서 {ev3.get('type')}(함께 보여 줌 {ev3.get('demo_done')})",
                             ev.get("type") == "teach" and ev.get("word") == w3
                             and ev2.get("text") == "같이 찾아보자" and nxt.get("as") == "search"
                             and ev3.get("type") == "teach" and ev3.get("demo_done")))

        # 7. 스스로 말 걸 때 무엇을 칠지 배움
        text, opt = bb._speak_self(w1)
        bb._said_self = opt
        rec_before = list(fl.values[bb.SELF_TALK].get(opt, ll._PRIOR[opt]))
        env.last_answer = {"word": w1, "text": "그건 이거야", "understood": True, "asked": text}
        env.last_read = {"kind": "answer", "title": w1, "first_chunk": True}
        bb._after_computer_step(env, "ask")
        rec_after = list(fl.values[bb.SELF_TALK].get(opt, ll._PRIOR[opt]))
        results.append(check(f"스스로 말함 '{text}'({opt}) → 대답 옴 → 그 말하기가 통한 것으로 {rec_before} → {rec_after}",
                             opt in ll.SAYS and rec_after[0] == rec_before[0] + 1))

        # 8. 부모 자리(사용자·올라마)에 스스로 쳐서 물으면 대답이 나중에 따로 온다: 그때 그 말하기가 통했나 배움(진행기록 146 —
        #    전엔 대답 화면에 바로 대답하는 세상에서만 배웠다). '(스스로 말함)'은 '덜 해 본 것'엔 안 셈(진행기록 145).
        text8, opt8 = bb._speak_self(w2)
        bb._said_self = opt8
        rec8_before = list(fl.values[bb.SELF_TALK].get(opt8, ll._PRIOR[opt8]))
        tries8 = fl.tries.get(opt8, 0)
        env.last_answer = {"word": w2, "asked": text8, "waiting": True}
        env.last_read = {"kind": "answer", "title": w2, "first_chunk": True}
        bb._after_computer_step(env, "ask")
        waited = w2 in (getattr(bb, "open_questions", None) or {})
        mid = list(fl.values[bb.SELF_TALK].get(opt8, ll._PRIOR[opt8]))
        got = bb.answer_question(w2, "그건 이런 거야", understood=True, who="ollama", save=False)
        rec8_after = list(fl.values[bb.SELF_TALK].get(opt8, ll._PRIOR[opt8]))
        results.append(check(f"부모 자리에 스스로 물음 '{text8}'({opt8}) → 기다림({waited}, 그동안 {mid}) → 대답 옴({got.get('applied')}) "
                             f"→ 그 말하기가 통한 것으로 {rec8_before} → {rec8_after}, 덜 해 본 것 {tries8} → {fl.tries.get(opt8, 0)}",
                             opt8 in ll.SAYS and waited and mid == rec8_before and got.get("applied")
                             and rec8_after[0] == rec8_before[0] + 1 and fl.tries.get(opt8, 0) == tries8))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
