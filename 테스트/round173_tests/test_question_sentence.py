"""물음 틀은 끝이 올라간 그 마디에서 시험(진행기록 173).

  1. 여러 마디로 된 말에서 물음 마디만: '화면에 사과가 보이네. 사과가 뭐야?' → '_ ~가 뭐 ~야'(172까지는 두 마디 통째 한 틀).
  2. 그 낱말 자리부터 마디 끝까지, 앞말을 하나씩 더 붙인 것도: '혹시 시계가 뭐야?' → '_ ~가 뭐 ~야', '혹시 _ ~가 뭐 ~야'.
  3. 물음 마디가 가운데 있어도: '사과가 뭐야? 궁금하구나!' → '_ ~가 뭐 ~야'(172까지는 끝이 '!'라 안 셈). 물음이 아니면 없음.
  4. 앞말이 다른 두 차례('화면에 사과가 보이네. 사과가 뭐야?', '와 시계다! 시계가 뭐야?')를 들으면 '_ ~가 뭐 ~야'를 두 번 들어
     물을 때 쓸 수 있고, '사과가 뭐야?'로 물음(172까지는 두 차례의 틀이 달라 쓸 틀이 없음).
  5. 받침 있는 낱말('물')엔 물음꼴로 들은 틀의 '~이'를 골라 '물이 뭐야?'(반응을 배운 말투에만 찾던 것 — 173 보탬).
  6. 물어서 들은 대답 속 물음꼴도 셈: 되묻는 대답 '사과라고?'(세상 속 대답·부모 자리 대답) → '_ ~라고' 두 번(173 보탬 2).
"""
import pathlib
import random
import tempfile

SPLIT = {"사과라고": ["사과", "~라고"], "화면에": ["화면", "~에"], "사과가": ["사과", "~가"], "보이네": ["보이", "~네"], "뭐야": ["뭐", "~야"],
         "시계다": ["시계", "~다"], "시계가": ["시계", "~가"], "궁금하구나": ["궁금하", "~구나"], "사과야": ["사과", "~야"]}
PLAIN = {"혹시", "와", "이건"}


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name, flush=True)
    return bool(ok)


def main():
    results = []
    import baby
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(73)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.AWAY_RATE = 0.0
        m, f = bb._language()
        real_segments = m.segments

        def segs(text, _r=real_segments):
            ws = [w.strip(".!?,") for w in str(text or "").split()]
            ws = [w for w in ws if w]
            if ws and all(w in SPLIT or w in PLAIN for w in ws):
                return [s for w in ws for s in SPLIT.get(w, [w])]
            return _r(text)
        m.segments = segs

        def heard(text, word):
            # 172까지: 한 차례 말이 통째로 '?'로 끝날 때만 그 차례 전체가 틀
            got = getattr(bb, "_question_frames_in", None)
            if got:
                return got(text, word)
            return [f.frame_of(m.segments(text), word)] if str(text).rstrip().endswith("?") else []

        two = heard("화면에 사과가 보이네. 사과가 뭐야?", "사과")
        results.append(check(f"물음 마디만: {two}", two == ["_ ~가 뭐 ~야"]))
        pre = heard("혹시 시계가 뭐야?", "시계")
        results.append(check(f"앞말을 하나씩 더 붙인 것도: {pre}", pre == ["_ ~가 뭐 ~야", "혹시 _ ~가 뭐 ~야"]))
        mid = heard("사과가 뭐야? 궁금하구나!", "사과")
        no = heard("이건 사과야.", "사과")
        results.append(check(f"물음 마디가 가운데 있어도: {mid} / 물음 아님: {no}", mid == ["_ ~가 뭐 ~야"] and no == []))

        f.asked_heard.clear()
        for text, w in (("화면에 사과가 보이네. 사과가 뭐야?", "사과"), ("와 시계다! 시계가 뭐야?", "시계")):
            for fr in heard(text, w):
                f.note_question(fr)
        f.heard_units.update({"뭐": 2, "~가": 2, "~야": 2})
        usable = bb._usable_question_frames()
        q, fr = bb._compose_question("사과")
        results.append(check(f"두 차례에 되풀이된 물음 틀을 씀: {usable} → '{q}'", "_ ~가 뭐 ~야" in usable and q == "사과가 뭐야?"))
        # 받침 있는 낱말엔 물음꼴로 들은 다른 끝부분('~이')을 — 반응 말투(values)에 없어도 물음 틀에서 고름
        f.note_question("_ ~이 뭐 ~야")
        bb._speech.after_sound[True]["~이"] += 3
        bb._speech.after_sound[False]["~가"] += 3
        q2 = bb._compose_question("물", frame="_ ~가 뭐 ~야")[0]
        results.append(check(f"받침 있는 낱말엔 '~이': '{q2}'", q2 == "물이 뭐야?"))
        # 대답 속 물음꼴도 들은 물음: 물어서 들은 대답 "사과라고?"(되묻는 대답)에서 '_ ~라고'를 셈(173 보탬 2)
        f.asked_heard.clear()
        env.last_answer = {"word": "사과", "text": "사과라고?", "understood": True, "asked": "사과"}
        env.last_read = {"kind": "answer", "title": "사과", "first_chunk": True}
        bb._after_computer_step(env, "ask")
        bb.open_questions = {"사과": {"asked": "사과", "frame": None, "tick": bb.lived}}
        bb.answer_question("사과", "사과라고?", understood=True, who="ollama", save=False)
        results.append(check(f"대답 속 물음꼴도 셈: {dict(f.asked_heard)}", f.asked_heard.get("_ ~라고") == 2))
        m.segments = real_segments
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
