"""가짜 부모가 낱말마다 아기 수준에 맞춰 부르기 시험 — 고를 것 3(2026-12-15, 진행기록 125).
근거: Leung·Tunkel·Yurovsky 2021, Psychological Science 32(7) — 24~29개월 41명과 부모의 고르기 놀이. 부모는 아이가 안다고
믿는 동물은 짧게, 모른다고 믿는 동물은 꾸밈말·견줌을 붙여 길게 불렀다. 이름은 거의 늘 말했다(94%). 안다고 믿은 걸 아이가
잘못 고르면 다음엔 더 길게 불렀고, 모른다고 믿은 걸 맞게 골라도 믿음은 바꾸지 않았다. 사람(환경) 쪽 사정 — 아기는 모른다.

  1. 모른다고 믿는 낱말: 시키는 말 뒤에 꾸밈말(사전 낱말은 뜻풀이 앞부분, 아이콘은 폴더·글·프로그램). 꾸밈말에도 이름이 있다.
     안다고 믿는 낱말: 꾸밈말 없이 짧게.
  2. 아기가 스스로 말한 낱말, 메모장에 쳐 넣은 낱말은 '안다'고 믿는다. 묻는 말('배?'·'바다는 뭐야?')에 든 낱말은 안 믿는다
     — 물어본 건 모른다는 표시(진행기록 126).
  3. 안다고 믿었는데 못 하면 믿음을 버려 다음엔 길게. 모른다고 믿는 걸 해내도 믿음은 그대로.
  4. 다시 켜도 믿음은 그대로.
  5. 함께 살려 보기(인터넷 없이): 안다고 믿은 부름은 꾸밈말이 없고, 모른다고 믿은 부름보다 짧다.
"""
import computer_world as cw


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


ENTRIES = [{"word": "사과", "definition": "사과나무의 열매.", "category": "과일"},
           {"word": "배", "definition": "배나무의 열매.", "category": "과일"},
           {"word": "바다", "definition": "짠물이 넓게 있는 곳.", "category": "자연"}]


def world(seed=1):
    return cw.ComputerWorld(cw.SimSource(ENTRIES), seed=seed, files=cw.SimFiles(ENTRIES))


def dict_screen():
    return cw.Screen("dict", "사과", ["사과", "사과나무의", "열매.", "배"], ("배",))


def part_describe():
    out = []
    env = world()
    p = env.person
    p.ask_level = 2
    pd, ev = p._visible_request(dict_screen())
    unknown_text = ev["text"]
    ok1 = pd["word"] == "배" and pd.get("described") and unknown_text.count("배") >= 2 and "배나무의" in unknown_text
    p.knows.add("배")
    pd2, ev2 = p._visible_request(dict_screen())
    ok2 = not pd2.get("described") and ev2["text"] in {f("배") for f in cw.ASK_SAYINGS["press"]}
    home = env._home()
    pd3, ev3 = p._visible_request(home)
    ok3 = bool(pd3.get("described")) and pd3["word"] in ev3["text"] and ev3["text"].endswith(("폴더야", "프로그램이야", "글이야"))
    out.append(check(f"모르는 낱말엔 꾸밈말 '{unknown_text}', 아는 낱말은 짧게 '{ev2['text']}', 아이콘 '{ev3['text']}'",
                     ok1 and ok2 and ok3 and len(ev2["text"]) < len(unknown_text)))
    return out


def part_beliefs():
    out = []
    env = world()
    p = env.person
    p.hear("배 있다")
    p.maybe_talk(dict_screen())
    said_known = "배" in p.knows and "있다" in p.knows
    p.knows.discard("있다")
    p.hear("뭐라고?")
    p.maybe_talk(dict_screen())
    not_topic = "뭐라고" not in p.knows
    note = cw.Screen("file", "사과", ["사과"], (), source="note:", text="")
    note.typed = ["사과"]
    p.saw_baby = {"action": "type"}
    p._watch_writing(note)
    typed_known = "사과" in p.knows
    out.append(check(f"아기가 말한 '배'·쳐 넣은 '사과'는 안다고 믿음({sorted(p.knows)}), '뭐라고'는 아님",
                     said_known and not_topic and typed_known))
    # 물어본 낱말은 안다고 안 믿음(진행기록 126): 낱말만 올려 묻기·물음말로 끝나는 말. 전에 믿던 건 그대로
    before = set(p.knows)
    for q in ("바다?", "바다는 뭐야?", "바다 어디"):
        p.hear(q)
        p.maybe_talk(dict_screen())
    asked_not = "바다" not in p.knows and "바다는" not in p.knows and p.knows == before
    p.hear("바다 있다")
    p.maybe_talk(dict_screen())
    stated = "바다" in p.knows
    p.knows = set(before)
    out.append(check(f"물어본 '바다'('바다?'·'바다는 뭐야?'·'바다 어디')는 안다고 안 믿음({asked_not}), 말한 '바다 있다'는 믿음({stated})",
                     asked_not and stated))
    # 안다고 믿었는데 못 함 → 버림 → 다음엔 길게. 모른다고 믿는 걸 해냄 → 그대로
    p.ask_level = 2
    _, short = p._visible_request(dict_screen())
    p._level_after({"level": 2, "word": "배"}, False)
    dropped = "배" not in p.knows
    _, longer = p._visible_request(dict_screen())
    p._level_after({"level": 2, "word": "바다"}, True)
    stays = "바다" not in p.knows
    out.append(check(f"안다고 믿은 '배'를 못 함 → 버림({dropped}), '{short['text']}' → '{longer['text']}'; "
                     f"모른다고 믿은 '바다'를 해내도 그대로({stays})",
                     dropped and stays and len(longer["text"]) > len(short["text"])))
    env2 = world()
    env2.person.knows = {"사과", "과일"}
    snap = env2.snapshot()
    env3 = world()
    env3.restore(snap)
    out.append(check(f"다시 켜도 믿음 그대로: {sorted(env3.person.knows)}", env3.person.knows == {"사과", "과일"}))
    return out


def part_live():
    import baby
    out = []
    b = baby.reset_baby()
    env = b._active_world()
    p = env.person
    texts = []
    orig = p.maybe_talk

    def spy(screen):
        before = p.pending
        ev = orig(screen)
        pd = p.pending
        if pd is not None and pd is not before and pd.get("level") and pd.get("age") == 0 and not pd.get("demo") and ev:
            texts.append((pd["word"], bool(pd.get("described")), ev.get("text") or ""))
        return ev

    p.maybe_talk = spy
    b.live(1500)
    known = [len(t) for w, d, t in texts if not d]
    unknown = [len(t) for w, d, t in texts if d]
    log_known = [r for r in p.ref_log if r[1]]
    bad = [r for r in p.ref_log if r[1] and r[2]]
    named = all(w in t for w, d, t in texts if d)
    avg = lambda xs: round(sum(xs) / len(xs), 1) if xs else None
    out.append(check(f"1500걸음: 부른 것 {len(texts)}번(안다고 믿음 {len(log_known)}·모른다고 믿음 {len(p.ref_log) - len(log_known)}), "
                     f"안다고 믿은 부름 평균 {avg(known)}자 · 꾸밈말 붙인 부름 {avg(unknown)}자, 아는데 꾸밈말 {len(bad)}, "
                     f"꾸밈말에 이름 {named}, 믿는 낱말 {len(p.knows)}개",
                     texts and unknown and not bad and named and (not known or avg(known) < avg(unknown))))
    return out


def main():
    results = part_describe() + part_beliefs() + part_live()
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
