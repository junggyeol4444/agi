"""자람 보기(재는 도구, 2026-12-08 사용자가 정한 재는 법): 같은 아기가 겪을수록 나아지나.

measure_requests.py가 낸 결과(씨앗마다 한 파일, 마지막 줄 JSON)의 'grow'를 모아
'언급' 뺀 부탁을 받은 걸음으로 나눈 앞 절반·뒤 절반 해낸 비율, 구간마다 해낸 비율(오래 살릴수록 나아지나)을 보여 준다.

쓰기: python round130_tests/growth_summary.py 결과1 결과2 ...
"""
import json
import sys


def load(path):
    lines = [l for l in open(path, encoding="utf-8").read().splitlines() if l.startswith("{")]
    if not lines:
        raise SystemExit(f"결과 JSON이 없음: {path}")
    d = json.loads(lines[-1])
    if "grow" not in d:
        raise SystemExit(f"'grow'가 없음(자람 기록 전의 재는 도구로 잰 결과): {path}")
    return d


def pct(dg):
    d, g = dg
    return f"{100.0 * d / g:5.1f}% ({d}/{g})" if g else "  -   (0/0)"


def main(paths):
    if not paths:
        raise SystemExit(__doc__)
    rows = [load(p) for p in paths]
    print("씨앗마다: 앞 절반 → 뒤 절반")
    for d in rows:
        g = d["grow"]
        n_ = g.get("걸음") or g["구간 걸음"] * len(g["구간마다 [해냄, 받음]"])
        print(f"  씨앗 {d['seed']:>3} ({n_}걸음): {pct(g['앞 절반'])} → {pct(g['뒤 절반'])}")
    tot = lambda key: [sum(d["grow"][key][0] for d in rows), sum(d["grow"][key][1] for d in rows)]
    a, b = tot("앞 절반"), tot("뒤 절반")
    print(f"모두 합쳐: {pct(a)} → {pct(b)}")
    up = sum(1 for d in rows if d["grow"]["뒤 절반"][1] and d["grow"]["앞 절반"][1]
             and d["grow"]["뒤 절반"][0] * d["grow"]["앞 절반"][1] > d["grow"]["앞 절반"][0] * d["grow"]["뒤 절반"][1])
    print(f"뒤 절반이 더 나은 씨앗: {up}/{len(rows)}")
    W = rows[0]["grow"]["구간 걸음"]
    n = max(len(d["grow"]["구간마다 [해냄, 받음]"]) for d in rows)
    print(f"구간마다({W}걸음씩, 모두 합쳐):")
    for i in range(n):
        dg = [0, 0]
        for d in rows:
            w = d["grow"]["구간마다 [해냄, 받음]"]
            if i < len(w):
                dg[0] += w[i][0]
                dg[1] += w[i][1]
        print(f"  {i * W:>5}~{(i + 1) * W:<5} {pct(dg)}")
    kinds = sorted({k for d in rows for k in d["grow"]["말투마다 [앞 절반, 뒤 절반]"]})
    print("말투마다(모두 합쳐): 앞 절반 → 뒤 절반")
    for k in kinds:
        f_ = [0, 0]
        s_ = [0, 0]
        for d in rows:
            two = d["grow"]["말투마다 [앞 절반, 뒤 절반]"].get(k)
            if two:
                f_[0] += two[0][0]; f_[1] += two[0][1]
                s_[0] += two[1][0]; s_[1] += two[1][1]
        print(f"  {k:<13} {pct(f_)} → {pct(s_)}")


if __name__ == "__main__":
    main(sys.argv[1:])
