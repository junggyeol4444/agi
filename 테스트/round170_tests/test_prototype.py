"""무리는 가장 그 무리다운 구성원으로 부름 시험(진행기록 170) — 정해 둔 분류표 없이.

  1. 무리 이름은 구성원 중 다른 구성원과 같이 가진 것이 가장 많은 것(참새·비둘기 — 날지 못하는 펭귄은 아님).
     169까지는 '같이 가진 것' 중 가장 흔한 것('새이다')이 이름.
  2. '같이 가진 것'은 그 무리를 가려내는 것부터 — 설명마다 나오는 '것이다'는 새만 가진 '날개'보다 뒤.
  3. 짐작(가설)도 그 이름으로: "'독수리'는 [참새] 무리일 것".
  4. 저장했다 되살려도 그대로.
"""
import re

import concepts as cc
import hypotheses as hy

JOSA = ["에서", "에게", "으로", "는", "은", "이", "가", "을", "를", "에", "의", "도", "로", "와", "과"]


def seg(sent):
    """시험용 단어 나누기(엔진에서는 아기가 스스로 배운 Morphology가 한다)."""
    out = []
    for w in sent.split():
        w = w.strip(".,")
        for j in JOSA:
            if w.endswith(j) and len(w) > len(j):
                out += [w[:-len(j)], "~" + j]
                break
        else:
            out.append(w)
    return out


DESC = {
    "참새": "참새는 작은 새이다. 날개로 날고 알을 낳는다. 깃털이 있는 것이다.",
    "비둘기": "비둘기는 새이다. 날개로 날고 알을 낳는다. 깃털이 있는 것이다.",
    "까치": "까치는 새이다. 날개로 날고 알을 낳는다. 깃털이 검은 것이다.",
    "펭귄": "펭귄은 새이다. 날지 못하고 헤엄친다. 알을 낳는 것이다.",
    "자동차": "자동차는 바퀴로 움직이는 것이다. 사람을 태운다.",
    "기차": "기차는 철길로 움직이는 것이다. 사람을 태운다.",
    "버스": "버스는 길로 움직이는 것이다. 사람을 태운다.",
}


def read(c, title, text):
    allsegs = []
    for s in re.split(r"[.]\s*", text):
        if s.strip():
            sg = seg(s)
            c.observe_sentence(sg)
            allsegs += sg
    c.observe_description(title, allsegs)
    return allsegs


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return ok


def main():
    results = []
    c = cc.ConceptMemory()
    for t, d in DESC.items():
        read(c, t, d)
    groups = c.rebuild()
    birds = c.member_of.get("참새")
    g = groups.get(birds) or {}
    results.append(check(f"새 넷이 한 무리: {g.get('members')}", set(g.get("members") or ()) == {"참새", "비둘기", "까치", "펭귄"}))
    results.append(check(f"이름은 가장 그 무리다운 구성원: '{c.label(birds)}'", c.label(birds) in ("참새", "비둘기")))
    sh = g.get("shared") or []
    results.append(check(f"그 무리를 가려내는 것부터: {sh}",
                         "날개" in sh and "것이다" in sh and sh.index("날개") < sh.index("것이다")))
    hb = hy.HypothesisBook()
    c.observe_sentence(seg("독수리는 날개로 날고 알을 낳는다"))
    gid, score = c.guess("독수리")
    h = hb.propose_member("독수리", gid, c.label(gid), score, 1) if gid else None
    results.append(check(f"짐작도 그 이름으로: {h and h['claim']}", h is not None and gid == birds
                         and h["claim"] == f"'독수리'는 [{c.label(birds)}] 무리일 것"))
    c2 = cc.ConceptMemory()
    c2.restore(c.snapshot())
    results.append(check("저장했다 되살려도 그대로", c2.groups == c.groups and c2.label(birds) == c.label(birds)))
    print(f"{sum(results)}/{len(results)} 통과")
    print(c.view())
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
