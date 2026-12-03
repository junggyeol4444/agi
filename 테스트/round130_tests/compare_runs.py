"""두 판 견주기(재는 도구): measure_requests.py가 낸 결과(씨앗마다 한 파일, 마지막 줄 JSON)를 두 묶음으로 받아
씨앗마다 '언급' 뺀 부탁 해낸 비율과 해낸 수, 합, 씨앗별 평균·흔들림(표준편차), 같은 씨앗끼리 뺀 차이와 그 표준오차를 보여 준다.

쓰기: python round130_tests/compare_runs.py 앞판결과1 앞판결과2 ... -- 새판결과1 새판결과2 ...
  (같은 순서로 같은 씨앗을 넣는다. 결과 파일은 measure_requests.py 출력을 그대로 저장한 것)

차이가 표준오차의 두 배보다 작으면 씨앗 흔들림 안쪽이라 바뀐 탓인지 가릴 수 없다고 본다(대략 95% 범위).
"""
import json
import math
import sys


def load(path):
    lines = [l for l in open(path, encoding="utf-8").read().splitlines() if l.startswith("{")]
    if not lines:
        raise SystemExit(f"결과 JSON이 없음: {path}")
    d = json.loads(lines[-1])
    got = sum(n for k, n in d["got"].items() if k != "mention")
    done = sum(n for k, n in d["done"].items() if k != "mention")
    return d.get("seed"), done, got


def stats(xs):
    m = sum(xs) / len(xs)
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1)) if len(xs) > 1 else 0.0
    return m, sd


def main(argv):
    if "--" not in argv:
        raise SystemExit(__doc__)
    i = argv.index("--")
    old, new = [load(p) for p in argv[:i]], [load(p) for p in argv[i + 1:]]
    if len(old) != len(new):
        raise SystemExit("두 묶음의 파일 수가 다름")
    for name, rows in (("앞 판", old), ("새 판", new)):
        rates = [100.0 * d / g for _, d, g in rows]
        m, sd = stats(rates)
        D, G = sum(d for _, d, _g in rows), sum(g for _, _d, g in rows)
        print(f"{name}: 합 {D}/{G} = {100.0 * D / G:.1f}%, 씨앗별 평균 {m:.1f}%(표준편차 {sd:.1f}), "
              f"해낸 수 평균 {D / len(rows):.1f}  씨앗별 " + ", ".join(f"{s}:{100.0 * d / g:.0f}%" for s, d, g in rows))
    diff = [100.0 * b[1] / b[2] - 100.0 * a[1] / a[2] for a, b in zip(old, new)]
    m, sd = stats(diff)
    se = sd / math.sqrt(len(diff)) if len(diff) > 1 else float("nan")
    print(f"비율 차이(새 − 앞): 평균 {m:+.1f}%p, 표준오차 {se:.1f}%p"
          + ("  → 씨앗 흔들림보다 큼(바뀐 탓으로 볼 수 있음)" if abs(m) > 2 * se else "  → 씨앗 흔들림 안쪽(바뀐 탓인지 가릴 수 없음)"))
    dn = [b[1] - a[1] for a, b in zip(old, new)]
    m, sd = stats(dn)
    se = sd / math.sqrt(len(dn)) if len(dn) > 1 else float("nan")
    print(f"해낸 수 차이(새 − 앞): 평균 {m:+.1f}번, 표준오차 {se:.1f}"
          + ("  → 씨앗 흔들림보다 큼(바뀐 탓으로 볼 수 있음)" if abs(m) > 2 * se else "  → 씨앗 흔들림 안쪽(바뀐 탓인지 가릴 수 없음)"))


if __name__ == "__main__":
    main(sys.argv[1:])
