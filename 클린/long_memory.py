# -*- coding: utf-8 -*-
"""long_memory.py — 평생 기억. 겪은 건 하나도 지우지 않고, 꺼낼 때는 빠르게.

  ExperienceStore : 모든 경험을 SQLite(디스크)에 그대로 쌓는다. 지우지 않는다.
                    시간·행동·주의 단어·화면 제목으로 바로 찾는 색인이 있다.
  LearningStats   : 학습에 쓰는 통계. 경험이 하나 생길 때마다 그 부분만 더한다.
                    예전에는 걸음마다 모든 경험을 처음부터 다시 훑었다(느려지고,
                    그래서 5,000개 상한이 필요했다). 이제는 '비슷한 상황 묶음'
                    단위로 꺼내므로 경험 수가 늘어도 한 걸음 시간이 거의 안 는다.

메모리는 적게: 원본 경험은 디스크에, 메모리에는 상황 묶음별 숫자만 둔다.
"""
from bisect import bisect_right
from collections import Counter, defaultdict, deque
from itertools import combinations
import json
import math
import os
import sqlite3
import zlib

SIM = "simulated_environment"
MOOD_RES = 100          # 기분 값을 0.01 단위로 묶는다(상태 근거 계산용)
RECENT = 64             # 계획 검증에 필요한 최근 경험 수


def _pack(ep):
    """경험 하나를 압축해서 저장(저사양 디스크 배려). 내용은 그대로."""
    return zlib.compress(json.dumps(ep, ensure_ascii=False, default=str).encode("utf-8"), 6)


def _unpack(data):
    if isinstance(data, str):            # 압축 전 형식도 읽는다
        return json.loads(data)
    return json.loads(zlib.decompress(data).decode("utf-8"))


def key_of(tokens):
    return tuple(sorted(set(tokens)))


# ───────────────────────── 원본 경험 저장 ─────────────────────────
class ExperienceStore:
    def __init__(self, path):
        self.path = path
        d = os.path.dirname(os.path.abspath(path))
        if d and not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self.conn.execute("""CREATE TABLE IF NOT EXISTS episodes(
            id INTEGER PRIMARY KEY AUTOINCREMENT, tick INTEGER, source TEXT,
            schema INTEGER, action TEXT, focus TEXT, title TEXT, data BLOB NOT NULL)""")
        for col in ("tick", "focus", "title", "action"):
            self.conn.execute(f"CREATE INDEX IF NOT EXISTS ep_{col} ON episodes({col})")
        self.conn.execute("CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT)")
        self.conn.commit()
        self._pending = 0

    def count(self):
        return self.conn.execute("SELECT COUNT(*) FROM episodes").fetchone()[0]

    def max_tick(self):
        r = self.conn.execute("SELECT MAX(tick) FROM episodes").fetchone()[0]
        return -1 if r is None else r

    def append(self, ep, title=None):
        self.conn.execute(
            "INSERT INTO episodes(tick, source, schema, action, focus, title, data) VALUES (?,?,?,?,?,?,?)",
            (ep.get("tick"), ep.get("source"), ep.get("observation_schema"),
             ep.get("executed_action"), ep.get("focus"), title,
             _pack(ep)))
        self._pending += 1
        if self._pending >= 20:
            self.commit()

    def commit(self):
        if self._pending:
            self.conn.commit()
            self._pending = 0

    def iter_all(self):
        cur = self.conn.execute("SELECT data FROM episodes ORDER BY id")
        for (data,) in cur:
            yield _unpack(data)

    def drop_after(self, tick):
        """저장된 기억 파일보다 앞서 나간(저장 전에 꺼진) 기록만 되돌린다."""
        self.conn.execute("DELETE FROM episodes WHERE tick > ?", (tick,))
        self.conn.commit()

    def recall(self, *, word=None, title=None, action=None, since=None, until=None, limit=20):
        """꺼내기: 단어·화면 제목·행동·시간으로 바로 찾는다(색인)."""
        q, args = [], []
        if word is not None:
            q.append("(focus = ? OR title = ?)"); args += [word, word]
        if title is not None:
            q.append("title = ?"); args.append(title)
        if action is not None:
            q.append("action = ?"); args.append(action)
        if since is not None:
            q.append("tick >= ?"); args.append(since)
        if until is not None:
            q.append("tick <= ?"); args.append(until)
        sql = "SELECT data FROM episodes" + (" WHERE " + " AND ".join(q) if q else "") + \
              " ORDER BY id DESC LIMIT ?"
        args.append(int(limit))
        return [_unpack(d) for (d,) in self.conn.execute(sql, args)]

    def close(self):
        self.commit()
        self.conn.close()


# ───────────────────────── 학습 통계(더해 가며) ─────────────────────────
class Group:
    """같은 (형식, 행동, 이전 관측) 묶음. 결과 순서는 숫자로만 가진다."""
    __slots__ = ("before", "outcomes", "moods", "after_ids", "after_counts",
                 "rev_mass", "rev_mood", "rev_known", "dirty",
                 "rel_sum", "rel_n")

    def __init__(self, before):
        self.before = before
        self.outcomes = []          # 결과 id 순서(바뀜 감지용)
        self.moods = []             # 행동 전 기분 묶음 번호(없으면 None)
        self.after_ids = {}         # 결과 key -> id
        self.after_counts = Counter()
        self.rev_mass = {}          # 결과 key -> 수정 반영 무게 합
        self.rev_mood = {}          # 기분 묶음 -> 수정 반영 무게 합
        self.rev_known = 0.0        # 기분이 있는 경험의 무게 합
        self.dirty = True
        self.rel_sum = {"direct": 0.0, "transfer": 0.0}
        self.rel_n = {"direct": 0, "transfer": 0}


class LearningStats:
    def __init__(self):
        self.groups = {}                                  # (schema, action, before_key) -> Group
        self.by_schema = defaultdict(set)                 # schema -> group keys
        self.profiles = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))  # schema
        self.support = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
        self._norm = defaultdict(dict)                    # schema -> token -> normalized
        self.mix_scores = defaultdict(lambda: defaultdict(lambda: [[1.0, 2.0], [1.0, 2.0]]))
        self.d_totals = defaultdict(lambda: defaultdict(Counter))
        self.d_present = defaultdict(lambda: defaultdict(lambda: defaultdict(Counter)))
        self.d_joint = defaultdict(lambda: defaultdict(lambda: defaultdict(Counter)))
        self._disc = {}
        self._disc_at = {}                                # schema -> 구별 특징을 셈했을 때 겪은 수
        self.plan_index = defaultdict(lambda: defaultdict(list))  # schema -> signature -> records
        self.reobs = defaultdict(lambda: defaultdict(list))       # (schema, action) -> after_key -> ticks
        self.counts = Counter()                                   # schema -> executed experiences
        self.recent = deque(maxlen=RECENT)
        self.total = 0

    # ── 한 경험 더하기
    def add(self, ep):
        self.total += 1
        self.recent.append(ep)
        action = ep.get("executed_action")
        schema = ep.get("observation_schema")
        if (ep.get("source") != SIM or action is None or
                ep.get("before") is None or ep.get("after") is None):
            return
        before_set, after_set = set(ep["before"]), set(ep["after"])
        bkey, akey = key_of(before_set), key_of(after_set)
        self.counts[schema] += 1
        gk = (schema, action, bkey)
        g = self.groups.get(gk)
        if g is None:
            g = self.groups[gk] = Group(bkey)
            self.by_schema[schema].add(gk)
        aid = g.after_ids.setdefault(akey, len(g.after_ids))
        g.outcomes.append(aid)
        m = ep.get("mood_before_action")
        g.moods.append(None if m is None else round(m * MOOD_RES))
        g.after_counts[akey] += 1
        g.dirty = True
        # forecast reliability evidence (per issued forecast)
        cands = ep.get("action_forecast_evidence") or []
        for kind in ("direct", "transfer"):
            mass = sum(c.get(kind + "_support", 0) for c in cands)
            if mass > 0:
                g.rel_sum[kind] += sum(c.get(kind + "_support", 0) for c in cands
                                       if set(c["signal"]) == after_set) / mass
                g.rel_n[kind] += 1
        # representation mix
        scores = self.mix_scores[schema][action]
        for i, k in enumerate(("perceptual_transfer", "functional_transfer")):
            total = sum(c.get(k, 0) for c in cands)
            if total:
                scores[i][0] += sum(c.get(k, 0) for c in cands if set(c["signal"]) == after_set) / total
                scores[i][1] += 1.0
        # functional profiles
        prof, sup = self.profiles[schema], self.support[schema]
        for token in before_set:
            row = prof[token]
            sup[token][action] += 1
            row[(action, "self", token in after_set)] += 1
            for other in (before_set | after_set) - {token}:
                row[(action, other, other in before_set, other in after_set)] += 1
            self._norm[schema].pop(token, None)
        # discriminators
        delta = (tuple(sorted(before_set - after_set)), tuple(sorted(after_set - before_set)))
        self.d_totals[schema][action][delta] += 1
        for token in before_set:
            self.d_present[schema][action][token][delta] += 1
        for pair in combinations(sorted(before_set), 2):
            self.d_joint[schema][action][pair][delta] += 1
        # 구별 특징은 겪은 것이 쌓일수록 천천히 바뀐다: 셈한 때보다 겪은 수가 10개 또는 5% 넘게 늘었을 때만 다시 센다
        # (전에는 경험 하나마다 다시 세서 걸음마다 시간이 들었다)
        # (처음 200개까지는 늘 다시 셈 — 어릴 땐 빨리 바뀌고 셀 것도 적다)
        at = self._disc_at.get(schema)
        n = self.counts[schema]
        if at is None or n < 200 or n - at > max(10, at * 0.05):
            self._disc.pop(schema, None)
        # later re-observations (speech drive decay)
        self.reobs[(schema, action)][akey].append(ep.get("tick", -1))
        # plan evidence (verified once, against the contiguous recent history)
        self._add_plan_evidence(ep, schema)

    def _add_plan_evidence(self, e, schema):
        p = e.get("experiential_plan") or {}
        if p.get("outcome") not in ("completed", "failed", "pending"):
            return
        old = p.get("full_path", [])
        if not old:
            return
        n = p.get("executed_steps")
        if n is None:
            if p.get("origin") in ("formed", "repaired"):
                n = 1
            elif p.get("origin") == "continued":
                possible = [i + 1 for i, step in enumerate(old)
                            if i > 0 and step["action"] == e.get("executed_action")
                            and set(step["before"]) == set(e.get("before") or ())
                            and set(step["after"]) == set(p.get("expected") or ())]
                if len(possible) != 1:
                    return
                n = possible[0]
        if type(n) is not int or not 1 <= n <= len(old):
            return
        terminal = old[n - 1]
        if (terminal["action"] != e.get("executed_action")
                or set(terminal["before"]) != set(e["before"])
                or set(terminal["after"]) != set(p.get("expected") or ())):
            return
        hist = list(self.recent)            # includes e as the last item
        i = len(hist) - 1
        if i < n - 1 or type(e.get("tick")) is not int:
            return
        for j, earlier in enumerate(old[:n - 1]):
            observed = hist[i - n + 1 + j]
            ep = observed.get("experiential_plan") or {}
            if (observed.get("source") != SIM
                    or observed.get("tick") != e["tick"] - n + 1 + j
                    or observed.get("executed_action") != earlier["action"]
                    or observed.get("before") is None or observed.get("after") is None
                    or set(observed["before"]) != set(earlier["before"])
                    or set(observed["after"]) != set(earlier["after"])
                    or ep.get("outcome") != "pending"
                    or ep.get("full_path") != old
                    or ep.get("matched") is not True):
                return
        matched = set(terminal["after"]) == set(e["after"])
        outcome = p["outcome"]
        if outcome == "failed" and matched:
            return
        if outcome != "failed":
            if not matched or (outcome == "completed") != (n == len(old)):
                return
        prefix = old[:n]
        self.plan_index[schema][self.signature(prefix)].append(
            {"path": prefix, "n": n, "matched": matched, "failed": outcome == "failed"})

    @staticmethod
    def signature(steps):
        sig = []
        for s in steps:
            b, a = set(s["before"]), set(s["after"])
            sig.append((s["action"], tuple(sorted(a - b)), tuple(sorted(b - a))))
        return tuple(sig)

    # ── 수정(바뀐 결과) 반영 무게: 묶음이 바뀔 때만 다시 계산
    def _refresh(self, g):
        if not g.dirty:
            return
        g.dirty = False
        n = len(g.outcomes)
        k = len(g.after_ids)
        id_to_key = {v: key for key, v in g.after_ids.items()}
        if n < 2 or k < 2:
            weights_by_seg = None
        else:
            stride = max(1, (n + 63) // 64)
            boundaries = [0] + list(range(stride, n, stride)) + [n]
            # prefix counts at boundaries
            pref = [Counter()]
            run = Counter()
            pos = 0
            for bi in boundaries[1:]:
                while pos < bi:
                    run[g.outcomes[pos]] += 1
                    pos += 1
                pref.append(run.copy())
            def evidence(counts, size):
                return math.lgamma(k) - math.lgamma(k + size) + sum(math.lgamma(v + 1) for v in counts.values())
            def logsum(values):
                peak = max(values)
                return peak + math.log(sum(math.exp(v - peak) for v in values))
            prefix = [0.0]
            terms = None
            for end_pos, end in enumerate(boundaries[1:], 1):
                counts = pref[end_pos]
                terms = [evidence(counts, end)]
                for start_pos, start in enumerate(boundaries[1:end_pos], 1):
                    segment = pref[end_pos] - pref[start_pos]
                    terms.append(prefix[start_pos] + evidence(segment, end - start)
                                 - math.log(end_pos - 1))
                prefix.append(logsum(terms) - (math.log(2) if end_pos > 1 else 0.0))
            peak = max(terms)
            masses = [math.exp(v - peak) for v in terms]
            norm = sum(masses)
            weights_by_seg = (boundaries, masses, norm)
        rev_mass = defaultdict(float)
        rev_mood = defaultdict(float)
        known = 0.0
        if weights_by_seg is None:
            for j, oid in enumerate(g.outcomes):
                rev_mass[id_to_key[oid]] += 1.0
                m = g.moods[j]
                if m is not None:
                    rev_mood[m] += 1.0
                    known += 1.0
        else:
            boundaries, masses, norm = weights_by_seg
            cumulative = 0.0
            pos = 0
            for j, oid in enumerate(g.outcomes):
                while pos < len(masses) and boundaries[pos] <= j:
                    cumulative += masses[pos]
                    pos += 1
                w = cumulative / norm
                rev_mass[id_to_key[oid]] += w
                m = g.moods[j]
                if m is not None:
                    rev_mood[m] += w
                    known += w
        g.rev_mass, g.rev_mood, g.rev_known = dict(rev_mass), dict(rev_mood), known

    # ── 꺼내 쓰는 통계
    def groups_for(self, schema, actions):
        for gk in self.by_schema.get(schema, ()):
            if gk[1] in actions:
                g = self.groups[gk]
                self._refresh(g)
                yield gk[1], g

    def normalized_profiles(self, schema):
        cache = self._norm[schema]
        prof = self.profiles[schema]
        for token, row in prof.items():
            if token not in cache:
                totals = defaultdict(float)
                for key, count in row.items():
                    totals[key[0]] += count
                cache[token] = {key: count / totals[key[0]] for key, count in row.items()}
        return cache, {k: dict(v) for k, v in self.support[schema].items()}

    def representation_mix(self, schema, actions):
        out = {}
        for a in actions:
            v = self.mix_scores[schema][a] if a in self.mix_scores[schema] else [[1.0, 2.0], [1.0, 2.0]]
            rates = [h / t for h, t in v]
            out[a] = rates[1] / sum(rates)
        return out

    def discriminators(self, schema, fresh=False):
        """fresh: 셈해 둔 것을 쓰지 않고 지금 것으로 다시 셈(걸음 밖에서 볼 때 — 다시 켜도 같은 값)."""
        if schema in self._disc and not fresh:
            return self._disc[schema]
        result = {}
        for action, rows in self.d_present[schema].items():
            result[action] = {}
            totals = self.d_totals[schema][action]
            for token, yes in rows.items():
                no = totals - yes
                n, m = sum(yes.values()), sum(no.values())
                if n and m:
                    distance = sum(abs(yes[k] / n - no[k] / m) for k in yes.keys() | no.keys()) / 2
                    result[action][token] = distance * min(n / (n + 2), m / (m + 2))
            for pair, both in self.d_joint[schema][action].items():
                a, b = pair
                only_a = rows[a] - both
                only_b = rows[b] - both
                neither = totals - (both + only_a + only_b)
                if not all((both, only_a, only_b, neither)):
                    continue
                odd, even = only_a + only_b, both + neither
                n, m = sum(odd.values()), sum(even.values())
                distance = sum(abs(odd[k] / n - even[k] / m) for k in odd.keys() | even.keys()) / 2
                strength = distance * min(n / (n + 2), m / (m + 2))
                extra = strength - max(result[action].get(a, 0), result[action].get(b, 0))
                if extra > 0:
                    result[action][pair] = extra
        self._disc[schema] = result
        self._disc_at[schema] = self.counts[schema]
        return result

    def plan_records(self, schema, signature):
        return self.plan_index[schema].get(signature, ())

    def reobservations_after(self, schema, action, tick):
        """tick 이후 같은 행동으로 본 결과들: {결과 key: 횟수}."""
        out = {}
        for akey, ticks in self.reobs.get((schema, action), {}).items():
            c = len(ticks) - bisect_right(ticks, tick)
            if c:
                out[akey] = c
        return out
