"""기억 세기 — 쓸수록 튼튼해지는 기억. 흐려지지 않는다.

사용자가 정함(2026-12-08): "잘 안쓰니까 튼튼해지지 않을뿐이지 잘 안떠오르면 안되", "컴퓨터로 인간처럼 만드는건데
기억이 흐려지면 컴퓨터의 강점이 사라지잖아" — 그래서 시간이 지나도 기억은 흐려지지 않고(망각 곡선 없음), 읽은 건 언제나
읽은 그대로 떠오른다. 세기는 '얼마나 써서 튼튼해졌나'일 뿐이고, 여러 기억이 겨룰 때 더 먼저 떠오르는 데에만 쓴다.

아기의 기억:
  - 읽은 것마다 '기억 세기'가 있다. 처음 읽으면 생기고, 다시 읽으면 조금 세진다.
  - 잠(consolidate): 깨어 있는 동안 겪은 것을 다시 돌려 봐서 굳힌다(조금씩 다 세짐).
  - 마음(feel): 마음이 크게 움직이면(칭찬·꾸중, 놀람, '아하') 바로 전에 익힌 것까지 더 세게 기억한다.
    가까울수록 더. 그렇게 표시된 기억은 잠에서도 더 굳는다(겪은 뒤의 흥분이 기억 굳히기를 도움 — McGaugh).
  - 안 쓰는 기억은 세지지 않을 뿐 약해지지 않는다.
숫자(처음 세기·늘어나는 정도)는 정해 둔 값이고, 연구에서 온 값이 아니다.
(전에는 망각 곡선, 흐려진 것을 보지 않고 떠올려 보기, 흐려지면 요지만 떠오름이 있었다 — 2026-12-08에 뺌)
"""
import random

START_STRENGTH = 60.0     # 처음 읽었을 때 기억 세기
REREAD_GAIN = 1.2         # 다시 읽었을 때
SLEEP_BASE = 0.1          # 잠: 그날 겪은 것은 조금씩은 다 굳는다
EMO_GAIN = 1.0            # 마음이 움직인 정도(0~1)만큼 기억 세기가 더 커짐(가장 크면 2배)
EMO_WINDOW = 5            # 마음이 움직이기 전 이만큼(걸음) 안에 익힌 것도 함께 세짐
EMO_SLEEP = 0.3           # 잠: 마음이 움직였던 기억은 이만큼 더 굳음


class RecallPractice:
    def __init__(self, rng=None):
        self.items = {}      # 말 -> {S, last, reads, emo, ...}(예전 기억엔 ok·fail·history도 남아 있을 수 있음)
        self.rng = rng or random.Random(0)

    def learned(self, word, tick, boost=1.0):
        """처음 읽음. boost: 그때 마음·사람 사정으로 더 세게 익히는 정도(1이면 보통)."""
        if word not in self.items:
            self.items[word] = {"S": START_STRENGTH * boost, "last": tick, "ok": 0, "fail": 0, "reads": 1,
                                "history": [], "emo": 0.0}

    def reread(self, word, tick, boost=1.0):
        """다시 읽음: 조금 세진다."""
        it = self.items.get(word)
        if it is None:
            return self.learned(word, tick, boost)
        it["S"] *= REREAD_GAIN * boost
        it["last"] = tick
        it["reads"] += 1

    def strength(self, word):
        """얼마나 써서 튼튼해졌나(처음 읽은 것 = START_STRENGTH). 모르는 말은 0. 여러 기억이 겨룰 때 먼저 떠오르는 쪽."""
        it = self.items.get(word)
        return float(it["S"]) if it else 0.0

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

    def consolidate(self, since, tick, gain=None):
        """잠: 깨어 있는 동안(since 뒤) 읽은 것을 다시 돌려 봐서 굳힌다(다 조금씩, 마음이 움직였던 것은 더).
        바뀐 것 [(말, 전 세기, 뒤 세기)]."""
        gain = SLEEP_BASE if gain is None else gain
        out = []
        for w, it in self.items.items():
            if it["last"] < since:
                continue
            before = it["S"]
            tag = it.get("emo_tag")
            emo = tag[1] if tag and tag[0] >= since else 0.0       # 이번에 깨어 있는 동안 마음이 움직였던 것
            it["S"] = before * (1.0 + gain + EMO_SLEEP * emo)
            out.append((w, round(before, 1), round(it["S"], 1)))
        return out

    def snapshot(self):
        return {"items": self.items}

    def restore(self, st):
        if st:
            self.items = dict(st.get("items") or {})

    def view(self, tick=None, k=8):
        return {"기억하는 것 수": len(self.items),
                "가장 단단한 것(많이 쓴 것)": [{"말": w, "세기": round(i["S"]), "읽은 횟수": i.get("reads", 1)} for w, i in
                                      sorted(self.items.items(), key=lambda x: -x[1]["S"])[:k]],
                "마음이 움직였던 기억": [{"말": w, "움직인 정도": i.get("emo"), "왜": i.get("emo_why"),
                                     "세기": round(i["S"])} for w, i in
                                    sorted(self.items.items(), key=lambda x: -x[1].get("emo", 0.0))[:5]
                                    if i.get("emo", 0.0) > 0]}
