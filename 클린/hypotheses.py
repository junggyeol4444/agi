"""가설 세우고 확인하기 — 짐작을 '가설'로 적어 두고, 읽거나 물어서 맞는지 확인한다.

가설은 두 가지(모두 묶어서 생각하기(concepts.py)에서 나온다):
  - 구성원 가설: "호랑이는 [동물] 무리일 것" — 아직 설명을 안 읽은 말의 쓰임이 그 무리와 닮아서.
    확인: 그 말의 설명을 읽거나 사람에게 들었을 때, 무리가 '같이 가진 것'이 그 설명에 얼마나 나오나.
  - 공통 가설: "[동물] 무리는 모두 '새끼'와 함께 나온다" — 지금까지의 구성원에서 일반화한 것.
    확인: 새 구성원이 확인될 때마다 그것도 그런지 본다(반례가 나오면 믿음이 줄어든다).
믿음은 맞은 수·틀린 수로만 센다. '확실하다'고 단정하지 않는다(가장 높아도 '맞는 것 같음').
'모두 그렇다'는 반례 하나로 깨지고, 대부분 그렇다면 '모두는 아님(대부분 그럼)'으로 남긴다.
"""

MAX_OPEN = 40          # 동시에 확인 중인 가설 수
MATCH = 0.3            # 무리가 같이 가진 것 중 이만큼이 설명에 나오면 '맞음'


class HypothesisBook:
    def __init__(self):
        self.items = {}       # id -> 가설
        self.next_id = 1

    # ── 세우기 ──
    def _find(self, kind, about, group, feature=None):
        for h in self.items.values():
            if h["kind"] == kind and h["about"] == about and h["group"] == group and h.get("feature") == feature:
                return h
        return None

    def open_items(self):
        return [h for h in self.items.values() if h["status"] == "확인 중"]

    def propose_member(self, word, gid, label, score, tick):
        if self._find("member", word, gid) or len(self.open_items()) >= MAX_OPEN:
            return None
        h = {"id": f"가설{self.next_id}", "kind": "member", "about": word, "group": gid, "label": label,
             "claim": f"'{word}'는 [{label}] 무리일 것", "why": f"쓰임이 그 무리와 닮음({score})",
             "made": tick, "yes": 0, "no": 0, "status": "확인 중", "checks": []}
        self.items[h["id"]] = h
        self.next_id += 1
        return h

    def propose_shared(self, gid, label, feature, members, tick):
        if self._find("shared", gid, gid, feature) or len(self.open_items()) >= MAX_OPEN:
            return None
        h = {"id": f"가설{self.next_id}", "kind": "shared", "about": gid, "group": gid, "label": label,
             "feature": feature, "claim": f"[{label}] 무리는 모두 '{feature}'와 함께 나올 것",
             "why": f"지금까지 구성원 {len(members)}개에서 봄", "made": tick, "yes": 0, "no": 0,
             "status": "확인 중", "checks": [], "base": list(members)}
        self.items[h["id"]] = h
        self.next_id += 1
        return h

    # ── 확인하기 ──
    def _record(self, h, ok, how, tick, note=None):
        h["yes" if ok else "no"] += 1
        h["checks"] = (h["checks"] + [{"tick": tick, "맞음": ok, "어떻게": how, "무엇": note}])[-10:]
        if h["kind"] == "member":
            h["status"] = "맞았음" if ok else "틀렸음"
        else:
            # '모두 그렇다'는 반례 하나로 깨진다. 그래도 대부분 그렇다면 그만큼은 남긴다.
            yes = len(h.get("base", ())) + h["yes"]
            if h["no"] == 0:
                if h["yes"] >= 2:
                    h["status"] = "맞는 것 같음"
            elif yes / (yes + h["no"]) >= 0.6:
                h["status"] = "모두는 아님(대부분 그럼)"
            else:
                h["status"] = "틀린 것 같음"

    def check(self, word, words, concepts, how, tick):
        """word에 대한 설명(또는 들은 말)의 말들(words)로, word에 걸린 가설을 확인한다. 결과 목록."""
        words = set(words)
        out = []
        confirmed_groups = []
        for h in list(self.items.values()):
            if h["kind"] != "member" or h["about"] != word or h["status"] != "확인 중":
                continue
            g = concepts.groups.get(h["group"])
            if not g or not g.get("shared"):
                continue
            hit = [f for f in g["shared"] if f in words]
            ok = len(hit) >= max(1, round(MATCH * len(g["shared"])))
            self._record(h, ok, how, tick, hit)
            if ok:
                confirmed_groups.append(h["group"])
            else:
                concepts.reject(word, h["group"])
            out.append(h)
        # 이 말이 확인된 무리(또는 이미 구성원인 무리)의 공통 가설도 이 말로 시험한다
        gid = concepts.member_of.get(word)
        if gid:
            confirmed_groups.append(gid)
        for h in list(self.items.values()):
            if (h["kind"] == "shared" and h["group"] in confirmed_groups
                    and h["status"] in ("확인 중", "맞는 것 같음", "모두는 아님(대부분 그럼)")
                    and word not in h.get("base", ()) and word not in [c.get("말") for c in h["checks"]]):
                ok = h["feature"] in words
                self._record(h, ok, how, tick, None)
                h["checks"][-1]["말"] = word
                out.append(h)
        return out

    def to_test(self, already_read=()):
        """확인해 볼 것: 아직 설명을 안 읽은 말에 대한 구성원 가설 중 덜 가 본 것, 같으면 오래된 것."""
        cands = [h for h in self.open_items() if h["kind"] == "member" and h["about"] not in already_read]
        return min(cands, key=lambda h: (h.get("trips", 0), h["made"])) if cands else None

    def about(self, word):
        return [h for h in self.items.values() if h["about"] == word]

    # ── 저장 ──
    def snapshot(self):
        return {"items": self.items, "next_id": self.next_id}

    def restore(self, st):
        if not st:
            return
        self.items = dict(st.get("items") or {})
        self.next_id = st.get("next_id", 1)

    def view(self, k=10):
        rows = sorted(self.items.values(), key=lambda h: -h["made"])
        show = lambda h: {"가설": h["claim"], "왜": h["why"], "상태": h["status"], "맞음/틀림": f"{h['yes']}/{h['no']}"}
        return {"확인 중": [show(h) for h in rows if h["status"] == "확인 중"][:k],
                "확인한 것": [show(h) for h in rows if h["status"] != "확인 중"][:k],
                "맞힌 비율(구성원 가설)": self.hit_rate()}

    def hit_rate(self):
        done = [h for h in self.items.values() if h["kind"] == "member" and h["status"] in ("맞았음", "틀렸음")]
        return round(sum(1 for h in done if h["status"] == "맞았음") / len(done), 2) if done else None
