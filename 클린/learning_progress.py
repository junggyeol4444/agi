"""배움이 느는 곳 고르기 — 너무 뻔한 것도, 너무 모르는 것도 아닌, 요즘 실력이 느는 쪽에 끌린다
(학습 진척 가설: Oudeyer·Kaplan 2007 — 뻔한 것과 예측 못 하는 것을 피하고 가장 많이 배울 것 같은 곳에 집중).

  - 아기가 무언가를 할 때마다 예측이 얼마나 틀렸는지(틀린 정도 0~1)를 그 '곳'(무리·화면 종류)에 적는다.
  - 곳마다 예전 틀린 정도와 요즘 틀린 정도를 비교한다: 줄고 있으면 '배움이 느는 곳'.
  - 끌림: 느는 만큼 끌린다. 아직 잘 모르는 곳(겪은 게 적은 곳)은 조금 끌린다(새로움).
    다 아는 곳(틀린 게 거의 없음)이나, 해도 해도 안 느는 곳은 끌리지 않는다.
숫자(창 크기·끌림 크기)는 정해 둔 값이다.
"""

WINDOW = 40          # 곳마다 기억하는 최근 횟수(앞 절반 = 예전, 뒤 절반 = 요즘)
MIN_SEEN = 8         # 이만큼 겪기 전에는 '아직 모르는 곳'
NOVEL = 0.3          # 아직 모르는 곳의 끌림
SCALE = 4.0          # 느는 정도 → 끌림


class LearningProgress:
    def __init__(self):
        self.errors = {}     # 곳 -> 최근 틀린 정도 목록

    def record(self, region, error):
        if region is None or error is None:
            return
        row = self.errors.setdefault(region, [])
        row.append(round(max(0.0, min(1.0, float(error))), 3))
        if len(row) > WINDOW:
            del row[:len(row) - WINDOW]

    def progress(self, region):
        """예전 틀린 정도 - 요즘 틀린 정도(양수면 느는 중). 겪은 게 적으면 None."""
        row = self.errors.get(region) or []
        if len(row) < MIN_SEEN:
            return None
        half = len(row) // 2
        old, new = row[:half], row[half:]
        return sum(old) / len(old) - sum(new) / len(new)

    def level(self, region):
        row = self.errors.get(region) or []
        if not row:
            return None
        new = row[len(row) // 2:] or row
        return sum(new) / len(new)

    def pull(self, region):
        """이 곳에 끌리는 정도(0 이상)."""
        if region is None:
            return 0.0
        lp = self.progress(region)
        if lp is None:
            return NOVEL
        return max(0.0, lp) * SCALE

    def snapshot(self):
        return {"errors": self.errors}

    def restore(self, st):
        if st:
            self.errors = {k: list(v) for k, v in (st.get("errors") or {}).items()}

    def view(self, k=8):
        rows = []
        for r in self.errors:
            lp = self.progress(r)
            lv = self.level(r)
            if lp is None:
                state = "아직 모름"
            elif lp > 0.02:
                state = "느는 중"
            elif lv is not None and lv < 0.1:
                state = "다 앎(뻔함)"
            else:
                state = "안 늚"
            rows.append({"곳": r, "느는 정도": None if lp is None else round(lp, 3),
                         "요즘 틀린 정도": None if lv is None else round(lv, 2), "상태": state, "끌림": round(self.pull(r), 2)})
        return sorted(rows, key=lambda x: -x["끌림"])[:k]
