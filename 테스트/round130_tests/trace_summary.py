"""따라가 본 것 나누기(재는 도구): measure_requests.py를 MEASURE_TRACE=파일 로 돌려 남긴 흔적에서
사람이 한 부탁(언급 빼고)마다 어떻게 끝났는지 까닭별로 센다.

쓰기: python round130_tests/trace_summary.py 흔적1.json [흔적2.json ...]
나누는 것:
  해냄 / 물음: 몰라 → 배움 / 말을 잘못 들음(낱말 나누기·고르기 — 아기가 잡은 말이 사람이 말한 것과 다름)
  / 할 일인데 말로 대답 / 찾기 못 함(말은 맞게 들음) / 그냥 둠 / 물음: 대답 틀림
그리고 같은 말투에서 같은 선택이 잇달아 3번 이상 틀렸는데도 계속 고른 것(굳은 버릇)과,
할 일에 말로 대답한 것 중 그때 찾기를 더 믿고 있었던 수.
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
        elif e["intent"] != "question" and h.get("opt") == "answer":
            c = "할 일인데 말로 대답"
        elif h.get("opt") == "find":
            c = "찾기 못 함(말은 맞게 들음)"
        elif h.get("opt") == "ignore":
            c = "그냥 둠"
        else:
            c = "물음: 대답 틀림"
        b = h.get("belief") or {}
        out.append({"t": e.get("t"), "intent": e["intent"], "word": e.get("word"), "heard": h.get("word"),
                    "frame": h.get("frame"), "opt": h.get("opt"), "age": end.get("age"), "why": c,
                    "find_over_answer": b.get("find", 0) > b.get("answer", 0)})
    return out


def stuck(trace, at_least=3):
    """같은 말투에서 같은 선택이 잇달아 at_least번 이상 틀린 것(굳은 버릇)."""
    seq = defaultdict(list)
    for e in trace:
        if e.get("k") == "upd" and isinstance(e.get("frame"), str) and e.get("opt") != "ignore":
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


if __name__ == "__main__":
    main(sys.argv[1:])
