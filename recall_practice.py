"""꺼내 보기 — 사람은 다시 읽는 것보다 기억에서 꺼내 볼 때 더 오래 기억한다(시험 효과).

아기의 기억:
  - 읽은 것마다 '기억 세기'(얼마나 오래 버티나, 걸음 수)가 있다. 시간이 지나면 흐려진다(망각 곡선: e^(-지난 걸음/세기)).
  - 가끔(할 일이 없을 때) 흐려지기 시작한 것을 골라 보지 않고 떠올려 본다: 그 설명에 있던 말들을 꺼낸다.
    흐린 만큼 덜 꺼내진다. 그다음 적어 둔 것(읽은 글)과 맞춰 본다.
  - 잘 꺼냈으면 기억이 크게 세진다(흐릿할 때 애써 꺼냈을수록 더). 다시 읽기만 하면 조금만 세진다.
  - 못 꺼냈으면 기억이 약해진 것을 알고 다시 궁금해한다(엔진이 다시 읽으러 가게 됨).
  - 그래서 떠올리는 간격이 저절로 점점 벌어진다(띄엄띄엄 복습).
  - 잠(consolidate): 깨어 있는 동안 겪은 것을 다시 돌려 봐서 굳힌다. 약했던 것일수록 더 굳는다.
  - 마음(feel): 마음이 크게 움직이면(칭찬·꾸중, 놀람, '아하') 바로 전에 익힌 것까지 더 세게 기억한다.
    가까울수록 더. 그렇게 표시된 기억은 잠에서도 더 굳는다(겪은 뒤의 흥분이 기억 굳히기를 도움 — McGaugh).
숫자(처음 세기·늘어나는 정도)는 정해 둔 값이고, 연구에서 온 값이 아니다.
"""
import math
import random

START_STRENGTH = 60.0     # 처음 읽었을 때 기억 세기(걸음)
MIN_STRENGTH = 20.0
REREAD_GAIN = 1.2         # 다시 읽기만 했을 때
RECALL_GAIN = 2.0         # 꺼내기에 성공했을 때 기본(흐릿했을수록 더 큼)
FAIL_KEEP = 0.6           # 못 꺼냈을 때 남는 세기
DUE_RETENTION = 0.7       # 이만큼 흐려지면 꺼내 볼 때
OK_SHARE = 0.6            # 설명 속 말을 이만큼 꺼내면 성공
SLEEP_GAIN = 0.8          # 잠: 약했던(흐려진) 만큼 더 굳는 정도
SLEEP_BASE = 0.1          # 잠: 그날 겪은 것은 조금씩은 다 굳는다
EMO_GAIN = 1.0            # 마음이 움직인 정도(0~1)만큼 기억 세기가 더 커짐(가장 크면 2배)
EMO_WINDOW = 5            # 마음이 움직이기 전 이만큼(걸음) 안에 익힌 것도 함께 세짐
EMO_SLEEP = 0.3           # 잠: 마음이 움직였던 기억은 이만큼 더 굳음


class RecallPractice:
    def __init__(self, rng=None):
        self.items = {}      # 말 -> {S, last, ok, fail, reads, history[(걸음, 결과, 꺼낸 비율)]}
        self.rng = rng or random.Random(0)

    def learned(self, word, tick, boost=1.0):
        """처음 읽음. boost: 그때 마음·사람 사정으로 더 세게 익히는 정도(1이면 보통)."""
        if word not in self.items:
            self.items[word] = {"S": START_STRENGTH * boost, "last": tick, "ok": 0, "fail": 0, "reads": 1,
                                "history": [], "emo": 0.0}

    def reread(self, word, tick, boost=1.0):
        """다시 읽음(보고 읽기): 조금 세진다."""
        it = self.items.get(word)
        if it is None:
            return self.learned(word, tick, boost)
        it["S"] *= REREAD_GAIN * boost
        it["last"] = tick
        it["reads"] += 1

    def feel(self, tick, arousal, why=None):
        """마음이 크게 움직였다(0~1): 바로 전에 익힌 것들을 더 세게. 바뀐 것 [(말, 전 세기, 뒤 세기)].
        한 번 익힌 일(같은 '마지막 걸음')에는 그 근처에서 가장 크게 움직인 마음 하나만 붙는다(여러 번 겹쳐 커지지 않음)."""
        arousal = max(0.0, min(1.0, float(arousal)))
        out = []
        for w, it in self.items.items():
            ago = tick - it["last"]
            if ago < 0 or ago > EMO_WINDOW:
                continue
            now = arousal * (1.0 - ago / (EMO_WINDOW + 1.0))
            tag = it.get("emo_tag")
            had = tag[1] if tag and tag[0] == it["last"] else 0.0
            if now <= had:
                continue
            before = it["S"]
            it["S"] = before * (1.0 + EMO_GAIN * now) / (1.0 + EMO_GAIN * had)
            it["emo_tag"] = [it["last"], round(now, 3)]
            it["emo"] = round(max(it.get("emo", 0.0), now), 2)
            if why:
                it["emo_why"] = why
            out.append((w, round(before, 1), round(it["S"], 1)))
        return out

    def retention(self, word, tick):
        it = self.items.get(word)
        if it is None:
            return 0.0
        return math.exp(-max(0, tick - it["last"]) / max(1.0, it["S"]))

    def due(self, tick, k=1):
        """꺼내 볼 때가 된 것(흐려지기 시작한 것), 가장 흐린 것부터."""
        rows = [(self.retention(w, tick), w) for w in self.items]
        rows = [r for r in rows if r[0] <= DUE_RETENTION]
        return [w for _, w in sorted(rows)[:k]]

    def attempt(self, word, stored_words, truth_words, tick):
        """보지 않고 떠올리기: 기억 속 말(stored_words)을 흐린 만큼 덜 꺼내고, 적어 둔 것(truth_words)과 맞춘다."""
        it = self.items.get(word)
        if it is None:
            return None
        r = self.retention(word, tick)
        stored = [w for w in dict.fromkeys(stored_words) if w != word]
        truth = {w for w in truth_words if w != word}
        if not truth:
            return None
        recalled = [w for w in stored if self.rng.random() < r]
        right = [w for w in recalled if w in truth]
        share = len(right) / len(truth)
        ok = share >= OK_SHARE
        if ok:
            it["S"] *= RECALL_GAIN + 2.0 * (1.0 - r)     # 흐릿할 때 애써 꺼냈을수록 더 세진다
            it["ok"] += 1
        else:
            it["S"] = max(MIN_STRENGTH, it["S"] * FAIL_KEEP)
            it["fail"] += 1
        gap = tick - it["last"]
        it["last"] = tick
        it["history"] = (it["history"] + [[tick, ok, round(share, 2), gap]])[-12:]
        return {"word": word, "ok": ok, "share": round(share, 2), "retention": round(r, 2),
                "recalled": right[:8], "missed": sorted(truth - set(right))[:8], "gap": gap, "strength": round(it["S"], 1)}

    def consolidate(self, since, tick, gain=None):
        """잠: 깨어 있는 동안(since 뒤) 읽거나 떠올린 것을 다시 돌려 봐서 굳힌다. 약했던 것일수록 더 굳는다.
        바뀐 것 [(말, 전 세기, 뒤 세기)]."""
        gain = SLEEP_GAIN if gain is None else gain
        out = []
        for w, it in self.items.items():
            if it["last"] < since:
                continue
            r = self.retention(w, tick)
            before = it["S"]
            tag = it.get("emo_tag")
            emo = tag[1] if tag and tag[0] >= since else 0.0       # 이번에 깨어 있는 동안 마음이 움직였던 것
            it["S"] = before * (1.0 + gain * (1.0 - r) + SLEEP_BASE + EMO_SLEEP * emo)
            out.append((w, round(before, 1), round(it["S"], 1)))
        return out

    def snapshot(self):
        return {"items": self.items}

    def restore(self, st):
        if st:
            self.items = dict(st.get("items") or {})

    def view(self, tick, k=8):
        rows = sorted(self.items.items(), key=lambda x: self.retention(x[0], tick))
        return {"기억하는 것 수": len(self.items),
                "꺼내 보기 성공/실패": [sum(i["ok"] for i in self.items.values()), sum(i["fail"] for i in self.items.values())],
                "흐려진 것(곧 꺼내 볼 것)": [{"말": w, "남은 정도": round(self.retention(w, tick), 2),
                                        "세기(걸음)": round(i["S"]), "성공/실패": f"{i['ok']}/{i['fail']}"} for w, i in rows[:k]],
                "가장 단단한 것": [{"말": w, "세기(걸음)": round(i["S"])} for w, i in
                              sorted(self.items.items(), key=lambda x: -x[1]["S"])[:5]],
                "마음이 움직였던 기억": [{"말": w, "움직인 정도": i.get("emo"), "왜": i.get("emo_why"),
                                     "세기(걸음)": round(i["S"])} for w, i in
                                    sorted(self.items.items(), key=lambda x: -x[1].get("emo", 0.0))[:5]
                                    if i.get("emo", 0.0) > 0]}
