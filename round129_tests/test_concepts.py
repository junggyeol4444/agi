"""묶어서 생각하기(concepts.py) + 가설 세우고 확인하기(hypotheses.py) 시험 — 정해 둔 분류표 없이.

  1. 설명을 읽은 것들을 설명·쓰임이 닮은 것끼리 스스로 묶는다(동물·탈것·과일이 섞이지 않음).
  2. 무리마다 '같이 가진 것'을 찾는다.
  3. 설명을 안 읽은 말도 쓰임으로 무리를 짐작한다.
  4. 짐작을 가설로 세우고, 설명을 읽으면 맞았는지 확인한다(맞은 것·틀린 것 둘 다).
  5. 틀린 짐작은 다시 하지 않는다.
  6. 무리에서 일반화한 공통 가설은 새 구성원으로 시험하고, 반례가 나오면 '모두'는 깨진다(대부분이면 그만큼 남김).
  7. 저장했다 되살려도 그대로.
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
    "개": "개는 집에서 기르는 동물이다. 새끼를 낳고 젖을 먹인다. 고기를 먹는다.",
    "고양이": "고양이는 집에서 기르는 동물이다. 새끼를 낳고 젖을 먹인다. 쥐를 잡는다.",
    "소": "소는 풀을 먹는 동물이다. 새끼를 낳고 젖을 먹인다. 밭을 간다.",
    "말": "말은 빨리 달리는 동물이다. 새끼를 낳고 젖을 먹인다. 풀을 먹는다.",
    "자동차": "자동차는 바퀴로 움직이는 탈것이다. 사람을 태운다. 기름을 넣는다.",
    "기차": "기차는 철길로 움직이는 탈것이다. 사람을 태운다. 역에 선다.",
    "버스": "버스는 길로 움직이는 탈것이다. 사람을 태운다. 정류장에 선다.",
    "비행기": "비행기는 하늘로 움직이는 탈것이다. 사람을 태운다. 공항에 선다.",
    "사과": "사과는 나무에 열리는 과일이다. 달고 맛있다. 껍질을 깎아 먹는다.",
    "배": "배는 나무에 열리는 과일이다. 달고 시원하다. 껍질을 깎아 먹는다.",
    "포도": "포도는 덩굴에 열리는 과일이다. 달고 맛있다. 송이로 먹는다.",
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
    for s in ["호랑이는 새끼를 낳고 젖을 먹인다", "호랑이는 고기를 먹는 동물이다",
              "트럭은 사람을 태운다 길로 움직인다", "집은 사람이 사는 곳이다 집에서 개를 기른다"]:
        c.observe_sentence(seg(s))
    groups = c.rebuild()
    sets = [set(g["members"]) for g in groups.values()]
    results.append(check("동물·탈것·과일을 스스로 묶음", {"개", "고양이", "소", "말"} in sets
                         and {"자동차", "기차", "버스", "비행기"} in sets and {"사과", "배", "포도"} in sets))
    animal = c.member_of["개"]
    results.append(check("같이 가진 것", {"새끼", "젖"} <= set(groups[animal]["shared"])))

    gid, score = c.guess("호랑이")
    results.append(check("안 읽은 말도 쓰임으로 짐작(호랑이 → 동물 무리)", gid == animal and score > 0))
    gid_t, _ = c.guess("트럭")
    results.append(check("트럭 → 탈것 무리로 짐작", gid_t == c.member_of["버스"]))

    hb = hy.HypothesisBook()
    h1 = hb.propose_member("호랑이", gid, c.label(gid), score, 1)
    gid_h, score_h = c.guess("집")
    h2 = hb.propose_member("집", gid_h, c.label(gid_h), score_h, 2) if gid_h else None
    hs = hb.propose_shared(animal, c.label(animal), "새끼", groups[animal]["members"], 3)
    results.append(check("가설을 세움", h1 is not None and hs is not None and hb.to_test() is h1))

    segs = read(c, "호랑이", "호랑이는 숲에 사는 동물이다. 새끼를 낳고 젖을 먹인다. 고기를 먹는다.")
    done = hb.check("호랑이", segs, c, "읽어서", 4)
    results.append(check("읽고 확인: 맞았음", h1["status"] == "맞았음" and h1 in done))
    results.append(check("공통 가설도 새 구성원으로 시험(맞음 1)", hs["yes"] == 1 and hs["no"] == 0))

    if h2 is not None:
        segs = read(c, "집", "집은 사람이 사는 건물이다. 지붕과 벽이 있다. 문을 열고 들어간다.")
        hb.check("집", segs, c, "읽어서", 5)
        results.append(check("틀린 짐작은 틀렸음으로 확인", h2["status"] == "틀렸음"))
        results.append(check("틀린 무리로는 다시 짐작 안 함", c.guess("집")[0] != gid_h))
    else:
        results.append(check("집은 짐작하지 않음(짐작 기준 아래)", True))

    # 반례: 새 구성원에 '새끼'가 없으면 공통 가설 믿음이 줄어든다
    for i, w in enumerate(["상어", "거북"]):
        h = hb.propose_member(w, animal, c.label(animal), 0.2, 6 + i)
        segs = read(c, w, f"{w}는 바다에 사는 동물이다. 알을 낳는다. 젖을 먹인다.")
        hb.check(w, segs, c, "읽어서", 7 + i)
    results.append(check("반례가 나오면 '모두'는 깨지고 '대부분'으로 남음", hs["no"] == 2
                         and hs["status"] == "모두는 아님(대부분 그럼)"))

    st_c, st_h = c.snapshot(), hb.snapshot()
    c2, hb2 = cc.ConceptMemory(), hy.HypothesisBook()
    c2.restore(st_c)
    hb2.restore(st_h)
    results.append(check("저장했다 되살려도 그대로", c2.groups == c.groups and hb2.items == hb.items
                         and c2.guess("트럭") == c.guess("트럭")))

    print(f"{sum(results)}/{len(results)} 통과")
    print(c.view())
    print(hb.view())
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
