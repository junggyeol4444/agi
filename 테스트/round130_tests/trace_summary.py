"""따라가 본 것 나누기(재는 도구): measure_requests.py를 MEASURE_TRACE=파일 로 돌려 남긴 흔적에서
사람이 한 부탁(언급 빼고)마다 어떻게 끝났는지 까닭별로 센다.

쓰기: python round130_tests/trace_summary.py 흔적1.json [흔적2.json ...]
나누는 것:
  해냄 / 물음: 몰라 → 배움 / 말을 잘못 들음(낱말 나누기·고르기 — 아기가 잡은 말이 사람이 말한 것과 다름)
  / 할 일인데 말로 대답 / 찾기 못 함(말은 맞게 들음) / 그냥 둠 / 물음: 대답 틀림
그리고 같은 말투에서 같은 선택이 잇달아 3번 이상 틀렸는데도 계속 고른 것(굳은 버릇)과,
할 일에 말로 대답한 것 중 그때 찾기를 더 믿고 있었던 수.

걸음 보기: python round130_tests/trace_summary.py --걸음 흔적.json 시작-끝
  그 걸음들에서 한 행동(→ 된 화면)·들은 말·부탁 끝·목표 끝을 차례로, MEASURE_PROBE로 남긴 'why'가 있으면
  행동을 어느 길로 골랐는지(계획·눈앞에 보임·머릿속 지도·덜 해 본 방법 등)도 같이 보여 줌.
"""
import json
import sys
from collections import Counter, defaultdict


def classify(trace):
    out = []
    for idx, e in enumerate(trace):
        if e.get("k") != "ask" or e.get("intent") == "mention":
            continue
        h = next((x for x in trace[idx:] if x.get("k") == "hear" and x.get("src") != "친구"), None)
        end = next((x for x in trace[idx:] if x.get("k") == "end" and x.get("intent") == e["intent"]
                    and x.get("word") == e.get("word")), None)
        if not h or not end:
            continue
        heard_right = h.get("word") == e.get("word")
        if end.get("good"):
            c = "해냄"
        elif e["intent"] == "question" and end.get("r") == "teach":
            c = "물음: 몰라 → 배움"
        elif not heard_right:
            c = "말을 잘못 들음"
        elif e["intent"] != "question" and str(h.get("opt") or "").startswith("말:"):
            c = "할 일인데 말로 반응"
        elif h.get("opt") == "찾아보기":
            c = "찾기 못 함(말은 맞게 들음)"
        elif str(h.get("opt") or "").startswith("몸:"):
            c = "몸 동작으로 반응했지만 못 함"
        elif h.get("opt") == "그냥":
            c = "그냥 둠"
        else:
            c = "물음: 대답 틀림"
        b = h.get("belief") or {}
        out.append({"t": e.get("t"), "intent": e["intent"], "word": e.get("word"), "heard": h.get("word"),
                    "frame": h.get("frame"), "opt": h.get("opt"), "age": end.get("age"), "why": c,
                    "find_over_answer": b.get("찾아보기", 0) > b.get("말:읽은 것", 0)})
    return out


def stuck(trace, at_least=3):
    """같은 말투에서 같은 선택이 잇달아 at_least번 이상 틀린 것(굳은 버릇)."""
    seq = defaultdict(list)
    for e in trace:
        if e.get("k") == "upd" and isinstance(e.get("frame"), str) and e.get("opt") != "그냥":
            seq[e["frame"]].append((e.get("opt"), e.get("ok")))
    found = {}
    for frame, rows in seq.items():
        run, opt = 0, None
        for o, ok in rows:
            if ok:
                run, opt = 0, None
            elif o == opt:
                run += 1
            else:
                run, opt = 1, o
            if run >= at_least:
                found[(frame, o)] = max(found.get((frame, o), 0), run)
    return found


def main(paths):
    total, why_all = 0, Counter()
    for p in paths:
        trace = json.load(open(p, encoding="utf-8"))["trace"]
        rows = classify(trace)
        why = Counter(r["why"] for r in rows)
        why_all.update(why)
        total += len(rows)
        talk = [r for r in rows if r["why"] == "할 일인데 말로 대답"]
        print(f"{p}: {dict(why.most_common())}")
        print(f"   할 일에 말로 대답 {len(talk)}번 중 그때 찾기를 더 믿었던 것 {sum(r['find_over_answer'] for r in talk)}번"
              f" | 굳은 버릇(같은 선택 잇달아 3번 이상 틀림): {len(stuck(trace))}곳")
    print(f"합 {total}번: {dict(why_all.most_common())}")


def show_steps(path, span):
    """한 판의 흔적에서 걸음 사이(시작-끝)를 차례로 보여 준다."""
    lo, hi = map(int, span.split("-"))
    for e in json.load(open(path, encoding="utf-8"))["trace"]:
        t = e.get("t")
        if t is None or not lo <= t <= hi:
            continue
        k = e.get("k")
        if k == "act":
            print(f"{t} 행동 {e['a']} → {e.get('kind')}:{e.get('title')}")
        elif k == "why":
            extra = ""
            if e.get("fn") == "_goal_plan":
                extra = f" 찾는 화면={e.get('kinds')} 계획={e.get('steps')}"
                if e.get("search_paths"):
                    extra += f" 찾기로 시작하는 상상={e['search_paths'][:3]}"
            print(f"     {t} {e.get('fn')} → {e.get('ret')}{extra}")
        else:
            print(f"{t} {k} " + " ".join(f"{a}={b}" for a, b in e.items() if a not in ("k", "t", "belief")))


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--걸음":
        show_steps(sys.argv[2], sys.argv[3])
    else:
        main(sys.argv[1:])
