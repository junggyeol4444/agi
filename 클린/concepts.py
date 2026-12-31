"""묶어서 생각하기 — 비슷한 자리에 쓰이는 말들을 스스로 한 무리(개념)로 묶는다.

  - 읽은 문장에서 말마다 '어떤 말 옆에 나오나'(쓰임)를 센다. 설명을 읽은 말은 그 설명 속 말(설명)도 센다.
  - 설명을 읽은 것(페이지 제목)끼리, 설명·쓰임이 많이 겹치면 묶는다(예: 개·고양이·소 — 설명에 '새끼'·'젖'이 함께 나옴).
    한 구절에 늘 같이 나오는 말들(새끼·낳고·젖)은 '것'이 아니라 구절이라서 묶지 않는다(설명을 읽은 것만 묶음).
  - 무리마다 '같이 가진 것'(여러 구성원의 설명·쓰임에 함께 나온 말)을 찾는다 — 그 무리를 가려내는 것(다른 말들엔 드문 것)부터.
  - 무리는 가장 그 무리다운 구성원(다른 구성원과 같이 가진 것이 가장 많은 것)으로 부른다(진행기록 170).
  - 아직 설명을 안 읽은 말도, 쓰임이 어느 무리와 닮았으면 '아마 이 무리일 것'으로 짐작한다(짐작일 뿐, 확인은 가설로).
정해 둔 분류표는 없다. 모두 읽은 글에서 센 것으로 한다.
"""
from collections import Counter, defaultdict

WINDOW = 2            # 앞뒤 몇 말까지 '옆'으로 보나
MIN_SEEN = 3          # 이만큼 쓰인 말만 묶는다
MAX_WORDS = 600       # 묶을 때 보는 말 수(많이 쓰인 순)
LINK = 0.22           # 이만큼 닮으면 같은 무리로
GUESS = 0.10          # 설명을 안 읽은 말을 무리에 짐작하는 기준(짐작일 뿐 — 가설로 확인한다)
MAX_GROUP = 40
SHARED = 0.6          # 구성원 중 이만큼이 가진 말을 '같이 가진 것'으로


def _sim(a, b):
    if not a or not b:
        return 0.0
    keys = set(a) | set(b)
    inter = sum(min(a.get(x, 0), b.get(x, 0)) for x in keys)
    if not inter:
        return 0.0
    union = sum(max(a.get(x, 0), b.get(x, 0)) for x in keys)
    return inter / union


class ConceptMemory:
    def __init__(self):
        self.use = defaultdict(Counter)    # 말 -> 옆에 나온 말 -> 횟수(쓰임)
        self.desc = defaultdict(Counter)   # 설명을 읽은 말 -> 설명 속 말 -> 횟수
        self.first_at = defaultdict(dict)  # 설명을 읽은 말 -> 설명 속 말 -> 처음 나온 자리(앞일수록 중심 내용)
        self.seen = Counter()              # 말 -> 쓰인 횟수
        self.groups = {}                   # 무리 id -> {members, shared, name}
        self.member_of = {}                # 말 -> 무리 id
        self.not_in = defaultdict(set)     # 말 -> 아니라고 확인된 무리(가설이 틀렸을 때)
        self.next_id = 1

    @staticmethod
    def _content(segs):
        return [s for s in segs if s and not s.startswith("~") and len(s) >= 1]

    def observe_sentence(self, segs):
        words = self._content(segs)
        for i, w in enumerate(words):
            self.seen[w] += 1
            for j in range(max(0, i - WINDOW), min(len(words), i + WINDOW + 1)):
                if j != i:
                    self.use[w][words[j]] += 1

    def observe_description(self, title, segs):
        at = self.first_at[title]
        for s in self._content(segs):
            if s != title:
                self.desc[title][s] += 1
                at.setdefault(s, sum(self.desc[title].values()))

    def features(self, w):
        """그 말을 나타내는 것: 설명 속 말(있으면 더 무겁게) + 쓰임."""
        f = Counter()
        for k, v in self.use.get(w, {}).items():
            f[k] += v
        for k, v in self.desc.get(w, {}).items():
            f[k] += 2 * v
        return f

    def similarity(self, a, b):
        return _sim(self.features(a), self.features(b))

    def rebuild(self):
        """다시 묶기: 많이 쓰인 말끼리 닮은 것을 이어 무리로(이어진 덩어리). 예전 무리 id는 겹치면 이어 쓴다."""
        words = sorted(self.desc, key=lambda w: -self.seen[w])[:MAX_WORDS]
        feats = {w: self.features(w) for w in words}
        index = defaultdict(set)                       # 특징 말 -> 그것을 가진 말(후보만 비교)
        for w, f in feats.items():
            for k in f:
                index[k].add(w)
        # 너무 흔한 특징(거의 모든 말 옆에 나옴)은 후보를 찾는 데 쓰지 않는다
        common = {k for k, ws in index.items() if len(ws) > max(8, len(words) // 3)}
        parent = {w: w for w in words}

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        for w in words:
            cands = set()
            for k in feats[w]:
                if k not in common:
                    cands |= index[k]
            best = []
            for o in cands:
                if o <= w:
                    continue
                s = _sim(feats[w], feats[o])
                if s >= LINK:
                    best.append((s, o))
            for s, o in sorted(best, reverse=True)[:5]:
                parent[find(o)] = find(w)
        clusters = defaultdict(list)
        for w in words:
            clusters[find(w)].append(w)
        old = {gid: set(g["members"]) for gid, g in self.groups.items()}
        groups, member_of = {}, {}
        for members in clusters.values():
            if len(members) < 2:
                continue
            members = sorted(members, key=lambda w: -self.seen[w])[:MAX_GROUP]
            ms = set(members)
            gid = max(old, key=lambda g: len(old[g] & ms), default=None)
            if gid is None or not (old[gid] & ms) or gid in groups:
                gid = f"무리{self.next_id}"
                self.next_id += 1
            groups[gid] = self._describe(members, {k: len(ws) for k, ws in index.items()})
            for w in members:
                member_of[w] = gid
        self.groups, self.member_of = groups, member_of
        return groups

    # 무리를 무엇으로 부르나(진행기록 170): 전엔 '같이 가진 것' 중 가장 흔한 것을 이름으로 써서, 설명마다 나오는 조각이 이름이
    # 됐다 — 바로·곧·곧장 무리가 [않](← '지체하지 않고'), 사·둘·삼이 [더], 사회·계층이 [한], 뜻·-님·-간이 [의](168 이어 살기 씨앗
    # 13, 3000걸음: 무리 16개 중 9개). 그 이름으로 세운 짐작("'데'는 [않] 무리일 것")은 이 500걸음에 12개 중 9개가 틀렸다.
    # 사람은 한 무리에서 다른 구성원과 같이 가진 것이 가장 많은 구성원을 가장 그 무리답다고 보고(가족 닮음 — 목록에 적은 속성마다
    # 그것을 가진 구성원 수를 매겨 더함, 그 수의 로그로 더해도 같음), 그 무리다움은 속성의 단서 타당도(그 속성이 그 무리를 얼마나
    # 가려내나 — 다른 무리와 겹치는 것이 적을수록)를 따랐다(Rosch & Mervis 1975, Cognitive Psychology 7:573–605,
    # doi:10.1016/0010-0285(75)90024-9 — 웹 도구의 요약으로 읽음). 아직 무리를 부르는 낱말을 모르는 아기는 그 무리를 가장 그 무리다운
    # 구성원으로 부른다("바로 같은 것"). 그래서: 이름은 가족 닮음(같이 가진 것마다 가진 구성원 수의 로그를 더함 — 혼자만 가진
    # 것은 0)이 가장 큰 구성원(같으면 많이 쓰인 것), '같이 가진 것'은 그 무리를 가려내는 것부터(그 무리 구성원 중 가진 수 ÷
    # 묶을 때 본 말 중 가진 수 — 설명마다 나오는 '등'·'것'·'한'은 뒤로), 같으면 많은 구성원이 가진 것, 그다음 설명 앞쪽.
    def _describe(self, members, df=None):
        import math
        has, pos = Counter(), defaultdict(list)
        for w in members:
            for k in set(self.desc.get(w, {})) | set(self.use.get(w, {})):
                if k not in members:
                    has[k] += 1
                    if k in self.first_at.get(w, {}):
                        pos[k].append(self.first_at[w][k])
        need = max(2, int(len(members) * SHARED + 0.999))
        df = df or {}
        shared = sorted((k for k, n in has.items() if n >= need),
                        key=lambda k: (-has[k] / max(has[k], df.get(k, 0)), -has[k],
                                       sum(pos[k]) / len(pos[k]) if pos[k] else 99))[:12]
        fam = {w: sum(math.log(has[k]) for k in set(self.desc.get(w, {})) | set(self.use.get(w, {}))
                      if k not in members and has[k] > 1) for w in members}
        name = max(members, key=lambda w: (fam[w], self.seen[w], w)) if members else None
        return {"members": members, "shared": shared, "name": name}

    def group_of(self, w):
        gid = self.member_of.get(w)
        return (gid, self.groups[gid]) if gid else (None, None)

    def guess(self, w):
        """무리에 안 든 말: 쓰임이 가장 닮은 무리(짐작). (무리 id, 닮은 정도) 또는 (None, 0)."""
        if w in self.member_of:
            return self.member_of[w], 1.0
        f = self.features(w)
        if not f:
            return None, 0.0
        best, score = None, 0.0
        for gid, g in self.groups.items():
            if gid in self.not_in.get(w, ()):
                continue
            centre = Counter()
            for m in g["members"]:
                centre.update(self.features(m))
            for k in list(centre):
                centre[k] /= len(g["members"])
            s = _sim(f, centre)
            if s > score:
                best, score = gid, s
        return (best, round(score, 3)) if score >= GUESS else (None, round(score, 3))

    def reject(self, w, gid):
        """확인해 보니 그 무리가 아니었다."""
        self.not_in[w].add(gid)

    def label(self, gid):
        g = self.groups.get(gid) or {}
        return g.get("name") or gid

    def snapshot(self):
        return {"use": {k: dict(v) for k, v in self.use.items()}, "desc": {k: dict(v) for k, v in self.desc.items()},
                "first_at": {k: dict(v) for k, v in self.first_at.items()},
                "seen": dict(self.seen), "groups": self.groups, "member_of": self.member_of,
                "not_in": {k: sorted(v) for k, v in self.not_in.items()}, "next_id": self.next_id}

    def restore(self, st):
        if not st:
            return
        self.use = defaultdict(Counter, {k: Counter(v) for k, v in (st.get("use") or {}).items()})
        self.desc = defaultdict(Counter, {k: Counter(v) for k, v in (st.get("desc") or {}).items()})
        self.first_at = defaultdict(dict, {k: dict(v) for k, v in (st.get("first_at") or {}).items()})
        self.seen = Counter(st.get("seen") or {})
        self.groups = dict(st.get("groups") or {})
        self.member_of = dict(st.get("member_of") or {})
        self.not_in = defaultdict(set, {k: set(v) for k, v in (st.get("not_in") or {}).items()})
        self.next_id = st.get("next_id", 1)

    def view(self, k=10):
        gs = sorted(self.groups.items(), key=lambda x: -len(x[1]["members"]))[:k]
        return [{"무리": gid, "이름 후보": g.get("name"), "같이 가진 것": g.get("shared")[:5],
                 "구성원": g["members"][:10], "수": len(g["members"])} for gid, g in gs]
