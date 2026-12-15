"""시키는 말 시험 — 다시 짜기 ④(2026-12-14). 재설계안 3-1 보호자 8, 5장(CDC 이정표: 15개월 손짓+말, 18개월 손짓 없이
한 단계, 30개월 두 단계). 사람(시험용 가짜 부모 SimPerson — 환경)이:

  1. 아기가 지금 보고 있는 것만 시킨다: 단계 1은 가리키며(말에 'point'), 2는 손짓 없이 한 단계, 3은 두 단계
     ("내파일 열고 과일 열어 봐"). 바탕화면에선 사전·메모장은 안 시킴. 시킬 게 안 보이면 안 시킴.
  2. 먼저 말을 꺼낼 때 부탁은 모두 보이는 것으로(사전에서 아무 낱말이나 뽑아 시키지 않음).
  3. 단계는 아기가 해낸 만큼: 귀띔·해 보임 없이 3번 해내면 올리고, 잇달아 3번 못 하면 내림. 다시 켜도 그대로.
  4. '아니야'로 끝내지 않는다: 시킨 걸 하는 대신 말하면 그 말을 받아 주고 부탁은 그대로 기다림, 오래 못 하면 해 보임,
     물음에 대답이 안 오면 알려 줌, 해내면 고마워 뒤에 이어서 기다림.
  5. 폴더를 열어 달라는 부탁: 폴더가 열리면 해낸 것, 길(내파일 → 폴더)을 안다.
  5b. '적어 줘'(⑤ 가짜 부모 쪽): 아기가 메모장에 낱말을 제대로 친 걸 본 뒤에만 시킴(끄적인 건 아님). 낱말은 지금 보이는
     것이나 아기가 친 것에서. 다시 켜도 기억.
아기:
  6. 가리키며 말하면 눈길이 가리킨 것으로 간다('이거 열어 봐' + 사과.txt → 마음에 둔 것 '사과').
  7. 함께 살려 보기(가짜 부모, 인터넷 없이): 새로 시킨 건 모두 그때 보이던 것, 부탁에 '아니야'가 없음, 단계가 움직임.
"""
import random

import computer_world as cw


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


ENTRIES = [{"word": "사과", "definition": "사과나무의 열매.", "category": "과일"},
           {"word": "배", "definition": "배나무의 열매.", "category": "과일"},
           {"word": "바다", "definition": "짠물이 넓게 있는 곳.", "category": "자연"}]


def world(seed=1):
    return cw.ComputerWorld(cw.SimSource(ENTRIES), seed=seed, files=cw.SimFiles(ENTRIES))


def said_as(text, base):
    """시키는 말이 그 말투인가 — 모른다고 믿는 낱말엔 뒤에 꾸밈말이 붙을 수 있다(고를 것 3, round147 시험)."""
    return text in base or any(text.startswith(b + " ") or text.startswith(b + ", ") for b in base)


def stems(screen):
    return {str(w).rsplit(".", 1)[0] for w in screen.words} | {str(w) for w in screen.words}


def part_levels():
    out = []
    env = world()
    p = env.person
    home = env._home()
    p.ask_level = 1
    p1, e1 = p._visible_request(home)
    p.ask_level = 2
    p2, e2 = p._visible_request(home)
    p.ask_level = 3
    p3, e3 = p._visible_request(home)
    point_ok = (e1.get("point") in home.words and p1["word"] == e1["point"].rsplit(".", 1)[0]
                and said_as(e1["text"], {f(p1["word"]) for fs in cw.POINT_SAYINGS.values() for f in fs}))
    one_ok = ("point" not in e2 and said_as(e2["text"], {f(p2["word"]) for fs in cw.ASK_SAYINGS.values() for f in fs})
              and p2["word"] in stems(home))
    two_ok = (p3.get("via") == cw.FILES_LINK and p3["level"] == 3
              and said_as(e3["text"], {f(p3["via"], p3["word"]) for f in cw.TWO_STEP_SAYINGS}))
    out.append(check(f"단계 1 가리키며 '{e1['text']}'+{e1.get('point')}, 단계 2 '{e2['text']}', 단계 3 '{e3['text']}'",
                     point_ok and one_ok and two_ok))
    opts = p._requestables(home)
    names = {o[2] for o in opts}
    note = cw.Screen("file", "사과", ["사과", "사과나무의", "열매."], (), source="file:과일/사과.txt", text="사과나무의 열매.")
    out.append(check(f"바탕화면에서 시킬 것 {sorted(names)}(사전·메모장 빼고), 글 창에선 시킬 게 없음({p._visible_request(note)})",
                     names == {cw.FILES_LINK, "시계.exe"} and p._visible_request(note) is None))
    # 먼저 말 꺼낼 때: 부탁은 모두 보이는 것으로
    bad, made = [], 0
    for i in range(80):
        e_ = world(seed=100 + i)
        q = e_.person
        q.talk_rate = 1.0
        h = e_._home()
        ev = q.maybe_talk(h)
        pd = q.pending or {}
        if ev and pd.get("intent") in ("request", "file_request", "run_request", "folder_request"):
            made += 1
            if not pd.get("level") or (pd["word"] not in stems(h) and pd.get("via") not in h.words):
                bad.append((ev.get("text"), pd))
    out.append(check(f"먼저 말 꺼낼 때 부탁 {made}번 모두 보이는 것으로(어긋난 것 {bad[:2]})", made and not bad))
    # 단계 올리고 내리기
    q = world().person
    q.ask_level = 1
    for _ in range(3):
        q._level_after({"level": 1}, True)
    up = q.ask_level
    q._level_after({"level": 2, "hints": 2}, True)          # 귀띔 받고 해낸 건 올림에 안 셈
    same = q.ask_level
    for _ in range(3):
        q._level_after({"level": 2}, False)
    down = q.ask_level
    env2 = world()
    env2.person.ask_level, env2.person.level_wins = 3, 1
    snap = env2.snapshot()
    env3 = world()
    env3.restore(snap)
    out.append(check(f"단계: 3번 해내면 {up}, 귀띔 받고 해내면 그대로 {same}, 3번 못 하면 {down}, 다시 켜도 {env3.person.ask_level}",
                     up == 2 and same == 2 and down == 1 and env3.person.ask_level == 3 and env3.person.level_wins == 1))
    return out


def part_no_wrong():
    out = []
    env = world()
    p = env.person
    home = env._home()
    clock = next(n for n in home.words if n == "시계.exe")
    path = env.files.desktop[1] if hasattr(env.files, "desktop") else "프로그램/시계.exe"
    p.pending = {"intent": "run_request", "word": "시계", "age": 0, "level": 2, "path": path}
    p.hear("사과")
    r1 = p.maybe_talk(home) or {}
    kept = (p.pending or {}).get("intent")
    p.pending = {"intent": "run_request", "word": "시계", "age": p.PATIENCE, "level": 2, "path": path}
    r2 = p.maybe_talk(home) or {}
    demo = bool((p.pending or {}).get("demo")) and p.demoing is p.pending
    p.pending, p.demoing = {"intent": "question", "word": "바다", "age": p.QUESTION_PATIENCE}, None
    r3 = p.maybe_talk(home) or {}
    out.append(check(f"아니야 없음: 딴 말엔 '{r1.get('text')}'(부탁 그대로 {kept}), 오래 못 하면 '{r2.get('text')}'(해 보임 {demo}), "
                     f"물음에 대답 없으면 {r3.get('type')} '{r3.get('text')}'",
                     r1.get("type") == "utter" and r1.get("text") in {f("사과") for f in cw.REPLY_SAYINGS}
                     and kept == "run_request" and r2.get("text") == "내가 해 볼게, 봐" and demo
                     and r3.get("type") == "teach" and r3.get("text") == "짠물이 넓게 있는 곳." and clock))
    # 해내면 고마워 뒤에 이어서 기다림
    p = world().person
    p.pending = {"intent": "file_request", "word": "사과", "age": 2, "level": 2, "path": "과일/사과.txt"}
    opened = cw.Screen("file", "사과", ["사과", "사과나무의", "열매."], (), source="file:과일/사과.txt", text="사과나무의 열매.")
    r4 = p.maybe_talk(opened) or {}
    after = dict(p.pending or {})
    out.append(check(f"해냄: {r4.get('type')} '{r4.get('text')}' → 이어서 기다림 {after.get('intent')}·{after.get('word')}, "
                     f"단계 기록 {p.level_log[-1:]}",
                     r4.get("type") == "tone" and r4.get("good") is True and after.get("intent") == "mention"
                     and after.get("word") == "사과" and p.level_log[-1:] == [[2, True, 0, False]]))
    # 폴더 열어 달라는 부탁
    env = world()
    p = env.person
    p.pending = {"intent": "folder_request", "word": "과일", "age": 0, "level": 3, "path": "과일", "via": cw.FILES_LINK}
    s1 = p._next_step(env._home(), p.pending)
    root = env._open_folder("")
    s2 = p._next_step(root, p.pending)
    fruit = env._open_folder("과일")
    done = p._satisfied(fruit, p.pending)
    out.append(check(f"폴더 부탁: 바탕화면에서 {s1}, 내파일에서 {s2}, 과일 폴더가 열리면 해낸 것({done})",
                     s1 == ("run", cw.FILES_LINK, "folder") and s2 == ("run", "과일", "folder") and done))
    return out


def part_write():
    out = []
    home = world()._home()
    asked_before = 0
    for i in range(80):
        q = world(seed=300 + i).person
        q.talk_rate = 1.0
        q.maybe_talk(home)
        if (q.pending or {}).get("intent") == "write_request":
            asked_before += 1
    # 아기가 메모장에 친 걸 사람이 봄: 끄적인 건 낱말 아님, '사과'는 낱말
    q = world().person
    note = cw.Screen("file", cw.NEW_NOTE, [cw.NEW_NOTE], (), source="note:", text="")
    note.typed = ["ㅂㅈㄷ"]
    q.saw_baby = {"action": "type", "effect": "new", "selected": None}
    q.maybe_talk(note)
    scribble = set(q.seen_written)
    note.typed = ["ㅂㅈㄷ", "사과"]
    q.maybe_talk(note)
    learned = set(q.seen_written)
    asked_after, words = 0, set()
    for i in range(80):
        e_ = world(seed=300 + i)
        q2 = e_.person
        q2.talk_rate = 1.0
        q2.seen_written = {"사과"}
        q2.maybe_talk(home)
        pd = q2.pending or {}
        if pd.get("intent") == "write_request":
            asked_after += 1
            words.add(pd.get("word"))
    env2 = world()
    env2.person.seen_written = {"사과", "배"}
    env3 = world()
    env3.restore(env2.snapshot())
    out.append(check(f"'적어 줘': 친 걸 보기 전 {asked_before}번, 끄적임만 봄 → {sorted(scribble)}, '사과'를 봄 → {sorted(learned)}, "
                     f"본 뒤 {asked_after}번(낱말 {sorted(words)}), 다시 켜도 {sorted(env3.person.seen_written)}",
                     asked_before == 0 and not scribble and learned == {"사과"} and asked_after > 0
                     and words <= {"사과"} and env3.person.seen_written == {"사과", "배"}))
    return out


def part_baby():
    import baby
    out = []
    b = baby.reset_baby()
    env = b._active_world()
    b.pending_utterance = {}
    b._hear_utterance("이거 열어 봐", "simulation", env, point="사과.txt")
    pend = b.pending_utterance or {}
    out.append(check(f"가리키며 말함: 마음에 둔 것 '{pend.get('word')}', 말투 '{pend.get('frame')}'",
                     pend.get("word") == "사과" and pend.get("frame") == "이거 열어 봐"))
    return out


def part_live():
    import baby
    out = []
    b = baby.reset_baby()
    env = b._active_world()
    p = env.person
    made, bad, tones_bad = [], [], []
    orig = p.maybe_talk

    def spy(screen):
        before = p.pending
        names = stems(screen) | {str(x) for x in (getattr(screen, "links", None) or ())}
        ev = orig(screen)
        pd = p.pending
        if pd is not None and pd is not before and pd.get("level") and pd.get("age") == 0 and not pd.get("demo"):
            made.append((pd.get("level"), ev.get("text") if ev else None))
            if pd["word"] not in names and pd.get("via") not in names:
                bad.append((ev, pd))
        if ev and ev.get("type") == "tone" and not ev.get("good") and before is not None \
                and before.get("intent") in cw.SATISFIED_BY:
            tones_bad.append(ev.get("text"))
        return ev

    p.maybe_talk = spy
    b.live(1500)
    levels = sorted({lv for lv, _ in made})
    out.append(check(f"1500걸음: 새로 시킨 것 {len(made)}번(단계 {levels}, 예: {[t for _, t in made[:3]]}), 안 보이던 것 {len(bad)}, "
                     f"부탁에 '아니야' {len(tones_bad)}, 지금 단계 {p.ask_level}, 단계 기록 {len(p.level_log)}",
                     made and not bad and not tones_bad and p.level_log))
    return out


def main():
    results = part_levels() + part_no_wrong() + part_write() + part_baby() + part_live()
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
