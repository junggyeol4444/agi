"""주고받기 시험 — 다시 짜기 ③(2026-12-14). 아기_성장_조사와_재설계안.txt 3-1.

보호자(시험용 가짜 부모 SimPerson — 환경):
  1. 아기가 먼저 말을 걸면 바로 받는다: 알아들을 낱말이 있으면 그 말로 받고 이어서 기다림('사과야'처럼 끝이 붙어도),
     없으면 "뭐라고?"(되묻기). 말을 안 하는 사람(talk_rate 0)은 그대로 조용.
  2. 물음에 무슨 말인지 모를 대답이 오면 한 번 되묻고 그대로 기다림. 대답이 오면 맞아/아니야 뒤에 그 뜻을 말해 주고
     이어서 기다림(채점으로 끝내지 않음). 틀린 대답에도 아니야 뒤에 뜻을 말해 줌.
  3. 이야기하던 그것을 아기가 찾아 보이면 곧바로 받아 주고(한 번) 다시 기다림 — 아기에게 다음 차례.
  4. 그냥 한 말에 아기가 딴 얘기로 받으면 그 얘기로 받음.
  4b. 같이 보기(③ 뒷부분): 먼저 말을 꺼낼 때(그냥 말·물음) 아기가 보고 있는 것으로(FOLLOW_IN), 할 일이 없을 때 아기가 새로
     연 것·새로 고른 것에 이름을 붙여 줌(LABEL_RATE) — 같은 걸 또 고른 건 아님, 비율 0이면 안 함.
아기:
  5. _take_turn(알게 되면 한 번 더 말하기)이 없음.
  6. 내 차례 바로 뒤(2걸음 안)에 그 사람이 하던 이야기를 이어 말하면 내 차례는 통한 것으로 배움(받아 줌). 끝날 때 다시
     안 셈. 늦게 오거나(3걸음 넘어) 딴 얘기면 받아 줌이 아님. 내 차례 바로 뒤에 알려 준 것도 받아 줌.
  7. 함께 살려 보기(가짜 부모, 인터넷 없이): 받아 주는 말·되묻기가 실제로 오가고, 받아 준 차례가 셈해짐.
"""
import random

import computer_world as cw


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


ENTRIES = [{"word": "사과", "definition": "사과나무의 열매."}, {"word": "배", "definition": "배나무의 열매."},
           {"word": "바다", "definition": "짠물이 넓게 있는 곳."}]
HOME = cw.Screen("home", "바탕화면", ["내파일", "사전.exe"], {"내파일", "사전.exe"})


def person(talk_rate=0.2):
    return cw.SimPerson(cw.SimSource(ENTRIES), random.Random(1), talk_rate=talk_rate, wrong_rate=0.0, unknown_rate=0.0)


def reply_texts(w):
    return {f(w) for f in cw.REPLY_SAYINGS}


def part_person():
    out = []
    p = person()
    p.hear("사과")
    e1 = p.maybe_talk(HOME)
    pend1 = dict(p.pending or {})
    p.pending = None
    p.hear("사과야")
    e2 = p.maybe_talk(HOME)
    p.pending = None
    p.hear("뾰로롱")
    e3 = p.maybe_talk(HOME)
    q = person(talk_rate=0)
    q.hear("사과")
    e4 = q.maybe_talk(HOME)
    out.append(check(f"아기가 먼저 건 말: '사과' → '{(e1 or {}).get('text')}'(이어서 기다림 {pend1.get('intent')}·{pend1.get('word')}), "
                     f"'사과야' → '{(e2 or {}).get('text')}', '뾰로롱' → '{(e3 or {}).get('text')}', 말 안 하는 사람 → {e4}",
                     (e1 or {}).get("text") in reply_texts("사과") and pend1.get("intent") == "mention"
                     and pend1.get("word") == "사과" and (e2 or {}).get("text") in reply_texts("사과")
                     and (e3 or {}).get("text") == "뭐라고?" and p.pending is None and e4 is None))
    # 물음: 모를 말 → 되묻기(한 번) → 맞는 대답 → 맞아 + 뜻 + 이어서 기다림
    p = person()
    p.pending = {"intent": "question", "word": "사과", "age": 0}
    p.hear("뾰로롱")
    r1 = p.maybe_talk(HOME)
    kept = dict(p.pending or {})
    p.hear("사과나무의 열매.")
    r2 = p.maybe_talk(HOME) or {}
    after = dict(p.pending or {})
    out.append(check(f"물음: 모를 대답 → '{(r1 or {}).get('text')}'(물음 그대로 {kept.get('intent')}), 맞는 대답 → "
                     f"{r2.get('type')} {r2.get('good')} + 뜻 '{r2.get('expand')}', 이어서 기다림 {after.get('intent')}·{after.get('word')}",
                     (r1 or {}).get("text") == "뭐라고?" and kept.get("intent") == "question" and kept.get("repaired")
                     and r2.get("type") == "tone" and r2.get("good") is True and r2.get("expand") == "사과나무의 열매."
                     and after.get("intent") == "mention" and after.get("word") == "사과"))
    p = person()
    p.pending = {"intent": "question", "word": "사과", "age": 0}
    p.hear("바다")                                   # 알아듣는 말인데 틀림 → 되묻지 않고 아니야 + 뜻
    r3 = p.maybe_talk(HOME) or {}
    out.append(check(f"틀린 대답: {r3.get('type')} {r3.get('good')} + 뜻 '{r3.get('expand')}', 이어서 기다림 {(p.pending or {}).get('intent')}",
                     r3.get("type") == "tone" and r3.get("good") is False and r3.get("expand") == "사과나무의 열매."
                     and (p.pending or {}).get("intent") == "mention"))
    # 찾아 보이면 곧바로 받아 주고(한 번) 다시 기다림
    p = person()
    p.pending = {"intent": "question", "word": "배", "age": 5}
    page = cw.Screen("page", "배", ["배", "배나무의", "열매."], set(), source="dict", text="배나무의 열매.")
    f1 = p.maybe_talk(page) or {}
    age = (p.pending or {}).get("age")
    f2 = p.maybe_talk(page)
    out.append(check(f"찾아 보임: '{f1.get('text')}'(기다림 다시 {age}), 같은 화면 또 → {f2}",
                     f1.get("text") in {f("배") for f in cw.FOUND_SAYINGS} and age == 0 and f2 is None
                     and (p.pending or {}).get("intent") == "question"))
    # 그냥 한 말에 딴 얘기로 받음
    p = person()
    p.pending = {"intent": "mention", "word": "사과", "age": 0}
    p.hear("바다")
    m1 = p.maybe_talk(HOME) or {}
    out.append(check(f"그냥 한 말에 딴 얘기: '{m1.get('text')}' → 이어서 {(p.pending or {}).get('word')}",
                     m1.get("text") in reply_texts("바다") and (p.pending or {}).get("word") == "바다"))
    return out


def part_follow():
    out = []
    page = cw.Screen("page", "사과", ["사과", "사과나무의", "열매."], set(), source="dict", text="사과나무의 열매.")
    talked = []
    for i in range(40):
        p = cw.SimPerson(cw.SimSource(ENTRIES), random.Random(i), talk_rate=1.0, wrong_rate=0.0, unknown_rate=0.0)
        p.FOLLOW_IN, p.LABEL_RATE = 1.0, 0.0
        ev = p.maybe_talk(page)
        if ev and (p.pending or {}).get("intent") in ("mention", "question"):
            talked.append(((p.pending or {}).get("word"), ev.get("text")))
    labels = {f("사과") for f in cw.LABEL_SAYINGS} | {f("사과") for f in cw.QUESTION_SAYINGS}
    out.append(check(f"먼저 말 꺼낼 때 보고 있는 것으로: {len(talked)}번 모두 '사과'({talked[:3]})",
                     talked and all(w == "사과" and t in labels for w, t in talked)))
    quiet = 1e-9                                       # 먼저 말을 꺼내는 일은 거의 없게(이름 붙이기만 보려고)
    p = cw.SimPerson(cw.SimSource(ENTRIES), random.Random(2), talk_rate=quiet, wrong_rate=0.0, unknown_rate=0.0)
    p.LABEL_RATE = 1.0
    p.saw_baby = {"action": "follow", "effect": "new", "selected": None}
    pg = cw.Screen("page", "배", ["배", "배나무의", "열매."], set(), source="dict", text="배나무의 열매.")
    l1 = p.maybe_talk(pg) or {}
    pend1 = dict(p.pending or {})
    p.pending = None
    home = cw.Screen("home", "바탕화면", ["내파일", "사과.txt"], {"내파일", "사과.txt"})
    p.saw_baby = {"action": "follow", "effect": "same", "selected": "사과.txt"}
    l2 = p.maybe_talk(home) or {}
    p.pending = None
    l3 = p.maybe_talk(home)                             # 같은 걸 그대로 골라 둔 채: 새로 고른 게 아님
    q = cw.SimPerson(cw.SimSource(ENTRIES), random.Random(2), talk_rate=quiet, wrong_rate=0.0, unknown_rate=0.0)
    q.LABEL_RATE = 0.0
    q.saw_baby = {"action": "follow", "effect": "new", "selected": None}
    l4 = q.maybe_talk(pg)
    out.append(check(f"이름 붙여 주기: 새로 연 '배' → '{l1.get('text')}'(이어서 기다림 {pend1.get('word')}), 새로 고른 '사과.txt' → "
                     f"'{l2.get('text')}', 그대로 골라 둔 채 → {l3}, 비율 0 → {l4}",
                     l1.get("text") in {f("배") for f in cw.LABEL_SAYINGS} and pend1.get("word") == "배"
                     and l2.get("text") in {f("사과") for f in cw.LABEL_SAYINGS} and l3 is None and l4 is None))
    return out


def part_baby():
    import baby
    import language_learning as ll
    out = []
    b = baby.reset_baby()
    env = b._active_world()
    # 아기가 사전에서 본 적 있는 낱말로 함 — 가리킨 것·같이 보는 것·아는 것이 아닌 말은 붙잡지 않음(진행기록 143)
    b._maps()["seen"].setdefault("사전:결과", {}).update({t: [1, 0] for t in ("사과", "바다", "배")})
    out.append(check(f"아기에 _take_turn 없음: {not hasattr(b, '_take_turn')}", not hasattr(b, "_take_turn")))
    f = b._language()[1]
    orig_choose = f.choose
    f.choose = lambda frame, allowed=ll.OPTIONS, **kw: ll.SAY_ECHO if ll.SAY_ECHO in allowed else orig_choose(frame, allowed, **kw)
    try:
        def first_turn():
            b.pending_utterance = {}
            b._hear_utterance("사과 봤어", "simulation", env)
            pend = b.pending_utterance
            return pend, pend["did"][0][0], pend["did"][0][1]

        def wins(frame, opt):                          # 그 말투·반응이 좋았던 것으로 배운 횟수(배운 기록에서)
            return sum(1 for h in f.history if h[1] == f.current(frame) and h[2] == opt and h[3])

        def losses(frame, opt):
            return sum(1 for h in f.history if h[1] == f.current(frame) and h[2] == opt and not h[3])

        # 곧바로 받아 줌(1걸음 뒤, 같은 이야기)
        pend, frame, opt = first_turn()
        w0, l0 = wins(frame, opt), losses(frame, opt)
        n0 = b._growth()["counts"].get("taken_up", 0)
        b.lived += 1
        b._hear_utterance("응, 사과", "simulation", env)
        w1 = wins(frame, opt)
        credited = b.pending_utterance.get("credited")
        b._end_exchange(None)                         # 그 뒤 반응 없이 끝
        w2, l2 = wins(frame, opt), losses(frame, opt)
        n1 = b._growth()["counts"].get("taken_up", 0)
        out.append(check(f"받아 줌: '{frame}'→{opt} 좋음 {w0}→{w1}, 끝날 때 다시 안 셈(좋음 {w2}·아님 {l0}→{l2}), "
                         f"받은 차례 표시 {credited}, 셈 {n0}→{n1}",
                         w1 == w0 + 1 and w2 == w1 and l2 == l0 and credited == 1 and n1 == n0 + 1))
        # 늦게 옴(3걸음 뒤) → 받아 줌 아님
        pend, frame, opt = first_turn()
        w0 = wins(frame, opt)
        b.lived += 3
        b._hear_utterance("응, 사과", "simulation", env)
        late = wins(frame, opt)
        # 딴 얘기(1걸음 뒤) → 받아 줌 아님
        pend, frame, opt = first_turn()
        w0b = wins(frame, opt)
        b.lived += 1
        b._hear_utterance("바다 봤어", "simulation", env)
        other = wins(frame, opt)
        # 같은 말을 그대로 되풀이(1걸음 뒤) → 받아 줌 아님
        pend, frame, opt = first_turn()
        w0c = wins(frame, opt)
        b.lived += 1
        b._hear_utterance("사과 봤어", "simulation", env)
        same = wins(frame, opt)
        out.append(check(f"받아 줌 아님: 늦게 온 말(3걸음) 좋음 {w0}→{late}, 딴 얘기 {w0b}→{other}, 같은 말 되풀이 {w0c}→{same}",
                         late == w0 and other == w0b and same == w0c))
        # 내가 되물은 바로 뒤에 알려 줌 → 받아 줌. 알려 주는 말도 그냥 사람 말로 들음(진행기록 142): '사과'를 다시 말하지
        # 않아도 내가 물은 바로 뒤에 이어 준 말이라 사과 이야기
        pend, frame, _ = first_turn()
        pend["did"][-1][1] = opt = ll.SAY_ASK              # 아기가 되물음('사과?')
        w0 = wins(frame, opt)
        b.lived += 1
        b._hear_utterance("사과나무의 열매.", "simulation", env)
        taught = wins(frame, opt)
        heard_ = [r.get("text") for r in b.heard_answers.get("사과", [])]
        out.append(check(f"바로 뒤에 알려 줌: 좋음 {w0}→{taught}, 사과에 대해 들은 것으로 남음({'사과나무의 열매.' in heard_}), "
                         f"주고받음은 사과 이야기로 이어짐({(b.pending_utterance or {}).get('word')})",
                         taught == w0 + 1 and "사과나무의 열매." in heard_
                         and (b.pending_utterance or {}).get("word") == "사과"))
    finally:
        f.choose = orig_choose
    return out


def part_live():
    """가짜 부모와 함께 살려 보기: 받아 주는 말·되묻기·찾아 보였을 때 받기가 실제로 오가나."""
    import baby
    out = []
    b = baby.reset_baby()
    env = b._active_world()
    seen = []
    orig = env.person.maybe_talk

    def spy(screen):
        ev = orig(screen)
        if ev:
            seen.append(ev)
        return ev

    env.person.maybe_talk = spy
    b.live(1500)
    texts = [e.get("text") for e in seen if e.get("type") == "utter"]
    names = env.source.all_titles() if hasattr(env.source, "all_titles") else env.source.titles()
    said_back = {fn(w) for fn in cw.REPLY_SAYINGS + cw.FOUND_SAYINGS for w in names}
    replies = [t for t in texts if t in said_back]
    label_set = {fn(w) for fn in cw.LABEL_SAYINGS for w in names}
    labels = [t for t in texts if t in label_set]
    repairs = [t for t in texts if t == "뭐라고?"]
    expands = [e for e in seen if e.get("type") == "tone" and e.get("expand")]
    taken = b._growth()["counts"].get("taken_up", 0)
    out.append(check(f"1500걸음: 사람이 아기 말·한 것을 받아 준 말 {len(replies)}번(예: {replies[:3]}), 이름 붙여 준 말 "
                     f"{len(labels)}번(예: {labels[:3]}), 되묻기 {len(repairs)}번, 맞아/아니야 뒤 뜻 말해 줌 {len(expands)}번, "
                     f"아기가 받아 준 차례로 배운 것 {taken}번",
                     replies and labels and taken > 0))
    return out


def main():
    results = part_person() + part_follow() + part_baby() + part_live()
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
