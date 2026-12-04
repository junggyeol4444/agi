"""요지 기억 시험 — 읽은 글은 또렷할 땐 그대로, 흐려지면 요지만 떠오른다(다시 읽으면 또렷해짐).

  근거: 사람은 읽은 글의 문장 모양은 금방 잊고 뜻은 오래 기억한다(Sachs 1967).
  원문은 평생 기억(읽은 글)에 그대로 있다 — 머릿속에서 떠오르는 게 요지뿐인 것.

  1. 처음 읽을 때 요지를 만듦: 글의 내용 말 중 아는 말 몇 개 + 마지막 내용 말(무엇인지).
  2. 또렷하면 읽은 그대로 대답, 흐려지면(기억 70% 아래) 요지만 대답 — 아는 느낌은 '읽음·흐림', 요지만 말한 수를 셈.
  3. 다시 읽으면 또렷해져서 읽은 그대로. 원문은 그대로 남아 있음.
  4. 시뮬 사람은 요지로 한 짧은 대답을 맞다고 하고 늘려 말해 줌.
  5. 엔진: 실제로 글을 읽으면 요지가 생김.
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
    import computer_world as cw
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        baby.set_setting("world", "computer")
        random.seed(83)
        bb = baby.Baby()
        bb.live(2)
        m, f = bb._language()
        m.add_prior(["시간", "기계", "시계"])
        text = "시간을 나타내는 기계."

        # 1. 요지
        gist = bb._make_gist("시계", text)
        results.append(check(f"요지: {gist}", gist[-1] == "기계" and "시간" in gist and len(gist) <= bb.GIST_WORDS))

        # 2. 또렷 → 그대로, 흐림 → 요지
        bb.read_pages["시계"] = {"text": text, "times": 1, "gist": gist}
        bb._recall().learned("시계", bb.lived)
        fresh = bb._answer_text("시계")
        bb.lived += 300
        faded = bb._answer_text("시계")
        kbin = bb._know_bin("시계", faded[1])
        results.append(check(f"또렷하면 그대로 {fresh}, 흐려지면 요지만 {faded} (아는 느낌 '{kbin}', "
                             f"요지만 말함 {bb._know_view().get('흐려져서 요지만 말함')})",
                             fresh == (text, "📖 직접 읽음") and faded[0] == " ".join(gist)
                             and faded[1].startswith("📖") and kbin == "읽음·흐림"
                             and bb._know_view().get("흐려져서 요지만 말함") == 1))

        # 3. 다시 읽으면 또렷
        bb._recall().reread("시계", bb.lived)
        again = bb._answer_text("시계")
        results.append(check(f"다시 읽으면 그대로 {again}, 원문은 남아 있음",
                             again == (text, "📖 직접 읽음") and bb.read_pages["시계"]["text"] == text))

        # 4. 시뮬 사람
        src = cw.SimSource([{"word": "시계", "definition": text}])
        person = cw.SimPerson(src, random.Random(2))
        person.pending = {"intent": "question", "word": "시계", "age": 0}
        person.hear(" ".join(gist))
        r = person.maybe_talk(cw.Screen("home", "처음", [], []))
        results.append(check(f"시뮬 사람은 요지로 한 대답을 맞다고 하고 늘려 말함({r.get('good')}, "
                             f"'{(r.get('expand') or '')[:10]}')", r.get("good") is True and r.get("expand") == text))

        # 5. 엔진: 읽으면 요지가 생김
        env = bb._active_world()
        for _ in range(300):
            bb.live(1)
            fresh_pages = [t for t, p in bb.read_pages.items() if t != "시계" and p.get("gist")]
            if fresh_pages:
                break
        page = bb.read_pages.get(fresh_pages[0]) if fresh_pages else {}
        results.append(check(f"엔진: 글을 읽으면 요지가 생김 {fresh_pages[:1]} → {page.get('gist')}",
                             bool(fresh_pages) and bool(page.get("gist"))))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
